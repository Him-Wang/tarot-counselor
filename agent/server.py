# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""
server.py — Olivia agent local web server (Python stdlib only).

Routes:
  GET  /                 web UI
  GET  /api/config       current config (api_key masked) + presets + knowledge docs
  POST /api/config       save config {backend, base_url, api_key, model, temperature, timeout}
  GET  /api/knowledge    list knowledge docs
  POST /api/test         smoke-test current backend
  POST /api/chat         SSE stream: {"message", "history":[...]} -> data: {"token"} ...
  GET  /api/memory       memory overview (profile/facts/draws/stats)
  POST /api/memory       {op: pin|unpin|delete_fact|delete_draw|profile_set|
                          profile_delete|forget|forget_recent|clear|add_fact, ...}
  GET  /api/plugins      KB notes/stats + vision settings (key masked) + providers
  POST /api/plugins      {op: kb_add|kb_update|kb_delete|kb_pin|kb_archive_memory|
                           kb_archive_draws|kb_clear|kb_export|vision_config|vision_test, ...}
"""

import json
import os
import re
import sys
import time
import datetime
import gzip
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import llm
import provider
import offline
import knowledge
import memory
import tools
import spreads as spreads_mod
import scheduler
import watchers
import goals
import archive
import plugin_kb
import plugin_vision
import plugin_ocr
import plugin_sight
import auth
import backup
import backup_crypto
import secret_store
import tls_server
import demo_mode
import visitor_store
import prompt_context
import card_catalog as card_catalog_mod
import draw_payloads

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(BASE_DIR)
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
PERSONA_DIR = os.path.join(REPO_DIR, "prompts")
INDEX_HTML = os.path.join(BASE_DIR, "index.html")
STATIC_DIR = os.path.join(BASE_DIR, "static")
# 测试隔离：OLIVIA_EXTRAS_FILE 指向临时文件时补牌记录写临时位置（套件自足）。
EXTRAS_LOG = os.environ.get("OLIVIA_EXTRAS_FILE") or os.path.join(BASE_DIR, "data", "extras.jsonl")
VERSION = "1.3.0"

# Filled in main(); loopback keeps auth disabled so local use stays frictionless.
AUTH_STATE = {"enabled": False, "token": "", "throttle": auth.Throttle()}


def _safe_err(e):
    """统一错误出口：细节只进服务端日志，不回显给客户端（str(e) 会带路径/堆栈）。"""
    print("[olivia] request error: %r" % (e,), file=sys.stderr)
    return "操作失败，详情见服务端日志"

PRESETS = {
    "ollama": {
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key": "",
        "model": "qwen2.5:7b",
        "note": "本机 Ollama。先启动 ollama serve 并拉好模型；api key 留空。"
                "端口按你的 Ollama 实际监听端口填（默认 11434，若改过则填实际值，如 11439）。"
                "对本地推理模型会自动关闭 thinking（防止卡住/超时），如需开启在配置里设 think=true。",
    },
    "deepseek-flash": {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-flash",
        "note": "DeepSeek V4.1-Flash：快、便宜，默认带思考。填入你自己的 API key。",
    },
    "deepseek-v4-pro": {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-v4-pro",
        "note": "DeepSeek V4-Pro：更强，适合复杂问题。填入你自己的 API key。",
    },
    "deepseek-chat": {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
        "note": "旧版 deepseek-chat，兼容老配置。填入你自己的 API key。",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
        "note": "旧版别名，已由 deepseek-chat 取代。",
    },
    "anthropic": {
        "protocol": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "api_key": "",
        "model": "claude-sonnet-4-5-20250929",
        "note": "Anthropic Claude（原生 Messages API，流式+工具调用）。填入 Anthropic API key。",
    },
    "gemini": {
        "protocol": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "api_key": "",
        "model": "gemini-2.5-flash",
        "note": "Google Gemini（原生 generateContent SSE，流式+工具调用）。填入 Google AI key。",
    },
    "custom": {
        "base_url": "",
        "api_key": "",
        "model": "",
        "note": "任意 OpenAI 兼容端点，自行填写 base_url / model / api key。",
    },
}

DEFAULT_CONFIG = {
    "backend": "deepseek-flash",
    "protocol": "auto",  # openai / anthropic / gemini / auto（按 base_url 猜）
    "base_url": PRESETS["deepseek-flash"]["base_url"],
    "api_key": "",
    "model": PRESETS["deepseek-flash"]["model"],
    "temperature": 0.8,
    "timeout": 120,
    "tools_enabled": True,
    "memory_enabled": True,
    "prophecy_enabled": False,
    "occult_enabled": False,   # 神秘学模式（通灵 / 召唤 / 仪式）：默认关闭
    "two_phase_draw": True,
    "tone_enabled": True,
    "language": "zh",
    "daily_token_budget": 0,      # 0 = 不限制；单位 token，按天重置
    "max_output_tokens": 0,        # 0 = 交给后端默认
    "max_history_messages": 20,
    "max_history_chars": 24000,
    "max_request_chars": 60000,     # 整包请求字符预算（≈3-6 万 token），超了自动裁剪
    "max_tool_result_chars": 8000,  # 单条工具结果上限，超长截断
    "safety_second_check": False,  # 模糊表达时才额外调用一次分类
}

# 配置收敛（P3）：这几项是产品硬约束，不是用户偏好。
# tools/tone/two_phase 在任何配置（含手工编辑或旧版本残留）里都强制为真；
# 前端早已把它们渲染成「默认开启 · 不可关闭」。保留键名是为了向后兼容
# 老客户端与白盒测试，但值不再受磁盘配置影响。memory_enabled 有自己的
# 开关端点（/api/memory），所以不在这里强制。
LOCKED_DEFAULTS = ("tools_enabled", "tone_enabled", "two_phase_draw")


# P3：load_config() 结果按 config.json 的 mtime 缓存，避免 /api/chat 热路径
# 每次请求都 open + json.load + secret_store.unprotect（DPAPI 非 0 开销）。
# 访客隔离：每位访客自己的 config.json 单独缓存（键 = 配置路径）。
_CONFIG_CACHE = {}


def _config_path():
    """当前作用域的 config.json：访客用自己目录下的，无访客用站长默认。"""
    return visitor_store.scope_path("config.json") or CONFIG_PATH


def load_config(force=False):
    path = _config_path()
    try:
        mtime = os.path.getmtime(path) if os.path.exists(path) else 0.0
    except OSError:
        mtime = 0.0
    entry = _CONFIG_CACHE.get(path) or {}
    cached = entry.get("cfg")
    if not force and cached is not None and entry.get("mtime") == mtime:
        return dict(cached)  # 返回浅拷贝，避免调用方改动污染缓存
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    # API key 密文 -> 明文（只在内存里）；旧配置的明文 key 继续可用，
    # 下一次 save_config 会自动改写成密文。
    enc = str(cfg.pop("api_key_enc", "") or "")
    if not cfg.get("api_key") and enc:
        cfg["api_key"] = secret_store.unprotect(enc)
    for key in LOCKED_DEFAULTS:
        cfg[key] = True
    # 演示模式：配置在离开本函数前就被夹到安全基线（清 key、强制离线、关记忆）。
    # 非演示进程下 enforce() 只返回浅拷贝，行为不变。
    cfg = demo_mode.enforce(cfg)
    _CONFIG_CACHE[path] = {"mtime": mtime, "cfg": cfg}
    return dict(cfg)


def _saved_key_enc():
    """只读磁盘上的密钥密文；load_config() 会把它弹出来解密，这里要的是原始值。"""
    path = _config_path()
    if not os.path.exists(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return str((json.load(f) or {}).get("api_key_enc") or "")
    except Exception:
        return ""


def save_config(cfg, drop_key=False):
    """写配置。

    api_key 留空 == 「不覆盖」：界面上那格永远不回填（设置页重开时是空的），
    以前这里一律 pop 掉 api_key_enc，于是「保存一次 → key 就没了」。
    现在留空就把磁盘上已有的密文原样搬回来；真要抹掉用 drop_key=True
    （设置里那个「清除已保存的密钥」按钮）。
    """
    path = _config_path()
    disk = dict(cfg)
    key = str(disk.pop("api_key", "") or "")
    if drop_key:
        disk.pop("api_key_enc", None)
    elif key:
        disk["api_key_enc"] = secret_store.protect(key)
    else:
        prev = _saved_key_enc()
        if prev:
            disk["api_key_enc"] = prev
        else:
            disk.pop("api_key_enc", None)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(disk, f, ensure_ascii=False, indent=2)
    secret_store.harden(path)
    _CONFIG_CACHE.pop(path, None)  # 让下一次 load_config 重新读盘


def _lang(cfg=None):
    lang = str((cfg or load_config()).get("language") or "zh").lower()
    return "en" if lang.startswith("en") else "zh"


def load_persona(cfg=None):
    return prompt_context.load_persona(cfg)


def load_prophecy(cfg=None):
    return prompt_context.load_prophecy(cfg)


def load_occult(cfg=None):
    return prompt_context.load_occult(cfg)


def load_tone(cfg=None):
    return prompt_context.load_tone(cfg)


def now_context(cfg=None):
    return prompt_context.now_context(cfg)


# ---- 两阶段抽牌：先出牌不解读，等来访者给出问题后再解读同一副牌 ----
# 所有请求都带 session_id；新会话在 UI 里换一个 id，服务端状态随之隔离。
_pending_draws = {}          # session_id -> {"result": ..., "at": timestamp}
_awaiting_spread = {}        # session_id -> {"at": ...}：已问过「用哪个牌阵」，等来访者回答
_last_spreads = {}           # session_id -> {"result": ..., "at": ...}：最近一次解读过的牌，供补牌复用
_PENDING_TTL = 30 * 60       # 30 分钟后未提问，自动放弃这副牌 / 这次选阵

# ---- 占卜档案：解读完成后请来访者亲口说情绪词，答复后落一条 JSON ----
# 流程：解读轮收尾 -> emit {"emotion_ask":...} -> 前端问一下 -> 来访者点情绪 chip
# 或自己打字 -> POST /api/archive {op:"add", ...} 写入。Olivia 只问、只记用户说的，
# 绝不从文本猜、也不替用户点选；情绪词未得到答复前不写档案。
_EMOTION_TTL = 30 * 60
_pending_archive = {}        # session_id -> {result, question, points, spread, at}


# 补牌必须由来访者显式提出（界面上也有「补一张」按钮），模型不能自己补。
_EXTRA_RE = re.compile(r"(补一张|补牌|补个牌|再来一张|再补一张|加一张)")


def _extra_requested(message):
    return bool(_EXTRA_RE.search(str(message or "")))


def _extra_reason(message):
    """补牌理由：把「补一张牌：」这类前缀去掉，剩下的算理由。"""
    text = _EXTRA_RE.sub("", str(message or ""))
    # 「补一张牌」里剩余的量词/名词残渣（牌、张、个、来）也要清掉
    text = re.sub(r"^[\s：:，,、.。]*[牌张个来]?[\s：:，,、.。]*", "", text)
    return text.strip()[:200]


def _record_extra(sid, result, card):
    """补牌留痕：哪天、对哪副牌、因为什么补的，都记一笔，方便回看是否越界。"""
    try:
        _xp = visitor_store.scope_path("extras.jsonl") or EXTRAS_LOG
        os.makedirs(os.path.dirname(_xp), exist_ok=True)
        with open(_xp, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "session": sid,
                "spread": result.get("spread", ""),
                "question": result.get("question", ""),
                "name": card.get("name", ""),
                "orientation": card.get("orientation", ""),
                "reason": card.get("reason", ""),
            }, ensure_ascii=False) + "\n")
    except Exception as e:
        print("[extras] log failed: %s" % e)


def _purge_pending():
    now = time.time()
    for sid in [k for k, v in _pending_draws.items()
                if now - v.get("at", 0) > _PENDING_TTL]:
        _pending_draws.pop(sid, None)
    for sid in [k for k, v in _awaiting_spread.items()
                if now - v.get("at", 0) > _PENDING_TTL]:
        _awaiting_spread.pop(sid, None)
    for sid in [k for k, v in _last_spreads.items()
                if now - v.get("at", 0) > _PENDING_TTL]:
        _last_spreads.pop(sid, None)
    # 占卜档案等情绪答复的排队也按 TTL 回收，避免长期挂着无人认领的记录
    for sid in [k for k, v in _pending_archive.items()
                if now - v.get("at", 0) > _EMOTION_TTL]:
        _pending_archive.pop(sid, None)


# ---- F1：把两阶段抽牌的中间态落到磁盘，服务重启/换设备后用同一 session_id 可续 ----
# 测试隔离：OLIVIA_PENDING_FILE 指向临时文件时快照写临时位置（套件自足）。
_PENDING_FILE = os.environ.get("OLIVIA_PENDING_FILE") or os.path.join(BASE_DIR, "data", "pending_state.json")


def _persist_pending():
    """原子写一份 pending 快照（best-effort，失败不影响主流程）。"""
    try:
        _pp = visitor_store.scope_path("pending_state.json") or _PENDING_FILE
        os.makedirs(os.path.dirname(_pp), exist_ok=True)
        snapshot = {
            "pending_draws": _pending_draws,
            "awaiting_spread": _awaiting_spread,
            "last_spreads": _last_spreads,
            "pending_archive": _pending_archive,
        }
        tmp = _pp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False)
        os.replace(tmp, _pp)
    except Exception as e:
        print("[pending] persist failed: %s" % e)


def _load_pending():
    global _pending_draws, _awaiting_spread, _last_spreads, _pending_archive
    try:
        if os.path.isfile(_PENDING_FILE):
            with open(_PENDING_FILE, "r", encoding="utf-8") as f:
                snap = json.load(f) or {}
            _pending_draws = snap.get("pending_draws") or {}
            _awaiting_spread = snap.get("awaiting_spread") or {}
            _last_spreads = snap.get("last_spreads") or {}
            _pending_archive = snap.get("pending_archive") or {}
    except Exception:
        pass


_load_pending()
import atexit
atexit.register(_persist_pending)


# ---- 今日一牌：每天真随机抽一次并落库（memory.daily_card_today） ----


def _draw_requested(message):
    """粗判这条消息是否在要求（重新）抽牌，用来避免旧牌面污染新一轮。"""
    text = str(message or "")
    words = ("抽牌", "抽一张", "抽三张", "抽几张", "再抽", "重新抽", "帮我抽",
             "占卜", "看牌", "牌阵", "抽个", "抽到")
    return any(w in text for w in words)


def _pick_spread(message):
    """从消息里识别牌阵名；未指定时用默认牌阵。抽牌是本地动作，
    牌阵选择也必须在本地完成，不能依赖模型。"""
    text = str(message or "")
    # 牌阵名优先匹配长名（如「凯尔特十字」先于任何短词）
    for name in sorted(spreads_mod.SPREADS.keys(), key=len, reverse=True):
        if name in text:
            return name
    # 口语化的「一张 / 1张」按单张处理
    if "一张" in text or "1张" in text:
        return "单张"
    return "三张"


def _named_spread(message):
    """若消息明确点名了某个牌阵，返回其规范名称；否则 None。
    牌阵选择是本地动作，不能用模型猜。"""
    text = str(message or "")
    # 常见口语别名 -> 规范牌阵名
    aliases = {
        "单张牌": "单张", "一张牌": "单张",
        "三张牌阵": "三张", "三张牌": "三张",
        "二择一": "二选一", "二选一牌阵": "二选一",
    }
    for alias, canonical in aliases.items():
        if alias in text:
            return canonical
    for name in sorted(spreads_mod.SPREAD_DEFS, key=lambda d: len(d["name"]), reverse=True):
        if name["name"] in text:
            return name["name"]
    # 口语的「一张 / 1张」等价于点名单张牌阵
    if "一张" in text or "1张" in text:
        return "单张"
    return None


def _spread_choice_reply():
    """选阵轮的引导语（本地生成，不经过 LLM）；牌阵本身走结构化按钮。"""
    return "好的呀，抽牌之前我们先定一个牌阵——点下面任意一个就好。"


def _spread_choices():
    """本地生成的牌阵按钮数据，按类别分组；前端据此渲染可点击按钮。"""
    groups = {}
    for d in spreads_mod.SPREAD_DEFS:
        groups.setdefault(d.get("category", "其他"), []).append({
            "name": d["name"],
            "count": len(d.get("positions", [])),
            "desc": d.get("desc", ""),
            "positions": [{"name": p[0], "meaning": p[1]}
                          for p in d.get("positions", [])],
        })
    return {
        "groups": [{"category": k, "items": v} for k, v in groups.items()],
        "auto": "三张",  # “你帮我选”按钮落到最常见的三张牌阵
    }


def _spread_choice_from_reply(message):
    """把「就三张吧」「凯尔特十字」这样的回答映射到牌阵名。"""
    named = _named_spread(message)
    if named:
        return named
    text = str(message or "")
    if "帮我选" in text or "你选" in text or "随便" in text or "默认" in text:
        return "三张"
    return None


def _cards_payload(result):
    return draw_payloads._cards_payload(result)


def _pick_payload(spread):
    return draw_payloads._pick_payload(spread)


def _brief_card(text, limit=72):
    return card_catalog_mod._brief_card(text, limit)


def card_catalog(lang=None):
    return card_catalog_mod.card_catalog(lang=lang)


def _add_usage(totals, usage):
    return draw_payloads._add_usage(totals, usage)


def _pending_context(result, question):
    return draw_payloads._pending_context(result, question)


def _request_budget(cfg):
    """整包请求的字符预算。1 个汉字/token 粗估 1-2 字符，取保守值。"""
    try:
        return max(8000, int(cfg.get("max_request_chars") or 60000))
    except (TypeError, ValueError):
        return 60000


def _tool_result_cap(cfg):
    try:
        return max(1000, int(cfg.get("max_tool_result_chars") or 8000))
    except (TypeError, ValueError):
        return 8000


def _msgs_chars(msgs):
    """粗估整包请求的字符数（含 tool_calls 参数与消息结构开销）。"""
    n = 0
    for m in msgs:
        n += 96
        n += len(str(m.get("content") or ""))
        for tc in (m.get("tool_calls") or []):
            fn = tc.get("function") or {}
            n += len(str(fn.get("arguments") or "")) + 96
    return n


def _fit_messages(msgs, max_chars, emergency=False):
    """把整包请求压进 max_chars 字符预算内。

    背景：system 段 + 客户端历史 + agentic 循环里累积的工具结果以前都没有
    总量上限，一旦超过模型的输入窗口（常见报错：
    "Range of input length should be [1, 1048576]"）就直接 400，整个回合失败。

    裁剪顺序（normal）：
      1. 丢最旧的非 system 消息（最新 user 消息永远保留）；
      2. 仍超 → 从 system 尾部按「---」分段剥掉附加段落（人格首段不动）；
      3. 仍超 → 硬截断最旧的非 system 消息正文。
    emergency=True（已被 400 拒绝后的紧急瘦身）：只留 system 首段 + 最新
    user 消息，user 消息超长则保留尾部。
    """
    if not isinstance(msgs, list) or not msgs:
        return msgs

    if emergency:
        head = msgs[0] if msgs and msgs[0].get("role") == "system" else None
        last_user = None
        for m in reversed(msgs):
            if m.get("role") == "user":
                last_user = m
                break
        if head is not None:
            blocks = str(head.get("content", "")).split("\n\n---\n")
            head["content"] = blocks[0]
            if len(head["content"]) > max_chars // 2:
                head["content"] = (head["content"][:max_chars // 2]
                                   + "\n…[紧急瘦身：system 已截断]")
        out = []
        if head is not None:
            out.append(head)
        if last_user is not None:
            keep = max(2000, max_chars // 4)
            c = str(last_user.get("content") or "")
            out.append({"role": "user", "content": c[-keep:] if len(c) > keep else c})
        return out

    if _msgs_chars(msgs) <= max_chars:
        return msgs

    work = list(msgs)
    # 1) 丢最旧的非 system 消息（system + 最新 user 至少保留）
    while _msgs_chars(work) > max_chars and len(work) > 2:
        for i, m in enumerate(work):
            if m.get("role") != "system":
                del work[i]
                break
        else:
            break
    # 2) 剥 system 尾部段落
    if _msgs_chars(work) > max_chars and work and work[0].get("role") == "system":
        blocks = str(work[0].get("content", "")).split("\n\n---\n")
        while len(blocks) > 1 and _msgs_chars(work) > max_chars:
            blocks.pop()
        work[0]["content"] = "\n\n---\n".join(blocks)
    # 3) 硬截断最旧的非 system 消息
    if _msgs_chars(work) > max_chars:
        for m in work:
            if m.get("role") == "system":
                continue
            c = str(m.get("content") or "")
            if len(c) > 200:
                m["content"] = c[: max(200, max_chars // 8)] + "\n…[上下文过长已截断]"
                if _msgs_chars(work) <= max_chars:
                    break
    return work


def _tool_msg(c, result, cap):
    """工具结果消息；单条超 cap 字符时截断（json.dumps 的大结果最常见的膨胀源）。"""
    content = json.dumps(result, ensure_ascii=False)
    if len(content) > cap:
        content = content[:cap] + "\n…[工具结果过长，已截断]"
    return {
        "role": "tool",
        "tool_call_id": c.get("id", ""),
        "content": content,
    }


def _stream_with_shrink(msgs, cfg, tools=None):
    """发请求前按预算裁剪 msgs；若仍被 400「input length / too long」拒绝，
    紧急瘦身（只留 system 首段 + 最新 user 消息）再试一次，而不是让整个回合失败。"""
    budget = _request_budget(cfg)
    msgs = _fit_messages(msgs, budget)

    def attempt(m_list):
        return provider.stream_chat_events(m_list, cfg, tools=tools)

    try:
        stream = attempt(msgs)
        for ev in stream:
            yield ev
    except RuntimeError as e:
        text = str(e).lower()
        if "input length" not in text and "too long" not in text:
            raise
        print("[chat] request exceeded model window (%s); emergency shrink + retry"
              % e)
        for ev in attempt(_fit_messages(msgs, budget, emergency=True)):
            yield ev


ASK_AFTER_DRAW = draw_payloads.ASK_AFTER_DRAW
MEDITATE_TEXT = draw_payloads.MEDITATE_TEXT



def mask(cfg):
    out = dict(cfg)
    k = out.get("api_key", "")
    out["api_key_set"] = bool(k)
    # S8：只暴露末 4 位，不再发前 6 + 后 4（降低 key 泄露面）。
    out["api_key"] = ("…" + k[-4:]) if len(k) > 4 else ("****" if k else "")
    return out


def _effective_api_key(cfg, supplied):
    """Return the key to actually use; ignore masked display placeholders.

    mask() renders short keys as '****' and long keys as 'abxxxx...wxyz'.
    Neither string is a real key and neither may be sent to the provider.
    """
    if not isinstance(supplied, str) or not supplied:
        return cfg.get("api_key", "")
    if supplied in ("****", "***") or "\u2026" in supplied:
        return cfg.get("api_key", "")
    return supplied


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # P1：启用 keep-alive，减少每请求握手/建线程

    def log_message(self, *args):
        pass  # quiet

    # ---------- auth helpers ----------
    def _cookies(self):
        out = {}
        for part in (self.headers.get("Cookie") or "").split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                out[k.strip()] = v.strip()
        return out

    def _query(self):
        from urllib.parse import parse_qs
        if "?" not in self.path:
            return {}
        return {k: v[0] for k, v in parse_qs(self.path.split("?", 1)[1]).items()}

    def _authorized(self):
        if not AUTH_STATE["enabled"]:
            return True
        supplied = (self.headers.get("X-Olivia-Token")
                    or self._cookies().get(auth.COOKIE_NAME))
        # query token 只留给 /api/pair（页面加载时尚无 Cookie 的唯一入口），
        # 其余路由不接受 URL 里的 token——它会进日志、代理与历史记录。
        if not supplied and self.path.split("?")[0] == "/api/pair":
            supplied = self._query().get("token", "")
        return auth.verify(AUTH_STATE["token"], supplied)

    def _client_ip(self):
        return (self.client_address or ("", 0))[0]

    def _deny(self):
        self._send_json({
            "error": "unauthorized",
            "auth_required": True,
            "hint": "输入电脑端控制台显示的配对码",
        }, 401)

    def _send_json(self, obj, status=200, headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        body, enc = self._gzip_body(body, "application/json")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if enc:
            self.send_header("Content-Encoding", enc)
            self.send_header("Vary", "Accept-Encoding")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _gzip_body(self, body, ctype):
        """P2：对可压缩的文本类响应做 gzip（纯 stdlib）。JPEG 等已压缩资源不动。"""
        if "gzip" not in (self.headers.get("Accept-Encoding") or ""):
            return body, None
        if len(body) < 1024:
            return body, None
        if not any(t in ctype for t in ("text/", "javascript", "json", "svg", "manifest")):
            return body, None
        return gzip.compress(body, 6), "gzip"

    def _send_static(self, root_dir, rel, ctype, cache="public, max-age=86400"):
        """安全地发送 root_dir 下的静态文件（禁止路径穿越）。"""
        rel = rel.split("?")[0]
        target = os.path.abspath(os.path.join(root_dir, rel))
        root_abs = os.path.abspath(root_dir)
        if not target.startswith(root_abs + os.sep) or not os.path.isfile(target):
            self._send_json({"error": "not found"}, 404)
            return
        try:
            with open(target, "rb") as f:
                body = f.read()
        except Exception:
            self._send_json({"error": "not found"}, 404)
            return
        body, enc = self._gzip_body(body, ctype)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if enc:
            self.send_header("Content-Encoding", enc)
            self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        self.wfile.write(body)


    def _body(self):
        """读 JSON body；解析失败置 self._bad_body，调用方回 400 而不是静默 {} """
        self._bad_body = False
        try:
            n = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            self._bad_body = True
            return {}
        if n < 0 or n > 10 * 1024 * 1024:  # m9: reject oversized bodies (10 MB cap)
            self._bad_body = True
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
        except Exception:
            self._bad_body = True
            return {}


    def do_GET(self):
        p = self.path.split("?")[0]
        # 访客隔离：按 X-Olivia-Visitor 头进入该访客的数据作用域（无头 = 站长本地）
        visitor_store.set_visitor(self.headers.get("X-Olivia-Visitor", ""))
        if demo_mode.enabled():
            demo_mode.reset_in_memory_state(
                _pending_draws, _awaiting_spread, _last_spreads, _pending_archive)
            _persist_pending()  # demo：清掉磁盘快照，别让重启后复活旧牌

        # ---- PWA / 拆分后的静态资源（不需要鉴权）----
        if p == "/manifest.webmanifest":
            self._send_static(STATIC_DIR, "manifest.webmanifest",
                              "application/manifest+json", "no-cache")
            return
        if p == "/sw.js":
            self._send_static(STATIC_DIR, "sw.js",
                              "application/javascript; charset=utf-8", "no-cache")
            return
        if p == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if p.startswith("/static/"):
            ctypes = {
                ".css": "text/css; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".svg": "image/svg+xml",
                ".png": "image/png",
                ".json": "application/json; charset=utf-8",
            }
            ext = os.path.splitext(p)[1].lower()
            self._send_static(STATIC_DIR, p[len("/static/"):],
                              ctypes.get(ext, "application/octet-stream"))
            return

        if p in ("/cards", "/cards/"):
            self._send_static(BASE_DIR, "cards.html",
                              "text/html; charset=utf-8", "no-cache")
            return
        if p in ("/care", "/care/"):
            self._send_static(BASE_DIR, "care.html",
                              "text/html; charset=utf-8", "no-cache")
            return
        if p in ("/safety", "/safety/"):
            self._send_static(BASE_DIR, "safety.html",
                              "text/html; charset=utf-8", "no-cache")
            return
        if p in ("/", "/index.html"):
            try:
                with open(INDEX_HTML, "rb") as f:
                    body = f.read()
            except Exception:
                body = b"<h1>index.html missing</h1>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            if (AUTH_STATE["enabled"]
                    and auth.verify(AUTH_STATE["token"], self._query().get("token", ""))):
                self.send_header(
                    "Set-Cookie",
                    "%s=%s; Path=/; Max-Age=31536000; SameSite=Lax; HttpOnly"
                    % (auth.COOKIE_NAME, AUTH_STATE["token"]))
            self.end_headers()
            self.wfile.write(body)
            return

        # ---- 局域网模式：/api/* 需要配对码 ----
        if p.startswith("/api/") and not self._authorized():
            self._deny()
            return

        if p == "/api/cards":
            self._send_json({"cards": card_catalog(lang=_lang(load_config()))})
            return
        if p == "/api/config":
            cfg = load_config()
            self._send_json({
                "config": mask(cfg),
                "presets": PRESETS,
                "docs": knowledge.list_docs(
                    include_occult=cfg.get("occult_enabled", False), lang=_lang(cfg)),
                "spreads": spreads_mod.list_spreads(),
                "usage": memory.usage_today(),
                "version": VERSION,
                "auth": {
                    "required": AUTH_STATE["enabled"],
                    "paired": self._authorized(),
                },
                **demo_mode.public_config(),
            })
        elif p in ("/api/backup", "/api/backup/encrypted"):
            if visitor_store.current():
                # 备份是站长级文件（含全站配置与站长私人数据），访客不可导出
                self._send_json({"ok": False, "error": "备份仅站长可用"}, 403)
                return
            payload = backup.build(BASE_DIR)
            raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            if p == "/api/backup/encrypted":
                # 口令只经请求头传入，不落盘、不进查询串、不写日志。
                # 没给口令就明确拒绝，绝不退回明文（避免"以为加密了其实没加密"）。
                phrase = self.headers.get("X-Olivia-Passphrase", "")
                if not phrase:
                    self._send_json(
                        {"ok": False, "error": "缺少 X-Olivia-Passphrase 请求头"}, 400)
                    return
                try:
                    raw = backup_crypto.encrypt(raw, phrase)
                except Exception as e:
                    self._send_json({"ok": False, "error": _safe_err(e)}, 400)
                    return
                filename, ctype = "olivia-backup.olivia", "application/octet-stream"
            else:
                filename, ctype = "olivia-backup.json", "application/json; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition",
                             'attachment; filename="%s"' % filename)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif p == "/api/knowledge":
            cfg = load_config()
            self._send_json({"docs": knowledge.list_docs(
                include_occult=cfg.get("occult_enabled", False), lang=_lang(cfg))})
        elif p.startswith("/cards/"):
            self._send_static(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cards"),
                              p[len("/cards/"):], "image/jpeg")
        elif p == "/api/memory":
            self._send_json({
                "enabled": load_config().get("memory_enabled", True),
                "profile": memory.list_profile(),
                "facts": memory.list_facts(),
                "draws": memory.list_draws(),
                "stats": memory.stats(),
            })
        elif p == "/api/schedule":
            self._send_json({
                "status": scheduler.status(),
                "tasks": scheduler.list_tasks(),
                "outbox": scheduler.list_outbox(),
                "watchers": watchers.list_watchers(),
                "watcher_events": watchers.list_events(limit=50),
                "goals": goals.list_goals(),
                "goal_stats": goals.stats(),
            })
        elif p == "/api/goals":
            self._send_json({
                "goals": goals.list_goals(),
                "stats": goals.stats(),
            })
        elif p == "/api/archive":
            q = self.path.split("?", 1)[1] if "?" in self.path else ""
            from urllib.parse import parse_qs
            params = parse_qs(q)
            user = (params.get("user") or [""])[0]
            topic = (params.get("topic") or [""])[0]
            query = (params.get("query") or [""])[0]
            recs = archive.search(query=query, user=user or None, topic=topic, limit=100)
            self._send_json({"records": recs, "stats": archive.stats()})
        elif p == "/api/plugins":
            self._send_json({
                "kb": {
                    "notes": plugin_kb.list_notes(limit=200),
                    "stats": plugin_kb.stats(),
                },
                "vision": plugin_sight.settings(),
            })
        elif p == "/api/daily":
            self._send_json(memory.daily_card_today(lang=_lang(load_config())))
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        # 访客隔离：按 X-Olivia-Visitor 头进入该访客的数据作用域（无头 = 站长本地）
        visitor_store.set_visitor(self.headers.get("X-Olivia-Visitor", ""))
        try:
            self._do_POST()
        finally:
            _persist_pending()
            visitor_store.clear()

    def _do_POST(self):
        p = self.path.split("?")[0]
        if demo_mode.enabled():
            demo_mode.reset_in_memory_state(
                _pending_draws, _awaiting_spread, _last_spreads, _pending_archive)
        body = self._body()
        if getattr(self, "_bad_body", False):
            # body 解析失败：明确 400，别让路由拿着 {} 当正常请求处理
            self._send_json({"ok": False, "error": "请求体不是合法 JSON"}, 400)
            return
        _visitor = visitor_store.current()
        if _visitor:
            # 不同访客的 session 状态（待解读的牌、等牌阵等）在进程内也不能串
            body["session_id"] = _visitor + ":" + str(body.get("session_id") or "default")

        # ---- 配对：唯一不需要既有 Cookie 的 POST ----
        if p == "/api/pair":
            if not AUTH_STATE["enabled"]:
                self._send_json({"ok": True, "auth_required": False})
                return
            ip = self._client_ip()
            if AUTH_STATE["throttle"].blocked(ip):
                self._send_json({"ok": False, "error": "尝试次数过多，请稍后再试"}, 429)
                return
            if auth.verify(AUTH_STATE["token"], body.get("code", "")):
                AUTH_STATE["throttle"].clear(ip)
                self._send_json({"ok": True}, headers={
                    "Set-Cookie": "%s=%s; Path=/; Max-Age=31536000; SameSite=Lax; HttpOnly"
                    % (auth.COOKIE_NAME, AUTH_STATE["token"])})
            else:
                AUTH_STATE["throttle"].fail(ip)
                self._send_json({"ok": False, "error": "配对码不正确"}, 401)
            return

        if p.startswith("/api/") and not self._authorized():
            self._deny()
            return

        # 访客隔离：这些端点是站长级全局文件（整站备份 / 全局插件配置），
        # 访客不能改——否则一个人导出站长的私人数据、或改所有人的插件开关。
        # （/api/config 不拦：访客的 config.json 在 visitors/<id>/ 下，是各自的一份
        #  设置——API key / 模型 / 语言都独立，不再共用站长的 api。）
        if visitor_store.current() and p in (
                "/api/backup", "/api/plugins"):
            self._send_json({"ok": False, "error": "站点级设置由站长管理，访客不能修改"}, 403)
            return

        # 只读演示模式：纯写端点一律拒绝（403），/api/chat 与 /api/pick 是演示主流程，
        # 保留但在内部用 should_persist() 跳过落库。
        if demo_mode.enabled() and p in (
                "/api/config", "/api/backup", "/api/memory", "/api/schedule",
                "/api/goals", "/api/archive", "/api/plugins"):
            try:
                demo_mode.guard_write("POST " + p)
            except demo_mode.DemoReadOnly as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 403)
                return

        if p == "/api/config":
            cfg = load_config()
            for k in ("backend", "protocol", "base_url", "api_key", "model", "temperature", "timeout",
                      "think", "tools_enabled", "memory_enabled", "prophecy_enabled", "occult_enabled",
                      "two_phase_draw", "tone_enabled", "language", "daily_token_budget",
                      "max_output_tokens", "max_history_messages", "max_history_chars",
                      "max_request_chars", "max_tool_result_chars",
                      "safety_second_check"):
                if k in body:
                    cfg[k] = body[k]
            # M1: never overwrite a saved key with a masked display string.
            # mask() returns "****" for short keys (len<=10) and "xxxx…yyyy"
            # for long ones; both are placeholders, not real keys.
            supplied_key = body.get("api_key")
            if isinstance(supplied_key, str) and (
                supplied_key in ("****", "***") or "…" in supplied_key
            ):
                cfg["api_key"] = load_config().get("api_key", "")
            save_config(cfg, drop_key=bool(body.get("api_key_clear")))
            fresh = load_config()
            self._send_json({"ok": True, "config": mask(fresh),
                             "usage": memory.usage_today()})

        elif p == "/api/backup":
            try:
                payload = body
                # 加密导入：body 是 {"encrypted": true, "passphrase": "...", "blob": [...]}。
                # blob 以数字数组传来（JSON 无法直接放 bytes）；导入成功/口令错都给明确回执。
                if body.get("encrypted"):
                    blob = bytes(int(b) for b in (body.get("blob") or []))
                    phrase = str(body.get("passphrase") or "")
                    raw = backup_crypto.decrypt(blob, phrase)
                    payload = json.loads(raw.decode("utf-8"))
                counts = backup.restore(payload, BASE_DIR)
                self._send_json({"ok": True, "counts": counts})
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 400)

        elif p == "/api/test":
            # Issue #1: the "test connection" button must probe the values
            # currently shown in the form, not the last saved ones. The UI
            # posts collectConfig(); overlay every connection-relevant field
            # from the request WITHOUT persisting anything. A masked key
            # placeholder falls back to the saved real key.
            saved = load_config()
            effective_key = _effective_api_key(saved, body.get("api_key"))
            cfg = dict(saved)
            for k in ("backend", "protocol", "base_url", "api_key", "model", "temperature",
                      "timeout", "think", "tools_enabled", "memory_enabled",
                      "prophecy_enabled", "occult_enabled", "tone_enabled", "two_phase_draw"):
                if k in body:
                    cfg[k] = body[k]
            cfg["api_key"] = effective_key
            try:
                reply = provider.check(cfg)
                self._send_json({"ok": True, "reply": reply})
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)})

        elif p == "/api/random-draw":
            # ---- 一键真随机抽牌：走 OS 内核熵（SystemRandom），每次都不同 ----
            # 不产生、不暴露任何可复现的数字；与手选 /api/pick 是两条完全独立的路径。
            sid = str(body.get("session_id") or "default")
            spread = str(body.get("spread") or "")
            if spread and spread not in spreads_mod.SPREADS:
                self._send_json({"ok": False, "error": "未知牌阵：%s" % spread}, 400)
                return
            spread = spread or "三张"
            result = tools.draw_cards_random(spread=spread,
                                             question=str(body.get("question") or ""))
            _pending_draws[sid] = {"result": result, "at": time.time()}
            # 同步到 _last_spreads：🎲 抽完后点「补一张」要能在这副牌上补（M1）。
            _last_spreads[sid] = {"result": result, "at": time.time()}
            if demo_mode.should_persist():
                try:
                    memory.record_draw(result, "")
                except Exception as e:
                    print("[random-draw] record draw failed: %s" % e)
            self._send_json({
                "ok": True,
                "cards": _cards_payload(result),
                "ask": ASK_AFTER_DRAW,
            })

        elif p == "/api/pick":
            # ---- 手动选牌落位：来访者挑好的牌按顺序铺进牌位 ----
            # 选牌是本地动作，不调用模型；落位后进入正常的「提问 → 解读」两阶段。
            sid = str(body.get("session_id") or "default")
            spread = str(body.get("spread") or "三张")
            if spread not in spreads_mod.SPREADS:
                self._send_json({"ok": False, "error": "未知牌阵：%s" % spread}, 400)
                return
            meta = spreads_mod.SPREAD_META.get(spread) or {}
            need = len(meta.get("positions") or [])
            picks = body.get("picks")
            clean = []
            if isinstance(picks, list):
                for v in picks:
                    try:
                        idx = int(v)
                    except (TypeError, ValueError):
                        continue
                    if 0 <= idx < len(tools.DECK) and idx not in clean:
                        clean.append(idx)
            if len(clean) < need:
                self._send_json(
                    {"ok": False, "error": "还需要选择 %d 张牌" % (need - len(clean))}, 400)
                return
            result = tools.draw_cards(spread=spread, picks=clean[:need])
            _pending_draws[sid] = {"result": result, "at": time.time()}
            if demo_mode.should_persist():
                try:
                    memory.record_draw(result, "")
                except Exception as e:
                    print("[pick] record draw failed: %s" % e)
            self._send_json({
                "ok": True,
                "cards": _cards_payload(result),
                "ask": ASK_AFTER_DRAW,
            })

        elif p == "/api/chat":
            message = body.get("message", "")
            history = body.get("history", [])
            images = body.get("images", [])  # list of data URLs from the UI
            sid = str(body.get("session_id") or "default")
            cfg = load_config()
            cfg["api_key"] = _effective_api_key(cfg, body.get("api_key"))
            if demo_mode.enabled():
                # 演示模式下 body 注入的 key 必须被再次剥掉，杜绝单次请求偷跑联网。
                cfg = demo_mode.enforce(cfg)
            # 离线整理降级：没有可用 key（或模型调用失败）时，不伪装 AI，
            # 只客观整理本地已抽的牌。抽牌本身永远可用，与这个标志无关。
            _offline = offline.is_offline(cfg)

            # ---- 每日 token 预算 ----
            # 超预算不报错、不装死：自动切到离线整理，本地抽牌/读牌仍然可用。
            try:
                _budget = int(cfg.get("daily_token_budget") or 0)
            except (TypeError, ValueError):
                _budget = 0
            _used_today = memory.usage_today()["total"]
            _budget_hit = bool(_budget and _used_today >= _budget)
            if _budget_hit:
                _offline = True

            # ---- 安全闸门（服务端权威）----
            # 危机判定绝不交给模型"自觉调用 crisis_check"：那是个工具，
            # 模型可能不调、也可能抽完牌才调。这里在 /api/chat 的最入口、
            # 早于视觉识别 / 抽牌 / LLM / 记忆写入，一律先过闸门。
            # 命中即切断：牌不发、图不识别、话不进模型、记忆不落库。
            import safety as _safety
            _crisis = _safety.detect(message)
            # 可选的语言学兜底：正则没命中、但出现「不想存在 / better off without me」
            # 这类模糊表达时，才额外让模型做一次 YES/NO 分类（默认关闭）。
            if (not _crisis and not _offline and cfg.get("safety_second_check")
                    and _safety.needs_second_check(message)):
                try:
                    probe = [
                        {"role": "system", "content": _safety.SECOND_CHECK_PROMPT},
                        {"role": "user", "content": str(message)[:800]},
                    ]
                    buf = []
                    for ev in provider.stream_chat_events(probe, cfg, tools=None):
                        if ev["type"] == "token":
                            buf.append(ev["text"])
                    if _safety.parse_second_check("".join(buf)):
                        _crisis = "unknown"
                except Exception as _se:
                    print("[safety] second check skipped: %s" % _se)

            if _crisis:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("Connection", "close")  # P1：SSE 无 Content-Length，必须显式关连接
                self.close_connection = True
                self.end_headers()

                def _emit_gate(obj):
                    self.wfile.write(
                        ("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))
                    self.wfile.flush()

                _emit_gate({"safety": _crisis})
                _emit_gate({"token": _safety.response_for(_crisis, lang=_lang(cfg))})
                _emit_gate({"done": True})
                return
            # 历史里若残留危机文本（上一轮被拦截的话前端仍会记进 history），
            # 也一并剔除，避免模型拿到危机上下文继续占卜。
            history = [h for h in history
                       if not (isinstance(h, dict)
                               and _safety.detect(str(h.get("content", ""))))]

            # ---- vision bridge（统一看图管线）：本机 OCR 优先，云端视觉按需升级 ----
            # plugin_sight 把 OCR / VLM 两条通道收成一个入口；详见其模块文档。
            sight = plugin_sight.describe(images, question=message)
            vision_ctx = sight.context
            ocr_text = sight.note

            # explicit "forget" command -> handled locally, streamed as a reply
            import re as _re
            preset_reply = None
            if _re.search(r"(忘掉|忘记|删掉|清除)(刚才|刚刚|前面|上次)?(说的|记的|记住的|这段|这些|线索)", message) \
                    or _re.search(r"忘掉刚才|忘记刚才", message):
                n = memory.forget_recent(3)
                preset_reply = ("好，我已经忘掉最近记下的 %d 条线索。" % n) if n \
                    else "我这边没有找到刚记下的内容。"

            # ---- 两阶段抽牌：选阵 -> 出牌 -> 提问 -> 解读 ----
            _purge_pending()
            two_phase = bool(cfg.get("two_phase_draw", True))
            pending = _pending_draws.get(sid) if two_phase else None
            pending_result = pending.get("result") if pending else None
            asks_draw = _draw_requested(message)
            # 来访者正在回答「用哪个牌阵」：把回答映射成牌阵名，直接抽牌。
            waiting_spread = sid in _awaiting_spread and two_phase
            # 「补一张」里也含「一张」，不能让选阵回答把它误判成单张牌阵
            chosen_spread = (_spread_choice_from_reply(message)
                             if waiting_spread and not _extra_requested(message)
                             else None)
            if chosen_spread:
                _awaiting_spread.pop(sid, None)
                message = chosen_spread + "抽牌"  # 让后续流程按点名牌阵处理
                asks_draw = True
            if pending and asks_draw:
                # 上一轮出的牌还没解读，但来访者又要抽牌：作废旧牌，按新请求抽。
                _pending_draws.pop(sid, None)
                pending = None
                pending_result = None
            # 抽牌是纯本地动作：选阵 + 从 78 张牌客观随机抽 + 拼牌面，
            # 全部由 tools.draw_cards 完成，不经过 LLM，因此抽牌/选阵都不需要 API key。
            # 只有解读轮才需要大模型。
            local_draw = None
            pick_data = None
            spread_list_reply = None
            spread_choices = None
            # 来访者的界面默认自己点牌：点名牌阵后先进选牌舞台，
            # 由 /api/pick 把他亲手挑出的牌铺进牌位；不带 pick 的调用走真随机一键抽。
            want_pick = bool(body.get("pick"))
            if two_phase and preset_reply is None:
                # 明确点名牌阵 -> 抽牌；只说「抽牌」-> 先列牌阵让他点按钮。
                if asks_draw and _named_spread(message):
                    picked_spread = _pick_spread(message)
                    if want_pick:
                        pick_data = _pick_payload(picked_spread)
                    else:
                        # 缺省（非手选）路径一律走内核熵真随机，不产生可复现的数字。
                        local_draw = tools.draw_cards_random(spread=picked_spread)
                elif asks_draw:
                    spread_list_reply = _spread_choice_reply()
                    spread_choices = _spread_choices()
                    _awaiting_spread[sid] = {"at": time.time()}

            # ---- 补牌：来访者主动要求时，在上一副牌上补一张 ----
            # 补牌是显式路径：模型自己不能补，只有这条分支会往牌面里加牌，
            # 且必须留下理由，避免「随手加一张」变成绕过牌阵的借口。
            # 牌源有两种：① 已解读过的从 _last_spreads 取（pending 已清空）；
            # ② 🎲 抽完还没提问的仍在 _pending_draws（pending_result 非空）——
            # 两种都要能补，否则「抽完立刻补一张」会失效（M1）。
            if _extra_requested(message):
                base = pending_result
                if base is None:
                    last = _last_spreads.get(sid)
                    base = last.get("result") if last else None
                if base is not None:
                    extra = tools.extra_card(base, _extra_reason(message),
                                           lang=_lang(cfg))
                    if extra.get("ok"):
                        card = extra["card"]
                        base.setdefault("extras", []).append(card)
                        pending_result = base
                        _last_spreads[sid] = {"result": base, "at": time.time()}
                        if sid in _pending_draws:
                            _pending_draws[sid]["result"] = base
                        if demo_mode.should_persist():
                            _record_extra(sid, base, card)

            # retrieve relevant knowledge for this turn（按界面语言取对应语料，缺失回退中文）
            context, used = knowledge.retrieve(
                message, include_occult=cfg.get("occult_enabled", False), lang=_lang(cfg))
            system = load_persona(cfg) + now_context(cfg)
            # 语气系统：Olivia 的"声音"——真实女性塔罗师的措辞 + 自然 NVC。
            # 放在人格之后、其余上下文之前，确保它稳定地盖住表达方式。
            if cfg.get("tone_enabled", True):
                tone = load_tone(cfg)
                if tone:
                    system += "\n\n---\n" + tone
            # 预言模式（仅供娱乐）：手动开启时才追加覆盖层，安全边界不放开
            if cfg.get("prophecy_enabled", False):
                prophecy = load_prophecy(cfg)
                if prophecy:
                    system += "\n\n---\n" + prophecy
            # 神秘学模式：用户显式开启后才加载语境库与覆盖层
            if cfg.get("occult_enabled", False):
                occult = load_occult(cfg)
                if occult:
                    system += "\n\n---\n" + occult
            if context:
                system += (
                    "\n\n---\n以下是与本次对话相关的专业资料，回答专业判断时以这些资料为准，"
                    "不要臆测；塔罗只用于打开话题与照见感受，风险评估/诊断/干预选择绝不从牌里来。\n\n"
                    + context
                )
            # inject private long-term memory (if enabled)
            if cfg.get("memory_enabled", True):
                try:
                    mem_ctx = memory.context(message)
                    if mem_ctx:
                        system += "\n\n---\n" + mem_ctx
                except Exception:
                    pass
            # inject user-goal domain (goals + next steps) as memory context.
            # 只作背景，不替他决定、不擅自把建议当已确认、不推进状态。
            if cfg.get("memory_enabled", True):
                try:
                    goals_ctx = goals.summary_for_prompt()
                    if goals_ctx:
                        system += "\n\n---\n" + goals_ctx
                except Exception:
                    pass
            # inject KB notes relevant to this turn
            try:
                notes_ctx, _nids = plugin_kb.search_notes(message, top_k=2)
                if notes_ctx:
                    system += "\n\n---\n以下是用户此前归档的笔记，相关时可自然引用：\n\n" + notes_ctx
            except Exception:
                pass
            if vision_ctx:
                system += "\n\n---\n" + vision_ctx
            use_tools = cfg.get("tools_enabled", True)
            read_only = pending_result is not None and not asks_draw
            if read_only:
                # 解读轮：把已抽出的牌面和来访者的问题作为硬约束注入。
                # 牌面不可变：本轮只放开只读工具，draw_cards 与记忆写入都不交给模型。
                system += "\n\n---\n" + _pending_context(pending_result, message)
            elif two_phase:
                # 抽牌轮：牌由系统在本地抽好并直接展示，完全不经过模型；
                # 系统在本轮根本不会调用 LLM，这段说明只用于其它非抽牌消息。
                system += ("\n\n---\n【两阶段抽牌流程】抽牌由系统在本地完成，"
                           "牌面会自动展示，你不需要也不应该调用 draw_cards 工具。"
                           "牌出好后只需温和地问一句来访者想问的问题，例如："
                           "「好的，牌已经抽出来了——你有什么问题吗？告诉我你想问什么，"
                           "我就照着这副牌为你解读。」本轮不要解读任何一张牌；"
                           "等下一轮他给出具体问题后，才只针对这副已抽出的牌解读。")
            if use_tools:
                system += "\n\n---\n" + (
                    tools.TOOL_GUIDE_READ if read_only else tools.TOOL_GUIDE)
            # 两阶段流程下，解读轮的历史里若含上一轮的抽牌说明，不影响解牌；
            # 关键约束已在 system 里显式给出。
            # 上下文裁剪：按消息条数和字符数双重上限，从最旧的开始丢，
            # 避免长会话把窗口撑爆或把预算烧在重复历史上。
            try:
                max_msgs = max(2, int(cfg.get("max_history_messages") or 20))
            except (TypeError, ValueError):
                max_msgs = 20
            try:
                max_chars = max(2000, int(cfg.get("max_history_chars") or 24000))
            except (TypeError, ValueError):
                max_chars = 24000
            kept = []
            used_chars = len(system)
            for h in reversed(history[-max_msgs:]):
                if not isinstance(h, dict):
                    continue
                text = str(h.get("content", ""))
                if used_chars + len(text) > max_chars:
                    break
                role = h.get("role", "user")
                # m11: only real conversation roles are allowed in; a client
                # must not be able to inject a system message via history.
                if role not in ("user", "assistant"):
                    role = "user"
                kept.append({"role": role, "content": text})
                used_chars += len(text)
            kept.reverse()
            msgs = [{"role": "system", "content": system}] + kept
            msgs.append({"role": "user", "content": message})

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")  # P1：SSE 无 Content-Length，显式关连接
            self.close_connection = True
            self.end_headers()
            try:
                def emit(obj):
                    self.wfile.write(
                        ("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))
                    self.wfile.flush()

                emit({"meta": used})
                if _budget:
                    emit({"budget": {"limit": _budget, "used": _used_today,
                                     "exceeded": _budget_hit}})
                full = []
                usage_totals = {"in": 0, "out": 0, "total": 0}
                # M2: keep the structured draw_cards result for this turn, so
                # draw history records exactly the cards that were drawn.
                turn_draw = None
                reading_round = False   # 解读轮（牌已抽出、本轮给出问题）完成后排队入档
                if local_draw is not None:
                    # ---- 抽牌轮：纯本地完成，不调用大模型、不需要 API key ----
                    emit({"tool": tools.summary("draw_cards", local_draw)})
                    # 先把「默念问题」的引导语交给前端打字机式呈现，
                    # 稍作停顿后再翻牌，最后由前端打出 ASK 提问。
                    emit({"meditate": MEDITATE_TEXT})
                    emit({"cards": _cards_payload(local_draw)})
                    full.append(MEDITATE_TEXT)
                    full.append(ASK_AFTER_DRAW)
                    emit({"token": ASK_AFTER_DRAW})
                    _pending_draws[sid] = {"result": local_draw, "at": time.time()}
                    turn_draw = local_draw
                elif pick_data is not None:
                    # ---- 选牌轮：牌阵已定，交给来访者从牌堆里亲手挑 ----
                    # 先默念，再摆出扇形牌堆；挑完由 /api/pick 落牌，回到解读轮。
                    full.append(MEDITATE_TEXT)
                    emit({"meditate": MEDITATE_TEXT})
                    emit({"pick": pick_data})
                elif preset_reply is not None:
                    full.append(preset_reply)
                    emit({"token": preset_reply})
                elif spread_list_reply is not None:
                    # ---- 选阵轮：纯本地列出牌阵按钮，不调用大模型 ----
                    full.append(spread_list_reply)
                    emit({"token": spread_list_reply})
                    emit({"spread_choices": spread_choices})
                elif pending_result is not None and not asks_draw:
                    # ---- 解读轮：牌面已经抽出，直接推给前端渲染 ----
                    emit({"cards": _cards_payload(pending_result)})
                    # 用工具摘要的同一格式标出这是已抽出的牌，便于用户对照。
                    emit({"tool": tools.summary("draw_cards", pending_result)})
                    _pending_draws.pop(sid, None)
                    # 记住这副牌：解读完之后若来访者还想补一张，从这里取回原牌面
                    _last_spreads[sid] = {"result": pending_result, "at": time.time()}
                    # 牌在抽牌轮已经记入记忆，这里不再重复入库。
                    turn_draw = None
                    reading_round = True
                    if _offline:
                        # 离线降级：不假装模型解读，只按传统牌意 + 牌位
                        # 客观整理这副已抽出的牌，让「看牌 → 读牌」链走完。
                        emit({"offline": True})
                        for piece in offline.chunks(offline.compose(pending_result, message, lang=_lang(cfg))):
                            full.append(piece)
                            emit({"token": piece})
                    elif not use_tools:
                        for ev in _stream_with_shrink(msgs, cfg, tools=None):
                            if ev["type"] == "token":
                                full.append(ev["text"])
                                emit({"token": ev["text"]})
                            elif ev["type"] == "done":
                                _add_usage(usage_totals, ev.get("usage"))
                    else:
                        # 只读工具循环：模型可补查牌义/资料，但改不了牌面，也写不了记忆。
                        # 最多 3 轮，避免把一次解读拖成工具马拉松。
                        # 文本边到边推给前端，保留解读的打字机手感。
                        READ_ROUNDS = 3
                        round_calls = []
                        for _round in range(READ_ROUNDS):
                            round_calls = []
                            round_text = []
                            for ev in _stream_with_shrink(
                                    msgs, cfg, tools=tools.READ_TOOLS):
                                if ev["type"] == "token":
                                    round_text.append(ev["text"])
                                    full.append(ev["text"])
                                    emit({"token": ev["text"]})
                                elif ev["type"] == "tool_calls":
                                    round_calls = ev["calls"]
                                elif ev["type"] == "done":
                                    _add_usage(usage_totals, ev.get("usage"))
                            if not round_calls:
                                break
                            tc_payload = []
                            result_msgs = []
                            for c in round_calls:
                                name = c.get("name", "")
                                if name in tools.READ_TOOL_NAMES:
                                    try:
                                        args = json.loads(c["arguments"]) if c.get("arguments") else {}
                                    except Exception:
                                        args = {}
                                    result = tools.execute(name, args, lang=_lang(cfg))
                                    emit({"tool": tools.summary(name, result)})
                                else:
                                    # 防御：白名单之外的工具一律不执行。
                                    result = {"ok": False, "error": "本轮不可用：%s" % name}
                                    emit({"tool": "已拒绝：%s 不在本轮只读白名单" % name})
                                tc_payload.append({
                                    "id": c.get("id", ""),
                                    "type": "function",
                                    "function": {
                                        "name": name,
                                        "arguments": c.get("arguments") or "{}",
                                    },
                                })
                                result_msgs.append(_tool_msg(
                                    c, result, _tool_result_cap(cfg)))
                            msgs.append({
                                "role": "assistant",
                                "content": "".join(round_text),
                                "tool_calls": tc_payload,
                            })
                            msgs.extend(result_msgs)
                        if round_calls:
                            # 轮数用尽：再给模型一次纯文本收尾，避免空回复。
                            for ev in _stream_with_shrink(msgs, cfg, tools=None):
                                if ev["type"] == "token":
                                    full.append(ev["text"])
                                    emit({"token": ev["text"]})
                                elif ev["type"] == "done":
                                    _add_usage(usage_totals, ev.get("usage"))
                elif _offline:
                    # ---- 离线无牌对话：不调模型，给不越界的引导 ----
                    emit({"offline": True})
                    for piece in offline.chunks(offline.compose_chat(
                            message, image_note=ocr_text,
                            prophecy=cfg.get("prophecy_enabled", False),
                            occult=cfg.get("occult_enabled", False))):
                        full.append(piece)
                        emit({"token": piece})
                else:
                    # ---- agentic loop: model <-> tools until no tool call ----
                    MAX_ROUNDS = 6
                    _exhausted = True
                    for _round in range(MAX_ROUNDS):
                        _exhausted = False
                        round_calls = []
                        final_content = ""
                        round_tokens = []
                        for ev in _stream_with_shrink(
                                msgs, cfg, tools=tools.TOOLS if use_tools else None):
                            if ev["type"] == "token":
                                # 抽牌轮先缓冲模型文本；若真的抽了牌，只输出牌面与固定提问，
                                # 丢掉任何模型自作主张的解读或开场白。
                                # 非抽牌轮（无工具调用）会在下面统一刷出。
                                round_tokens.append(ev["text"])
                            elif ev["type"] == "tool_calls":
                                round_calls = ev["calls"]
                            elif ev["type"] == "done":
                                final_content = ev.get("content", "")
                                _add_usage(usage_totals, ev.get("usage"))
                        if not round_calls:
                            for t in round_tokens:
                                full.append(t)
                                emit({"token": t})
                            break

                        # Build the assistant tool-call message + tool results
                        # in the exact shape the OpenAI protocol expects.
                        tc_payload = []
                        result_msgs = []
                        stop_after_round = False
                        for c in round_calls:
                            name = c.get("name", "")
                            try:
                                args = json.loads(c["arguments"]) if c.get("arguments") else {}
                            except Exception:
                                args = {}
                            result = tools.execute(name, args, lang=_lang(cfg))
                            emit({"tool": tools.summary(name, result)})
                            if name == "draw_cards" and result.get("ok"):
                                turn_draw = result
                                # 引导语 → 停顿 → 翻牌 → 提问，交给前端做打字机动画。
                                emit({"meditate": MEDITATE_TEXT})
                                full.append(MEDITATE_TEXT)
                                # 把牌面单独推给前端，用于渲染牌图和牌位列表
                                emit({"cards": _cards_payload(result)})
                                if two_phase:
                                    # 抽牌轮：只输出牌面与固定提问，本轮任何模型自作主张的
                                    # 解读/开场白都丢弃；下一轮给出问题后再解读同一副牌。
                                    _pending_draws[sid] = {"result": result, "at": time.time()}
                                    full.append(ASK_AFTER_DRAW)
                                    emit({"token": ASK_AFTER_DRAW})
                                    stop_after_round = True
                                    break
                            tc_payload.append({
                                "id": c.get("id", ""),
                                "type": "function",
                                "function": {
                                    "name": name,
                                    "arguments": json.dumps(args, ensure_ascii=False),
                                },
                            })
                            result_msgs.append(_tool_msg(
                                c, result, _tool_result_cap(cfg)))
                        if stop_after_round:
                            # 两阶段抽牌：本轮到此为止，不再让模型继续解读。
                            break
                        msgs.append({
                            "role": "assistant",
                            "content": final_content or "",
                            "tool_calls": tc_payload,
                        })
                        msgs.extend(result_msgs)
                    # ---- end agentic loop ----
                    if _exhausted and round_calls:
                        # 轮数用尽且末轮仍有工具调用：补一次纯文本收尾，避免空回复
                        #（与解读轮 READ_ROUNDS 分支同口径；两阶段抽牌轮不受影响）。
                        for t in round_tokens:
                            full.append(t)
                            emit({"token": t})
                        for ev in _stream_with_shrink(msgs, cfg, tools=None):
                            if ev["type"] == "token":
                                full.append(ev["text"])
                                emit({"token": ev["text"]})
                            elif ev["type"] == "done":
                                _add_usage(usage_totals, ev.get("usage"))
                if usage_totals["total"]:
                    emit({"usage": usage_totals})
                    if demo_mode.should_persist():
                        try:
                            memory.add_usage(usage_totals["in"], usage_totals["out"])
                        except Exception:
                            pass
                # 解读轮收尾：把这一副牌排进档案队列，等来访者亲口说情绪词再落 JSON。
                # 只在真正完成了解读（full 里有模型/离线正文）且不是抽牌/提问轮时排队；
                # 情绪未得到答复前不写档案，Olivia 也不代选。
                if (reading_round and pending_result is not None and full
                        and preset_reply is None and demo_mode.should_persist()):
                    try:
                        _pending_archive[sid] = {
                            "question": str(message or "").strip(),
                            "spread": pending_result.get("spread", ""),
                            "points": "".join(full)[:4000],
                            "cards": [c.get("name", "") for c in pending_result.get("cards", [])],
                            "at": time.time(),
                        }
                        emit({"emotion_ask": True})
                    except Exception:
                        pass
                emit({"done": True})
                # persist this turn (rule-based extraction, ~0 ms) after stream
                if (cfg.get("memory_enabled", True) and full and preset_reply is None
                        and demo_mode.should_persist()):
                    try:
                        memory.remember(message, "".join(full), draw=turn_draw)
                    except Exception:
                        pass
            except Exception as e:
                # 模型连接失败（有 key 但网络/认证/超时出错）：不把人丢进死胡同。
                # 有牌就用离线整理接住这副牌；没牌也给一条可离线抽牌的引导。
                # 不外泄异常里的 URL / key 细节。
                print("[chat] model call failed, fell back to offline: %s" % e)

                def _emit_err(obj):
                    self.wfile.write(
                        ("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))
                    self.wfile.flush()

                _fallback_draw = locals().get("turn_draw") or pending_result
                if _fallback_draw:
                    _emit_err({"offline": True, "fallback": "模型连接失败，已改为离线整理"})
                    for piece in offline.chunks(offline.compose(_fallback_draw, message, lang=_lang(cfg))):
                        _emit_err({"token": piece})
                else:
                    _emit_err({"offline": True, "fallback": "模型连接失败"})
                    for piece in offline.chunks(offline.compose_chat(
                            message, image_note=ocr_text,
                            prophecy=cfg.get("prophecy_enabled", False),
                            occult=cfg.get("occult_enabled", False))):
                        _emit_err({"token": piece})
                _emit_err({"done": True})
        elif p == "/api/memory":
            op = body.get("op", "")
            try:
                if op == "pin":
                    ok = memory.pin_fact(int(body.get("id", 0)), True)
                elif op == "unpin":
                    ok = memory.pin_fact(int(body.get("id", 0)), False)
                elif op == "delete_fact":
                    ok = memory.delete_fact(int(body.get("id", 0)))
                elif op == "delete_draw":
                    ok = memory.delete_draw(int(body.get("id", 0)))
                elif op == "profile_set":
                    ok = memory.set_profile(str(body.get("key", "")), str(body.get("value", "")))
                elif op == "profile_delete":
                    ok = memory.delete_profile(str(body.get("key", "")))
                elif op == "add_fact":
                    # 走 memory.add_fact：它自带危机闸门（危机文本拒绝入库）、
                    # _norm 归一与 upsert，不能在这里直连 sqlite 旁路闸门。
                    ok = memory.add_fact(
                        str(body.get("kind", "fact")),
                        str(body.get("text", "")).strip())
                elif op == "forget":
                    ok = memory.forget(str(body.get("text", ""))) > 0
                elif op == "forget_recent":
                    ok = memory.forget_recent(int(body.get("n", 3))) > 0
                elif op == "clear":
                    ok = memory.clear()
                elif op == "toggle":
                    cfg = load_config()
                    cfg["memory_enabled"] = bool(body.get("enabled", True))
                    save_config(cfg)
                    ok = True
                else:
                    self._send_json({"ok": False, "error": "unknown op"}, 400)
                    return
                self._send_json({
                    "ok": ok,
                    "profile": memory.list_profile(),
                    "facts": memory.list_facts(),
                    "draws": memory.list_draws(),
                    "stats": memory.stats(),
                    "enabled": load_config().get("memory_enabled", True),
                })
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 500)

        elif p == "/api/schedule":
            op = body.get("op", "")
            try:
                if op == "settings":
                    ok = scheduler.set_settings(body.get("values", {}))
                elif op == "add_task":
                    scheduler.add_task(body.get("task", {}))
                    ok = True
                elif op == "update_task":
                    ok = scheduler.update_task(int(body.get("id", 0)), body.get("task", {}))
                elif op == "delete_task":
                    ok = scheduler.delete_task(int(body.get("id", 0)))
                elif op == "mark_read":
                    ok = scheduler.mark_read(
                        body.get("id"), all_read=bool(body.get("all", False)))
                elif op == "delete_message":
                    ok = scheduler.delete_message(int(body.get("id", 0)))
                elif op == "add_event":
                    ok = scheduler.add_event(
                        str(body.get("kind", "manual")), str(body.get("payload", "")))
                elif op == "add_watcher":
                    watchers.add_watcher(body.get("watcher", {}))
                    ok = True
                elif op == "update_watcher":
                    ok = watchers.update_watcher(int(body.get("id", 0)), body.get("watcher", {}))
                elif op == "delete_watcher":
                    ok = watchers.delete_watcher(int(body.get("id", 0)))
                elif op == "clear_watcher_events":
                    ok = watchers.clear_events()
                elif op == "run_now":
                    fired = scheduler.run_due_tasks(load_config)
                    fired = fired + scheduler.run_watcher_checks(force=True)
                    self._send_json({
                        "ok": True, "fired": fired,
                        "status": scheduler.status(),
                        "tasks": scheduler.list_tasks(),
                        "outbox": scheduler.list_outbox(),
                        "watchers": watchers.list_watchers(),
                        "watcher_events": watchers.list_events(limit=50),
                        "goals": goals.list_goals(),
                        "goal_stats": goals.stats(),
                    })
                    return
                else:
                    self._send_json({"ok": False, "error": "unknown op"}, 400)
                    return
                self._send_json({
                    "ok": ok,
                    "status": scheduler.status(),
                    "tasks": scheduler.list_tasks(),
                    "outbox": scheduler.list_outbox(),
                    "watchers": watchers.list_watchers(),
                    "watcher_events": watchers.list_events(limit=50),
                    "goals": goals.list_goals(),
                    "goal_stats": goals.stats(),
                })
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 500)

        elif p == "/api/goals":
            op = body.get("op", "")
            try:
                if op == "add":
                    gid = goals.add_goal(
                        body.get("title", ""), body.get("note", ""),
                        body.get("status", "active"), body.get("next_step", ""),
                        body.get("next_source", "user"))
                    ok = bool(gid)
                elif op == "update":
                    ok = goals.update_goal(int(body.get("id", 0)), body.get("data", {}))
                elif op == "delete":
                    ok = goals.delete_goal(int(body.get("id", 0)))
                elif op == "set_next":
                    ok = goals.set_next_step(int(body.get("id", 0)),
                                             body.get("text", ""), body.get("source", "user"))
                elif op == "confirm_step":
                    ok = goals.confirm_step(int(body.get("id", 0)))
                elif op == "link":
                    ok = goals.link(int(body.get("id", 0)),
                                    body.get("kind", "task"), int(body.get("ref_id", 0)))
                elif op == "unlink":
                    ok = goals.unlink(int(body.get("id", 0)),
                                      body.get("kind", "task"), int(body.get("ref_id", 0)))
                else:
                    self._send_json({"ok": False, "error": "unknown op"}, 400)
                    return
                self._send_json({
                    "ok": ok, "goals": goals.list_goals(), "stats": goals.stats()})
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 500)

        elif p == "/api/archive":
            op = body.get("op", "")
            sid = str(body.get("session_id") or "default")
            try:
                if op == "add":
                    rid = archive.append(
                        body.get("user", ""), body.get("question", ""),
                        body.get("spread", ""), body.get("points", ""),
                        body.get("emotion_tags") or [], body.get("cards") or [],
                        body.get("extra"))
                    _pending_archive.pop(sid, None)
                    ok = bool(rid)
                elif op == "answer_emotion":
                    # 来访者答完「现在的心情」：从排队的解读里落一条档案。
                    # 只记用户亲口说的词——前端点选的 chip 或用户自己打的字；
                    # 若只给自由文本，则只挑出文中确实出现的已知情绪词，不推断。
                    pend = _pending_archive.get(sid)
                    if not pend or time.time() - pend.get("at", 0) > _EMOTION_TTL:
                        self._send_json({"ok": False, "error": "这次解读已过期，没有可归档的记录"}, 400)
                        return
                    _pending_archive.pop(sid, None)
                    tags = body.get("emotion_tags")
                    if not isinstance(tags, list):
                        tags = [e for e in archive.KNOWN_EMOTIONS
                                if e in str(body.get("text") or body.get("message") or "")]
                    _user = str(body.get("user") or "")
                    if not _user:
                        try:
                            # list_profile() 返回 list[dict]，不是 dict——直接 .get 会抛
                            # AttributeError 被吞掉，档案 user 永远为空。遍历取称呼。
                            _user = ""
                            for _p in (memory.list_profile() or []):
                                if isinstance(_p, dict):
                                    _name = str(_p.get("称呼") or _p.get("name") or "")
                                    if _name:
                                        _user = _name
                                        break
                        except Exception:
                            _user = ""
                    rid = archive.append(
                        _user, pend.get("question", ""), pend.get("spread", ""),
                        pend.get("points", ""), tags, pend.get("cards") or [],
                        {"session_id": sid, "source": "chat"})
                    ok = bool(rid)
                    if ok:
                        self._send_json({"ok": True, "id": rid,
                                         "emotion_tags": tags, "user": _user})
                        return
                elif op == "clear":
                    ok = archive.clear(body.get("user") or None)
                else:
                    self._send_json({"ok": False, "error": "unknown op"}, 400)
                    return
                self._send_json({
                    "ok": ok, "records": archive.search(limit=100),
                    "stats": archive.stats()})
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 500)

        elif p == "/api/plugins":
            op = body.get("op", "")
            try:
                if op == "kb_add":
                    ok = plugin_kb.add_note(
                        str(body.get("title", "")), str(body.get("content", "")),
                        body.get("tags", ""), source="manual",
                        pinned=bool(body.get("pinned", False))) is not None
                elif op == "kb_update":
                    ok = plugin_kb.update_note(
                        int(body.get("id", 0)),
                        title=body.get("title"), content=body.get("content"),
                        tags=body.get("tags"), pinned=body.get("pinned"))
                elif op == "kb_delete":
                    ok = plugin_kb.delete_note(int(body.get("id", 0)))
                elif op == "kb_pin":
                    ok = plugin_kb.pin_note(int(body.get("id", 0)),
                                            bool(body.get("pinned", True)))
                elif op == "kb_archive_memory":
                    n1 = plugin_kb.archive_memory(limit=int(body.get("limit", 50)))
                    n2 = plugin_kb.archive_draws(limit=int(body.get("limit", 30)))
                    self._send_json({"ok": True, "facts": n1, "draws": n2,
                                     "stats": plugin_kb.stats()})
                    return
                elif op == "kb_clear":
                    ok = plugin_kb.clear()
                elif op == "kb_export":
                    self._send_json({"ok": True, "markdown": plugin_kb.export_markdown()})
                    return
                elif op == "vision_config":
                    vcfg = plugin_vision.get_vision_config()
                    for k in ("enabled", "base_url", "model", "describe_prompt", "detail", "timeout"):
                        if k in body:
                            vcfg[k] = body[k]
                    if body.get("api_key") and "***" not in str(body["api_key"]):
                        vcfg["api_key"] = body["api_key"]
                    all_cfg = plugin_vision.load_config()
                    all_cfg["vision"] = vcfg
                    plugin_vision.save_config(all_cfg)
                    ok = True
                elif op == "vision_test":
                    vcfg = plugin_vision.get_vision_config()
                    if body.get("api_key") and "***" not in str(body["api_key"]):
                        vcfg["api_key"] = body["api_key"]
                    desc = plugin_vision.describe_image(body.get("image", ""), vcfg)
                    self._send_json({"ok": True, "description": desc})
                    return
                else:
                    self._send_json({"ok": False, "error": "unknown op"}, 400)
                    return
                self._send_json({
                    "ok": ok,
                    "kb": {"notes": plugin_kb.list_notes(limit=200), "stats": plugin_kb.stats()},
                    "vision": {"config": plugin_vision.masked_config(),
                               "configured": plugin_vision.is_configured()},
                })
            except Exception as e:
                self._send_json({"ok": False, "error": _safe_err(e)}, 500)
        else:
            self._send_json({"error": "not found"}, 404)


def main():
    # Windows 控制台/重定向到文件时默认不是 UTF-8，启动横幅里的中文会直接抛
    # UnicodeEncodeError，导致局域网模式还没监听就退出。
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    port = int(os.environ.get("AGENT_PORT", "8765"))
    # 默认只监听本机。要让手机（安卓 App）连上，设 AGENT_HOST=0.0.0.0 显式开放到局域网。
    host = os.environ.get("AGENT_HOST", "127.0.0.1")
    AUTH_STATE["enabled"] = auth.enabled(host)
    if AUTH_STATE["enabled"]:
        AUTH_STATE["token"] = auth.load_or_create(BASE_DIR)
    srv = ThreadingHTTPServer((host, port), Handler)
    scheme = "http"
    # 局域网 HTTPS（可选）：AGENT_TLS=1 时自签一张证书裹住 HTTP 服务。
    # 自签只能加密传输、不等于身份验证，浏览器会提示不受信任，需手动放行。
    if os.environ.get("AGENT_TLS", "").strip().lower() in ("1", "true", "yes", "on"):
        try:
            data_dir = os.path.join(BASE_DIR, "data")
            cert, key = tls_server.ensure_cert(data_dir, host=host)
            tls_server.wrap_httpd(srv, cert, key)
            scheme = "https"
            print("局域网 HTTPS 已开启，自签证书：%s" % cert)
        except Exception as e:
            print("[tls] 无法开启 HTTPS，退回 HTTP：%s" % e)
    if demo_mode.enabled():
        print(demo_mode.startup_notice())
    else:
        scheduler.start(load_config)
    # PID 文件：供安装包的 uninstall 精确停止本服务（不误杀其它 python server.py）
    # 演示模式不落任何 PID 文件，避免写盘。
    pid_path = None
    if demo_mode.should_persist():
        pid_path = os.path.join(BASE_DIR, "olivia.pid")
        try:
            with open(pid_path, "w", encoding="utf-8") as f:
                f.write(str(os.getpid()))
        except Exception:
            pid_path = None
    shown = "127.0.0.1" if host in ("", "0.0.0.0") else host
    print("Olivia agent v%s running at %s://%s:%d" % (VERSION, scheme, shown, port))
    if host == "0.0.0.0" and AUTH_STATE["enabled"]:
        code = auth.pretty(AUTH_STATE["token"])
        print("已对局域网开放：手机访问 %s://<本机IP>:%d" % (scheme, port))
        print("配对码：%s（只需在手机/浏览器里输入一次）" % code)
        print("也可直接打开 %s://<本机IP>:%d/?token=%s"
              % (scheme, port, AUTH_STATE["token"]))
    elif host == "0.0.0.0":
        print("已对局域网开放：同网段的人也能打开，用完请改回默认。")
    print("Press Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if pid_path:
            try:
                os.remove(pid_path)
            except Exception:
                pass


if __name__ == "__main__":
    main()
