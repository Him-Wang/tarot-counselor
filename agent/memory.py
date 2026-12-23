# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""
memory.py — private long-term memory for the Olivia agent (stdlib only).

Design (adapted from mem0's extract/store/retrieve/inject flow and Letta's
core/recall/archival tiers), trimmed for a local, slow-model, stdlib-only app:

  core     -> profile table   : stable user facts, injected every turn
  recall   -> messages table  : raw conversation turns
  archival -> facts table     : rule-extracted durable facts (no LLM call)
  domain   -> draws table     : structured tarot draw history (Olivia-specific)

Extraction is RULE-BASED (regex), ~0 ms, so it never adds latency to a local
9B model. Sensitive/crisis messages are flagged and never promoted to facts.
All data lives in agent/data/memory.db (gitignored, local & private).
"""

import json
import os
import random as _random
import re
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

_CN_TZ = timezone(timedelta(hours=8))


def _today_cn():
    """按北京时间判「今天」——服务器若是 UTC，直接 datetime.now().date() 会在
    北京时间 08:00 换日，导致今日一牌在白天突然刷新成另一张。"""
    return datetime.now(_CN_TZ).date().isoformat()

import db as _db
import safety as _safety
import visitor_store

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("OLIVIA_DATA_DIR") or os.path.join(BASE_DIR, "data")
# 测试隔离：OLIVIA_MEMORY_DB 指向临时库时写盘走临时目录（黑盒套件自足，
# 不污染开发者真实 memory.db）。默认行为不变。
DB_PATH = os.environ.get("OLIVIA_MEMORY_DB") or os.path.join(DATA_DIR, "memory.db")

# Core RWS card names (long/specific first). Used to spot draws in replies.
_MAJORS = [
    "命运之轮", "倒吊人", "女祭司", "魔术师", "愚者", "恋人", "战车", "力量",
    "隐者", "正义", "死神", "节制", "恶魔", "星星", "月亮", "太阳", "审判",
    "世界", "教皇", "皇后", "皇帝", "塔",
]
_SUITS = ["权杖", "圣杯", "宝剑", "星币"]
_RANKS = ["十", "九", "八", "七", "六", "五", "四", "三", "二", "一",
          "侍从", "骑士", "王后", "国王", "王牌", "Ace", "ace"]
CARD_NAMES = _MAJORS + [s + r for s in _SUITS for r in _RANKS]

STOP = set("的 了 和 是 在 我 你 他 她 它 们 这 那 有 就 不 也 都 而 及 与 或 一个 什么 怎么 一些 可以 需要 是否 请 帮 我想 觉得 因为 所以 但是 如果 已经 还是 现在 自己 一下 吧 呢 吗 啊 呀 哦 嗯".split())

def is_crisis_text(text):
    """统一走 safety.py 的危机闸门（原来的 9 词窄表已废弃）。"""
    return _safety.is_crisis(text)


# 保留向后兼容的 CRISIS_RE 名称，但改用宽口径判定（供外部旧引用使用）。
class _CrisisProxy:
    @staticmethod
    def search(text):
        return is_crisis_text(text)


CRISIS_RE = _CrisisProxy()


# ---------- low level ----------

def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# P5：进程级共享 SQLite 连接（check_same_thread=False + 一把锁），避免一轮 chat
# 里 extract/record/facts/draws 反复 open/close 并重复执行 PRAGMA。close() 变
# no-op，连接随进程存活；写操作经锁串行化，跨线程安全。
_CONN_LOCK = threading.Lock()
_SHARED_CONNS = {}  # db_path -> _SharedConn（访客隔离：每位访客一份库）


class _SharedConn:
    def __init__(self, real):
        self._real = real

    def close(self):
        pass  # 进程共享，不随单次调用关闭

    def __getattr__(self, name):
        return getattr(self._real, name)

    def execute(self, *a, **k):
        with _CONN_LOCK:
            return self._real.execute(*a, **k)

    def executemany(self, *a, **k):
        with _CONN_LOCK:
            return self._real.executemany(*a, **k)

    def executescript(self, *a, **k):
        with _CONN_LOCK:
            return self._real.executescript(*a, **k)

    def commit(self):
        with _CONN_LOCK:
            return self._real.commit()

    def rollback(self):
        with _CONN_LOCK:
            return self._real.rollback()


def _conn():
    # 访客隔离：有访客作用域时，该访客用自己的 memory.db（连接按路径分开缓存）
    path = visitor_store.scope_path("memory.db") or DB_PATH
    conn = _SHARED_CONNS.get(path)
    if conn is None:
        with _CONN_LOCK:
            conn = _SHARED_CONNS.get(path)
            if conn is None:
                real = sqlite3.connect(path, timeout=10, check_same_thread=False)
                real.row_factory = sqlite3.Row
                real.execute("PRAGMA journal_mode=WAL")
                real.execute("PRAGMA foreign_keys=ON")
                conn = _SharedConn(real)
                _SHARED_CONNS[path] = conn
    return conn


_SCHEMA_V1 = """
        CREATE TABLE IF NOT EXISTS profile (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            norm TEXT NOT NULL,
            text TEXT NOT NULL,
            tags TEXT DEFAULT '',
            pinned INTEGER DEFAULT 0,
            sensitive INTEGER DEFAULT 0,
            last_seen TEXT,
            created_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_facts_norm ON facts(kind, norm);
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            sensitive INTEGER DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS draws (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            spread TEXT,
            cards TEXT,
            question TEXT,
            created_at TEXT
        );
        """

_SCHEMA_V2 = """
        CREATE TABLE IF NOT EXISTS usage (
            day TEXT PRIMARY KEY,
            tokens_in INTEGER DEFAULT 0,
            tokens_out INTEGER DEFAULT 0,
            calls INTEGER DEFAULT 0
        );
        """

_SCHEMA_V3 = """
        CREATE TABLE IF NOT EXISTS daily_cards (
            day TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            orientation TEXT NOT NULL,
            image TEXT DEFAULT '',
            meaning TEXT DEFAULT '',
            drawn_at TEXT
        );
        """


def init_db():
    conn = _conn()
    try:
        _db.migrate(conn, [
            (1, lambda c: c.executescript(_SCHEMA_V1)),
            (2, lambda c: c.executescript(_SCHEMA_V2)),
            (3, lambda c: c.executescript(_SCHEMA_V3)),
        ])
    finally:
        conn.close()


def daily_card_today(lang=None):
    """今日一牌：每天真随机抽一次（SystemRandom / CSPRNG），落库后当天稳定。

    首次访问当天时抽一张并写入 daily_cards；之后同一天内重复访问直接读库，
    换一天才再抽。重启服务也不会重抽（已落库）。lang 透传给牌义检索（英文界面）。
    """
    today = _today_cn()
    init_db()  # 确保 daily_cards 表存在（迁移到 v3）
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM daily_cards WHERE day=?", (today,)).fetchone()
        if row:
            return dict(row)
    except Exception:
        pass

    import tools as tools_mod
    import knowledge as knowledge_mod
    rng = _random.SystemRandom()  # CSPRNG，每天真随机一次
    name = rng.choice(tools_mod.DECK)
    orientation = "逆位" if rng.random() < 0.35 else "正位"
    meaning = ""
    try:
        meaning = knowledge_mod.get_card_meaning(name, orientation, lang=lang) or ""
    except Exception:
        meaning = ""
    image = tools_mod.card_image(name) or ""
    drawn_at = datetime.now(_CN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn.execute(
            "INSERT OR REPLACE INTO daily_cards(day,name,orientation,image,meaning,drawn_at) "
            "VALUES(?,?,?,?,?,?)",
            (today, name, orientation, image, meaning, drawn_at))
        conn.commit()
    except Exception:
        pass
    return {"day": today, "name": name, "orientation": orientation,
            "image": image, "meaning": meaning}


def _norm(s):
    return re.sub(r"[\s，。！？,.!?、；;：:]", "", s or "")


def _tokens(query):
    q = (query or "").strip().lower()
    toks = set()
    for w in re.findall(r"[a-z0-9]{2,}", q):
        if w not in STOP:
            toks.add(w)
    han = re.findall(r"[\u4e00-\u9fff]", q)
    for i in range(len(han) - 1):
        toks.add(han[i] + han[i + 1])
    for c in han:
        if c not in STOP:
            toks.add(c)
    return toks


def _recency_bonus(created):
    try:
        dt = datetime.strptime(created or "", "%Y-%m-%d %H:%M:%S")
    except Exception:
        return 0
    age = datetime.now() - dt
    if age <= timedelta(days=7):
        return 3
    if age <= timedelta(days=30):
        return 1
    return 0


# ---------- rule-based extraction ----------

def _extract(text):
    """Return (facts, profile_updates, is_sensitive).

    facts: list of (kind, fact_text, pinned)
    """
    t = (text or "").strip()
    facts = []
    profile = {}

    # stable identity / how to address the user
    m = re.search(r"(?:我叫|我的名字是|叫我|你可以叫我|就叫我)\s*[:：]?\s*([^\s，。！？,.!?]{1,12})", t)
    if m:
        profile["称呼"] = m.group(1).strip()

    # explicit "remember this" -> pinned fact
    for m in re.finditer(r"(?:请?记住|别忘了|记得)\s*[:：]?\s*([^，。！？\n]{2,60})", t):
        val = m.group(1).strip()
        if val:
            facts.append(("fact", val, 1))

    # preferences / emotional stances
    pref_re = re.compile(
        r"我(?:很|比较|特别|最|还)?(喜欢|讨厌|不喜欢|在意|想要|希望|偏好|害怕|担心|纠结)([^，。！？\n]{1,40})")
    for m in pref_re.finditer(t):
        val = (m.group(1) + m.group(2)).strip()
        if val:
            facts.append(("pref", val, 0))

    # boundaries / negative instructions (directives only, not emotional
    # states: "我担心X" is already captured as a pref, not a boundary).
    for m in re.finditer(r"(?:不要|别再|请勿)(?:再)?([^，。！？\n]{1,40})", t):
        val = m.group(1).strip()
        if len(val) >= 2:
            facts.append(("boundary", val, 0))

    sensitive = bool(CRISIS_RE.search(t))
    return facts, profile, sensitive


def _store_draw(conn, draw, question, now):
    """Persist a draw from the STRUCTURED draw_cards tool result.

    M2: this used to parse card names out of the assistant's free-text reply,
    which created phantom records (e.g. "塔" matching inside "塔罗牌"). Only
    cards actually drawn by the draw_cards tool are real draws.
    """
    if not isinstance(draw, dict) or not draw.get("ok"):
        return
    items = draw.get("cards") or []
    if not items:
        return
    spread = draw.get("spread") or "未注明"
    found = []
    # 抽牌历史上限：牌阵最多 13 张（概览），留一点余量；旧值 12 会把
    # 「概览」牌阵的第 13 张永久截掉。
    for c in items[:16]:
        name = str(c.get("name", "")).strip()
        if not name:
            continue
        orientation = str(c.get("orientation", ""))
        found.append({
            "name": name,
            "reversed": ("逆" in orientation) or bool(c.get("reversed")),
        })
    if not found:
        return
    conn.execute(
        "INSERT INTO draws(spread, cards, question, created_at) VALUES(?,?,?,?)",
        (spread, json.dumps(found, ensure_ascii=False), (question or "")[:200], now),
    )


# ---------- public API ----------

def record_draw(draw, question=""):
    """把一副已经抽好的牌直接写进抽牌历史。

    手动选牌是一轮独立的请求（选完才回到对话），没有经过 remember()，
    这里给它留一个同样的结构化入口，保证抽牌历史不漏记。
    """
    if not isinstance(draw, dict) or not draw.get("ok"):
        return False
    init_db()
    conn = _conn()
    try:
        _store_draw(conn, draw, question, _now())
        conn.commit()
        return True
    finally:
        conn.close()


def add_fact(kind, text, pinned=False):
    """Insert or refresh a fact (used by the save_memory tool). Returns True."""
    init_db()
    n = _norm(text)
    if not n or CRISIS_RE.search(text or ""):
        return False
    conn = _conn()
    now = _now()
    try:
        row = conn.execute(
            "SELECT id FROM facts WHERE kind=? AND norm=?", (kind, n)).fetchone()
        if row:
            conn.execute(
                "UPDATE facts SET last_seen=?, pinned=MAX(pinned,?) WHERE id=?",
                (now, 1 if pinned else 0, row["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO facts(kind,norm,text,tags,pinned,sensitive,last_seen,created_at) "
                "VALUES(?,?,?,?,?,0,?,?)",
                (kind, n, text, "", 1 if pinned else 0, now, now),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def remember(user_msg, reply, draw=None):
    """Persist one turn: raw messages, extracted facts, profile, draw record.

    ``draw`` is the structured result of the draw_cards tool (or None).
    Draw history is only written from this structured result, never by
    scanning the assistant's free-text reply for card names.
    """
    init_db()
    conn = _conn()
    now = _now()
    try:
        facts, profile, sensitive = _extract(user_msg)
        conn.execute(
            "INSERT INTO messages(role,content,sensitive,created_at) VALUES(?,?,?,?)",
            ("user", user_msg or "", 1 if sensitive else 0, now),
        )
        conn.execute(
            "INSERT INTO messages(role,content,sensitive,created_at) VALUES(?,?,?,?)",
            ("assistant", reply or "", 0, now),
        )
        # Crisis content: store raw for continuity, but never auto-promote to
        # durable facts or draw memory. See knowledge/ethics/危机与转介.md.
        if sensitive:
            conn.commit()
            return
        for k, v in profile.items():
            conn.execute(
                "INSERT INTO profile(key,value,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (k, v, now),
            )
        for kind, text, pinned in facts:
            n = _norm(text)
            if not n:
                continue
            row = conn.execute(
                "SELECT id FROM facts WHERE kind=? AND norm=?", (kind, n)).fetchone()
            if row:
                conn.execute(
                    "UPDATE facts SET last_seen=?, pinned=MAX(pinned,?) WHERE id=?",
                    (now, pinned, row["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO facts(kind,norm,text,tags,pinned,sensitive,last_seen,created_at) "
                    "VALUES(?,?,?,?,?,0,?,?)",
                    (kind, n, text, "", pinned, now, now),
                )
        _store_draw(conn, draw, user_msg, now)
        conn.commit()
    finally:
        conn.close()


def context(query, max_chars=1600):
    """Build the memory block to append to the system prompt ('' if empty)."""
    init_db()
    conn = _conn()
    try:
        parts = []

        prof = conn.execute("SELECT key,value FROM profile ORDER BY key").fetchall()
        if prof:
            s = "\n".join("%s：%s" % (r["key"], r["value"]) for r in prof)
            parts.append("【关于来访者的稳定信息】\n" + s[:600])

        qtoks = _tokens(query)
        rows = conn.execute(
            "SELECT id,kind,text,pinned,created_at FROM facts WHERE sensitive=0").fetchall()
        scored = []
        for r in rows:
            text = (r["text"] or "").lower()
            sc = 0
            for t in qtoks:
                c = text.count(t)
                if c:
                    sc += c * (2 if len(t) >= 2 else 1)
            sc += (r["pinned"] or 0) * 3
            sc += _recency_bonus(r["created_at"])
            if sc > 0:
                scored.append((sc, r))
        # 次级键 -id：同分时按新→旧稳定排序，注入顺序不随 sqlite 返回序漂移。
        scored.sort(key=lambda x: (-x[0], -(x[1]["id"] or 0)))
        flines = ["- (%s) %s" % (r["kind"], r["text"]) for _sc, r in scored[:10]]
        if flines:
            parts.append("【记住的线索（仅在相关时自然提及）】\n" + "\n".join(flines)[:700])

        draws = conn.execute(
            "SELECT spread,cards,question,created_at FROM draws ORDER BY id DESC LIMIT 3").fetchall()
        if draws:
            dlines = []
            for r in draws:
                try:
                    cl = json.loads(r["cards"] or "[]")
                except Exception:
                    cl = []
                names = "、".join(
                    c.get("name", "") + ("逆位" if c.get("reversed") else "正位") for c in cl)
                dlines.append("- %s %s：%s（问：%s）" % (
                    (r["created_at"] or "")[:10], r["spread"], names, (r["question"] or "")[:40]))
            parts.append("【近期抽牌记录（可自然回访，不要当成新的牌面）】\n" + "\n".join(dlines)[:400])

        if not parts:
            return ""
        block = "\n\n".join(parts)
        if len(block) > max_chars:
            block = block[:max_chars]
        return ("以下是你此前记住的关于这位来访者的背景，仅在相关时自然、克制地使用；"
                "不要生硬复述，更不要把记忆当作本次牌面信息或专业判断依据。\n\n" + block)
    finally:
        conn.close()


def list_facts(limit=200):
    init_db()
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT id,kind,text,pinned,sensitive,last_seen,created_at FROM facts "
            "ORDER BY pinned DESC, id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_draws(limit=50):
    init_db()
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT id,spread,cards,question,created_at FROM draws ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["cards"] = json.loads(d.get("cards") or "[]")
            except Exception:
                d["cards"] = []
            out.append(d)
        return out
    finally:
        conn.close()


def list_profile():
    init_db()
    conn = _conn()
    try:
        rows = conn.execute("SELECT key,value,updated_at FROM profile ORDER BY key").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_fact(fact_id):
    init_db()
    conn = _conn()
    try:
        cur = conn.execute("DELETE FROM facts WHERE id=?", (fact_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_draw(draw_id):
    init_db()
    conn = _conn()
    try:
        cur = conn.execute("DELETE FROM draws WHERE id=?", (draw_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def pin_fact(fact_id, pinned):
    init_db()
    conn = _conn()
    try:
        cur = conn.execute("UPDATE facts SET pinned=? WHERE id=?", (1 if pinned else 0, fact_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def set_profile(key, value):
    init_db()
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO profile(key,value,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, value, _now()))
        conn.commit()
        return True
    finally:
        conn.close()


def delete_profile(key):
    init_db()
    conn = _conn()
    try:
        cur = conn.execute("DELETE FROM profile WHERE key=?", (key,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def forget(text):
    """Delete durable facts whose text mentions the given phrase."""
    n = _norm(text)
    if not n:
        return 0
    init_db()
    conn = _conn()
    try:
        rows = conn.execute("SELECT id,norm FROM facts").fetchall()
        ids = [r["id"] for r in rows if n in (r["norm"] or "")]
        for i in ids:
            conn.execute("DELETE FROM facts WHERE id=?", (i,))
        conn.commit()
        return len(ids)
    finally:
        conn.close()


def forget_recent(n=3):
    """Undo the last n extracted facts (used by 'forget what I just said').

    M3: clamp n to a non-negative integer — SQLite treats LIMIT -1 as
    "unlimited", so a negative n used to delete every stored fact.
    """
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 3
    n = max(0, n)
    if not n:
        return 0
    init_db()
    conn = _conn()
    try:
        rows = conn.execute("SELECT id FROM facts ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        ids = [r["id"] for r in rows]
        for i in ids:
            conn.execute("DELETE FROM facts WHERE id=?", (i,))
        conn.commit()
        return len(ids)
    finally:
        conn.close()


def clear():
    """Wipe all memory (profile, facts, messages, draws)."""
    init_db()
    conn = _conn()
    try:
        for table in ("profile", "facts", "messages", "draws"):
            conn.execute("DELETE FROM " + table)
        conn.commit()
        return True
    finally:
        conn.close()


def stats():
    init_db()
    conn = _conn()
    try:
        def c(t):
            return conn.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
        return {"profile": c("profile"), "facts": c("facts"),
                "messages": c("messages"), "draws": c("draws")}
    finally:
        conn.close()


# ---------- token usage / daily budget ----------

def add_usage(tokens_in=0, tokens_out=0):
    """Accumulate today's token usage (used by the cost guard)."""
    init_db()
    day = datetime.now().strftime("%Y-%m-%d")
    try:
        ti, to = max(0, int(tokens_in or 0)), max(0, int(tokens_out or 0))
    except (TypeError, ValueError):
        ti, to = 0, 0
    if not ti and not to:
        return
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO usage(day,tokens_in,tokens_out,calls) VALUES(?,?,?,1) "
            "ON CONFLICT(day) DO UPDATE SET "
            "tokens_in=tokens_in+excluded.tokens_in, "
            "tokens_out=tokens_out+excluded.tokens_out, calls=calls+1",
            (day, ti, to))
        conn.commit()
    finally:
        conn.close()


def usage_today():
    init_db()
    day = datetime.now().strftime("%Y-%m-%d")
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT tokens_in,tokens_out,calls FROM usage WHERE day=?", (day,)).fetchone()
        if not row:
            return {"day": day, "in": 0, "out": 0, "total": 0, "calls": 0}
        return {"day": day, "in": row["tokens_in"], "out": row["tokens_out"],
                "total": (row["tokens_in"] or 0) + (row["tokens_out"] or 0),
                "calls": row["calls"]}
    finally:
        conn.close()


def usage_history(days=14):
    init_db()
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT day,tokens_in,tokens_out,calls FROM usage ORDER BY day DESC LIMIT ?",
            (max(1, int(days)),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def import_draw(spread, cards_json, question, created_at=""):
    """Insert a draw from a backup, preserving its original timestamp."""
    if not cards_json:
        return False
    init_db()
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO draws(spread,cards,question,created_at) VALUES(?,?,?,?)",
            (spread or "未注明", cards_json, (question or "")[:200],
             created_at or _now()))
        conn.commit()
        return True
    finally:
        conn.close()


def list_messages(limit=5000):
    """Export conversation turns (oldest first) for the backup bundle."""
    init_db()
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT role,content,sensitive,created_at FROM messages "
            "ORDER BY id DESC LIMIT ?", (max(1, int(limit)),)).fetchall()
        return [dict(r) for r in reversed(rows)]
    finally:
        conn.close()


def import_messages(items):
    """Append conversation turns from a backup. Returns inserted count."""
    init_db()
    conn = _conn()
    count = 0
    try:
        for m in items or []:
            if not isinstance(m, dict) or not m.get("content"):
                continue
            role = m.get("role") if m.get("role") in ("user", "assistant") else "user"
            conn.execute(
                "INSERT INTO messages(role,content,sensitive,created_at) VALUES(?,?,?,?)",
                (role, str(m["content"]), 1 if m.get("sensitive") else 0,
                 str(m.get("created_at") or _now())))
            count += 1
        conn.commit()
        return count
    finally:
        conn.close()

