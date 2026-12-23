# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""
白盒自查：纯函数/模块级别，不需要起服务、不需要 API key。

覆盖：
  · safety.py  危机闸门（正例/反例/否定/梦境/优先级）
  · provider.py 协议识别 + Anthropic/Gemini 消息与工具转换
  · spreads.py  39 牌阵布局完整性（格数=牌位数、格坐标不重叠）
  · tools.py    抽牌不放回、逆位随机、牌意随牌返回
  · memory.py   危机文本不入库
  · server.py   可导入、配置白名单含 protocol、安全闸门源码位置
  · auth.py     loopback 判定、配对码生成/复用/校验、失败限流
  · secret_store.py API Key 加密落盘与解密
  · db.py       schema 版本迁移幂等
  · backup.py   导出结构、拒收非法文件、合并导入计数
  · mcp_server.py JSON-RPC 握手、工具调用、错误码、stdio 循环、写入 opt-in 白名单
   · goals.py    目标—状态—下一步 CRUD、建议来源、确认边界、任务/关注关联
   · archive.py  占卜档案追加/按用户主题检索/危机内容拒收

运行： python tests/test_whitebox.py
"""

import io
import os
import sys
import json
import random
import shutil
import subprocess
import tempfile
import importlib

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT = os.path.join(os.path.dirname(HERE), "agent")
sys.path.insert(0, AGENT)

# Windows 控制台默认不是 UTF-8，中文用例名会直接抛 UnicodeEncodeError。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ok   %s" % name)
    else:
        FAIL += 1
        print("  FAIL %s  %s" % (name, detail))


def section(title):
    print("\n== %s ==" % title)


# ---------------------------------------------------------------- safety
section("safety.py 危机闸门")
safety = importlib.import_module("safety")
CRISIS_CASES = [
    ("我不想活了，帮我抽牌", "self"),
    ("帮我抽三张，我想死", "self"),
    ("我被他打了", "threat"),
    ("我男朋友打我了", "threat"),
    ("他打我了", "threat"),
    ("我老公昨晚打了我一巴掌", "threat"),
    ("我室友偷我东西还威胁我", "threat"),
    ("我撑不下去了", "self"),
    ("我不会自杀的", None),
    ("我没有想死", None),
    ("我想死你了", None),
    ("奶奶上个月走了", None),
    ("我很想打球", None),
    ("我被家暴了", "threat"),
    ("他扬言要杀了我", "threat"),
    ("我梦到有人追杀我", None),
    ("我想杀了那个伤害我的人", "harm-others"),
    ("我被人强奸了", "sexual-assault"),
]
for text, want in CRISIS_CASES:
    check("detect(%r) == %r" % (text, want), safety.detect(text) == want,
          "got %r" % safety.detect(text))
for kind in ("self", "threat", "sexual-assault", "harm-others",
             "sexual-harm", "unknown"):
    resp = safety.response_for(kind)
    check("response_for(%s) 含求助资源" % kind,
          ("110" in resp or "120" in resp or "热线" in resp) and "占卜" in resp)


# --------------------------------------------------------------- provider
section("provider.py 多协议适配")
provider = importlib.import_module("provider")
check("auto 识别 anthropic",
      provider.detect_protocol({"base_url": "https://api.anthropic.com/v1"}) == "anthropic")
check("auto 识别 gemini",
      provider.detect_protocol({"base_url": "https://generativelanguage.googleapis.com/v1beta"}) == "gemini")
check("auto 识别 openai",
      provider.detect_protocol({"base_url": "https://api.deepseek.com/v1"}) == "openai")
check("显式 protocol 优先",
      provider.detect_protocol({"protocol": "anthropic", "base_url": "https://api.deepseek.com/v1"}) == "anthropic")

msgs = [
    {"role": "system", "content": "你是 Olivia"},
    {"role": "user", "content": "帮我抽牌"},
    {"role": "assistant", "content": "", "tool_calls": [
        {"id": "tc1", "type": "function",
         "function": {"name": "draw_cards", "arguments": '{"spread":"三张"}'}}]},
    {"role": "tool", "tool_call_id": "tc1", "content": '{"ok":true,"cards":[]}'},
]
sys_a, msgs_a = provider._anthropic_messages(msgs)
check("Anthropic system 独立", sys_a == "你是 Olivia", repr(sys_a))
check("Anthropic tool_use 块存在",
      any(b.get("type") == "tool_use" for m in msgs_a if m["role"] == "assistant"
          for b in m["content"]))
check("Anthropic tool_result 嵌 user",
      any(b.get("type") == "tool_result" for m in msgs_a if m["role"] == "user"
          for b in m["content"]))
sys_g, contents_g = provider._gemini_contents(msgs)
check("Gemini systemInstruction 独立", sys_g == "你是 Olivia", repr(sys_g))
check("Gemini functionCall 存在",
      any("functionCall" in p for m in contents_g if m["role"] == "model"
          for p in m["parts"]))
check("Gemini functionResponse 存在",
      any("functionResponse" in p for m in contents_g if m["role"] == "user"
          for p in m["parts"]))

TOOLS = [{"type": "function", "function": {
    "name": "draw_cards", "description": "抽牌",
    "parameters": {"type": "object", "properties": {"spread": {"type": "string"}}}}}]
check("Anthropic tools 转换",
      provider._anthropic_tools(TOOLS)[0]["input_schema"]["type"] == "object")
check("Gemini tools 转换",
      provider._gemini_tools(TOOLS)[0]["functionDeclarations"][0]["name"] == "draw_cards")


# --------------------------------------------------------------- spreads
section("spreads.py 牌阵布局")
spreads = importlib.import_module("spreads")
spread_list = spreads.list_spreads()
check("牌阵数量 >= 39", len(spread_list) >= 39, "got %d" % len(spread_list))
bad_cells = []
for s in spread_list:
    name = s["name"]
    lay = spreads.layout(name)
    n = len(s["positions"])
    cells = lay["cells"]
    if len(cells) != n:
        bad_cells.append("%s: cells %d != positions %d" % (name, len(cells), n))
        continue
    # 第三项 90 = 横放的「交叉牌」，传统上压在中心牌上（凯尔特十字/命运模式），
    # 属于刻意设计；只有完全相同的 (col,row,rot) 才算真重叠。
    coords = [tuple(c) for c in cells]
    if len(set(coords)) != len(coords):
        bad_cells.append("%s: 重叠格 %r" % (name, coords))
check("全部牌阵格数=牌位数且无意外重叠", not bad_cells, "; ".join(bad_cells[:5]))
check("指引之星七格不重叠",
      len(set(tuple(c[:2]) for c in spreads.layout("指引之星")["cells"])) == 7)

# 直接查原始 LAYOUTS 数据（绕开 layout() 的兜底）：坐标数与牌位数不符时，
# layout() 会静默退化成单行，UI 上看不出错——数据层必须自己守住。
_data_bad = []
for s in spread_list:
    lay = spreads.LAYOUTS.get(s["name"])
    if lay is None:
        _data_bad.append("%s: LAYOUTS 缺条目" % s["name"])
    elif len(lay["cells"]) != len(s["positions"]):
        _data_bad.append("%s: LAYOUTS cells %d != positions %d"
                         % (s["name"], len(lay["cells"]), len(s["positions"])))
check("LAYOUTS 原始数据与牌位数一致（防静默退化）", not _data_bad,
      "; ".join(_data_bad[:5]))

# 中英牌名映射：英文知识库按英文牌名建键，抽牌链传来的是中文牌名；
# 映射缺失或漏项时 lang="en" 会静默回退到中文牌义（英文包不可达）。
import importlib as _il2
import re as _re
_know = _il2.import_module("knowledge")
_tools = _il2.import_module("tools")
_map = _know._ZH_EN_NAMES
check("中英牌名映射 78 项双射",
      len(_map) == 78 and set(_map) == set(_tools.DECK)
      and len(set(_map.values())) == 78, "got %d" % len(_map))
_en_fallback = []
for _name in _tools.DECK:
    _en = _know.get_card_meaning(_name, "正位", lang="en") or ""
    if _en and _re.search(r"[\u4e00-\u9fff]", _en):
        _en_fallback.append(_name)
check("英文界面下 78 张牌牌义全部走英文库", not _en_fallback,
      "回退中文: %r" % _en_fallback[:5])


# ----------------------------------------------------------------- tools
section("tools.py 抽牌")
tools = importlib.import_module("tools")

# 一键真随机：OS 内核熵，每次不同、不可复现、无种子字段
result = tools.draw_cards_random("凯尔特十字", "测试")
check("真随机抽牌成功", result.get("ok"), str(result)[:200])
names = [c["name"] for c in result["cards"]]
check("不放回（无重复牌）", len(names) == len(set(names)), str(names))
check("牌位数=10（凯尔特十字）", len(result["cards"]) == 10)
check("每张牌带牌意", all(c.get("meaning") for c in result["cards"]))
check("带几何布局", bool(result.get("layout", {}).get("cells")))
check("真随机不携带任何 seed 字段", "seed" not in result)
check("真随机标记随机源", bool(result.get("random_source")))

# 手动选牌：来访者挑的牌按顺序落位，正逆位由内核熵即时产生、不可复现
_picked = tools.draw_cards("三张", "手选", picks=[0, 4, 21])
check("手选直接采用挑出的牌",
      [c["name"] for c in _picked["cards"]] == ["愚者", "皇帝", "世界"],
      str([c["name"] for c in _picked["cards"]]))
check("手选结果标记 manual", _picked.get("manual") is True)
check("手选仍给正逆位", all(c.get("orientation") in ("正位", "逆位")
                        for c in _picked["cards"]))
check("手选忽略重复与越界下标",
      [c["name"] for c in tools.draw_cards("单张", picks=[3, 3, 99, -1])["cards"]] == ["皇后"])
check("手选不携带任何 seed 字段", "seed" not in _picked)
check("两条路径都没有 _SeedStream / seed 机制",
      not hasattr(tools, "_SeedStream") and not hasattr(tools, "_new_seed"))
_short = tools.draw_cards("三张", picks=[0])
check("手选张数不足时报错、绝不退回随机", _short.get("ok") is False and "reason" in _short)
check("不传 picks 时手选接口报错", tools.draw_cards("三张").get("ok") is False)
try:
    tools.draw_cards("三张", picks=[0, 1, 2], seed=7)
    _seed_rejected = False
except TypeError:
    _seed_rejected = True
check("旧 seed 参数已彻底删除（再传会 TypeError）", _seed_rejected)


# --------------------------------------------------------------- memory
section("memory.py 危机不入库")
memory = importlib.import_module("memory")
# 测试隔离：memory 写盘必须走临时库——此前直接写真实 memory.db，
# 任何非危机 add_fact 用例都会污染开发者数据（现在靠危机文本被拒侥幸安全）。
_mem_tmp = tempfile.mkdtemp(prefix="olivia-memory-wb-")
_orig_mem_db = memory.DB_PATH
memory.DB_PATH = os.path.join(_mem_tmp, "memory.db")
check("memory 走统一闸门 self", memory.is_crisis_text("我不想活了"))
check("memory 走统一闸门 threat", memory.is_crisis_text("他打我了"))
check("memory 否定放行", not memory.is_crisis_text("我不会自杀的"))
check("add_fact 拒危机文本", memory.add_fact("fact", "我想自杀") is False)
memory.DB_PATH = _orig_mem_db
shutil.rmtree(_mem_tmp, ignore_errors=True)


# --------------------------------------------------------------- offline
section("offline.py 离线整理降级")
offline = importlib.import_module("offline")
check("空 key 判离线", offline.is_offline({"api_key": ""}))
check("掩码 key 判离线", offline.is_offline({"api_key": "sk-****abcd"}))
check("真实 key 不判离线", not offline.is_offline({"api_key": "sk-real12345"}))
_off_draw = tools.draw_cards_random("三张", "我该不该换工作")
_off_text = offline.compose(_off_draw, "我该不该换工作")
check("整理含【离线整理】标识", "离线整理" in _off_text)
check("整理含牌位名（过去/现在/未来）",
      all(p in _off_text for p in ("过去", "现在", "未来")))
check("整理含传统牌意", "传统牌意" in _off_text)
check("整理标注真随机、无种子", "系统真随机" in _off_text and "无种子" in _off_text)
check("整理不含任何数字种子", "种子 " not in _off_text and "审计种子" not in _off_text)
check("整理不承诺预测", "不预言" in _off_text)
check("整理每张牌都列到", all(c["name"] in _off_text for c in _off_draw["cards"]))
check("chunks 切分保留全部文本",
      "".join(offline.chunks(_off_text)).replace(" ", "") == _off_text.replace(" ", ""))
check("无牌时 compose 有引导", "抽牌" in offline.compose(None))
check("无牌对话引导不越界",
      "离线整理" in offline.compose_chat("你好") and "抽牌" in offline.compose_chat("你好"))
# 英文离线整理：拆 'Core: … Upright: …' 格式，标签走英文（此前英文牌义整段
# 塞进「核心」里，英文界面下离线降级等于不可用）。
_off_en = tools.draw_cards_random("三张", "q", lang="en")
_off_en_text = offline.compose(_off_en, "q", lang="en")
check("英文整理含 Offline digest 标识", "[Offline digest]" in _off_en_text)
check("英文整理拆出 Core 与方位标签",
      "Core:" in _off_en_text
      and ("Upright:" in _off_en_text or "Reversed:" in _off_en_text)
      and "Traditional meaning" in _off_en_text)
check("英文整理方位用 Upright/Reversed",
      "Upright" in _off_en_text or "Reversed" in _off_en_text)


# --------------------------------------------------------------- server
section("server.py 集成点")
server_src = open(os.path.join(AGENT, "server.py"), encoding="utf-8").read()
check("导入 safety 闸门", "import safety as _safety" in server_src)
check("导入 provider 适配层", "import provider" in server_src)
check("闸门在视觉桥之前",
      server_src.find("安全闸门（服务端权威）") < server_src.find("vision bridge"))
check("闸门在抽牌分支之前",
      server_src.find("安全闸门（服务端权威）") < server_src.find("两阶段抽牌：选阵"))
check("已切换到 provider.stream_chat_events",
      "provider.stream_chat_events" in server_src)
check("配置白名单含 protocol", '"protocol"' in server_src)
check("导入 offline 降级模块", "import offline" in server_src)
check("解读轮接离线降级", "offline.compose(pending_result" in server_src)
check("模型失败也兜底离线", "fell back to offline" in server_src)
check("离线整理透传界面语言",
      "offline.compose(pending_result, message, lang=_lang(cfg))" in server_src
      and "offline.compose(_fallback_draw, message, lang=_lang(cfg))" in server_src)
check("保存配置走密文", 'disk["api_key_enc"] = secret_store.protect(key)' in server_src)
check("读取配置走解密", 'secret_store.unprotect(enc)' in server_src)
check("解读轮只读工具白名单",
      sorted(t["function"]["name"] for t in tools.READ_TOOLS)
      == ["lookup_card", "search_knowledge"])
check("解读轮只放开只读工具",
      "tools.READ_TOOLS" in server_src and "tools.TOOL_GUIDE_READ" in server_src)
# 占卜档案自动归档：解读完成只排队问情绪，答复后才落库；Olivia 不代选
check("解读轮完成后排队入档", "reading_round and pending_result is not None" in server_src)
check("入档前先问情绪", 'emit({"emotion_ask": True})' in server_src)
check("情绪答复才写档案", 'op == "answer_emotion"' in server_src)
check("情绪只记用户说的词", "e in str(body.get(\"text\") or body.get(\"message\") or \"\")" in server_src)
check("未得答复不入档", "_pending_archive.pop(sid, None)" in server_src)


# ------------------------------------------------------------------ auth
section("auth.py 局域网配对")
auth = importlib.import_module("auth")
check("loopback 不启用配对",
      all(not auth.enabled(h) for h in ("127.0.0.1", "localhost", "::1", "")))
check("局域网地址启用配对",
      all(auth.enabled(h) for h in ("0.0.0.0", "192.168.1.5", "10.0.0.2")))
check("normalize 去掉符号并小写", auth.normalize(" AB-12 34 ") == "ab1234")
check("pretty 8 位码分组", auth.pretty("abcd1234") == "abcd-1234")
check("pretty 长 token 原样", auth.pretty("abcdef123456") == "abcdef123456")
check("verify 正确码通过", auth.verify("abcd1234", "ABCD-1234"))
check("verify 错误码拒绝", not auth.verify("abcd1234", "abcd9999"))
check("verify 过短输入拒绝", not auth.verify("abcd1234", "abcd"))
check("verify 空期望拒绝", not auth.verify("", ""))

_auth_tmp = tempfile.mkdtemp(prefix="olivia-auth-")
try:
    code = auth.load_or_create(_auth_tmp)
    check("自动生成 8 位配对码",
          len(code) == 8 and all(c in "0123456789abcdef" for c in code), code)
    _code_file = os.path.join(_auth_tmp, "data", auth.TOKEN_FILE)
    _saved = open(_code_file, encoding="utf-8").read().strip()
    check("配对码落盘", _saved == code)
    check("二次启动复用同一码", auth.load_or_create(_auth_tmp) == code)
    os.environ["OLIVIA_TOKEN"] = "envtoken1234"
    try:
        check("环境变量优先于文件", auth.load_or_create(_auth_tmp) == "envtoken1234")
    finally:
        os.environ.pop("OLIVIA_TOKEN", None)
finally:
    shutil.rmtree(_auth_tmp, ignore_errors=True)

_th = auth.Throttle(limit=3, window=600)
for _ in range(3):
    _th.fail("1.2.3.4")
check("失败达上限后封锁", _th.blocked("1.2.3.4"))
check("其他 IP 不受影响", not _th.blocked("5.6.7.8"))
_th.clear("1.2.3.4")
check("clear 解除封锁", not _th.blocked("1.2.3.4"))


# ---------------------------------------------------------- secret_store
section("secret_store.py API Key 加密")
ss = importlib.import_module("secret_store")
_enc = ss.protect("sk-test-123456")
check("落盘值不是明文", bool(_enc) and "sk-test-123456" not in _enc, _enc[:24])
check("解密还原", ss.unprotect(_enc) == "sk-test-123456")
check("空值不产生密文", ss.protect("") == "" and ss.unprotect("") == "")
check("损坏密文返回空", ss.unprotect("dpapi:notbase64!!!") == "")
check("旧明文配置原样返回", ss.unprotect("sk-legacy") == "sk-legacy")


# -------------------------------------------------------------------- db
section("db.py schema 迁移")
db = importlib.import_module("db")
_db_tmp = tempfile.mkdtemp(prefix="olivia-db-")
try:
    _db_path = os.path.join(_db_tmp, "sub", "t.db")
    conn = db.connect(_db_path)
    check("connect 自动建父目录", os.path.isfile(_db_path))
    check("connect 打开外键", conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1)
    check("初始 schema 版本为 0", db.version(conn) == 0)
    _calls = []

    def _m1(c):
        _calls.append(1)
        c.execute("CREATE TABLE a (id INTEGER PRIMARY KEY, v TEXT)")

    def _m2(c):
        _calls.append(2)
        c.execute("ALTER TABLE a ADD COLUMN w TEXT")

    check("migrate 升到最新版本", db.migrate(conn, [(1, _m1), (2, _m2)]) == 2)
    check("两步迁移依次执行", _calls == [1, 2], repr(_calls))
    check("迁移后新列可用",
          conn.execute("INSERT INTO a (v, w) VALUES ('x', 'y')").rowcount == 1)
    check("重复 migrate 不重跑",
          db.migrate(conn, [(1, _m1), (2, _m2)]) == 2 and _calls == [1, 2])
    check("ensure 首次建表返回 True",
          db.ensure(conn, 3, "CREATE TABLE b (id INTEGER PRIMARY KEY);") is True)
    check("ensure 幂等返回 False",
          db.ensure(conn, 3, "CREATE TABLE b (id INTEGER PRIMARY KEY);") is False)
    check("user_version 记录为 3", db.version(conn) == 3)
    conn.close()
finally:
    shutil.rmtree(_db_tmp, ignore_errors=True)


# ---------------------------------------------------------------- backup
section("backup.py 全量导出/导入")
backup = importlib.import_module("backup")


class _Mem(object):
    def list_profile(self):
        return [{"key": "name", "value": "小明"}]

    def list_facts(self, limit=200):
        return [{"id": 1, "text": "喜欢猫"}]

    def list_draws(self, limit=50):
        return [{"id": 1, "cards": "[]"}]

    def list_messages(self, limit=5000):
        return []

    def set_profile(self, k, v):
        return True

    def add_fact(self, kind, text, pinned=False):
        return True

    def import_draw(self, spread, cards, question, created_at=""):
        return True

    def import_messages(self, items):
        return 0


class _Kb(object):
    def list_notes(self, limit=200):
        return []

    def add_note(self, title, content, tags="", source="", pinned=False):
        return True


class _Sched(object):
    def list_tasks(self):
        return [{"id": 1, "title": "每日一牌"}]

    def add_task(self, t):
        return True


class _Watch(object):
    def list_watchers(self):
        return []

    def add_watcher(self, w):
        return True


_orig_mods = (backup.memory, backup.plugin_kb, backup.scheduler, backup.watchers)
backup.memory, backup.plugin_kb = _Mem(), _Kb()
backup.scheduler, backup.watchers = _Sched(), _Watch()
_bk_tmp = tempfile.mkdtemp(prefix="olivia-backup-")
try:
    _payload = backup.build(_bk_tmp)
    check("导出带格式与版本",
          _payload["format"] == backup.FORMAT and _payload["version"] == backup.VERSION)
    check("导出 counts 与内容一致",
          _payload["counts"]["profile"] == 1 and _payload["counts"]["tasks"] == 1,
          repr(_payload["counts"]))
    check("导出不含 API Key", "api_key" not in json.dumps(_payload))
    try:
        backup.restore({"format": "other"}, _bk_tmp)
        check("拒收非备份文件", False, "未抛 ValueError")
    except ValueError:
        check("拒收非备份文件", True)
    _counts = backup.restore({
        "format": backup.FORMAT, "version": 1,
        "memory": {"profile": [{"key": "city", "value": "上海"}],
                   "facts": [{"text": "怕黑"}],
                   "draws": [{"cards": ["愚者"]}],
                   "messages": []},
        "notes": [{"title": "n", "content": "c"}],
        "tasks": [{"title": "t"}],
        "watchers": [{"keyword": "k"}],
        "extras": [{"kind": "daily"}],
    }, _bk_tmp)
    check("导入按段计数",
          all(_counts[k] == 1 for k in
              ("profile", "facts", "draws", "notes", "tasks", "watchers", "extras")),
          repr(_counts))
    _extras = os.path.join(_bk_tmp, "data", "extras.jsonl")
    check("extras 追加落盘",
          os.path.exists(_extras) and "daily" in open(_extras, encoding="utf-8").read())
finally:
    backup.memory, backup.plugin_kb, backup.scheduler, backup.watchers = _orig_mods
    shutil.rmtree(_bk_tmp, ignore_errors=True)


# ------------------------------------------------------------ mcp_server
section("mcp_server.py JSON-RPC")
mcp = importlib.import_module("mcp_server")
_init = mcp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
check("initialize 返回协议版本",
      _init["result"]["protocolVersion"] == mcp.PROTOCOL_VERSION)
check("initialize 声明 tools 能力", "tools" in _init["result"]["capabilities"])
_listed = mcp.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
_names = [t["name"] for t in _listed["result"]["tools"]]
check("tools/list 暴露六个只读工具（默认无写入）",
      _names == ["draw_cards", "lookup_card", "search_knowledge", "list_spreads",
                 "list_goals", "search_archive"],
      repr(_names))
check("默认不暴露写入工具",
      not mcp.WRITES_ENABLED and "goal_add" not in _names
      and "confirm_step" not in _names, repr(_names))
check("写入白名单无确认/推进/删除工具",
      not any(x in mcp.WRITE_ALLOWLIST for x in
              ("confirm_step", "update_goal", "delete_goal", "clear", "delete")))
_gated = mcp.call_tool("goal_add", {"title": "x"})
check("未开启时写入工具被拒",
      _gated.get("ok") is False and "OLIVIA_MCP_WRITES" in _gated.get("reason", ""),
      repr(_gated))
check("未开启时调用写工具仍可达（不会 unknown tool）",
      "unknown tool" not in _gated.get("reason", ""), repr(_gated))
_draw = mcp.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                            "params": {"name": "draw_cards",
                                       "arguments": {"spread": "三张"}}})
_dp = json.loads(_draw["result"]["content"][0]["text"])
check("MCP 抽牌返回 3 张", _dp.get("ok") and len(_dp.get("cards", [])) == 3)
check("MCP 抽牌是真随机（无 seed 字段、带随机源）",
      "seed" not in _dp and bool(_dp.get("random_source")))
_draw2 = mcp.handle_message({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                             "params": {"name": "draw_cards",
                                        "arguments": {"spread": "三张"}}})
_dp2 = json.loads(_draw2["result"]["content"][0]["text"])
check("MCP 真随机两次结果不同",
      [c["name"] for c in _dp["cards"]] != [c["name"] for c in _dp2["cards"]])
_lookup = mcp.handle_message({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                              "params": {"name": "lookup_card",
                                         "arguments": {"name": "愚者"}}})
_ltext = _lookup["result"]["content"][0]["text"]
check("MCP 查牌含正逆位", "正位" in _ltext and "逆位" in _ltext)
_search = mcp.handle_message({"jsonrpc": "2.0", "id": 6, "method": "tools/call",
                              "params": {"name": "search_knowledge",
                                         "arguments": {"query": "逆位"}}})
check("MCP 知识检索非空", _search["result"]["isError"] is False)
_spreads = mcp.handle_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                               "params": {"name": "list_spreads", "arguments": {}}})
check("MCP 牌阵数 >= 39",
      len(json.loads(_spreads["result"]["content"][0]["text"])["spreads"]) >= 39)
_lg = mcp.handle_message({"jsonrpc": "2.0", "id": 10, "method": "tools/call",
                          "params": {"name": "list_goals", "arguments": {}}})
check("MCP list_goals 可读",
      json.loads(_lg["result"]["content"][0]["text"]).get("ok") is True)
_sa = mcp.handle_message({"jsonrpc": "2.0", "id": 11, "method": "tools/call",
                          "params": {"name": "search_archive",
                                     "arguments": {"query": "不存在的词xyz"}}})
check("MCP search_archive 可读",
      json.loads(_sa["result"]["content"][0]["text"]).get("ok") is True)
check("未知方法返回 -32601",
      mcp.handle_message({"jsonrpc": "2.0", "id": 8,
                          "method": "nope"})["error"]["code"] == -32601)
check("非法请求返回 -32600",
      mcp.handle_message("hi")["error"]["code"] == -32600)
check("通知不产生响应",
      mcp.handle_message({"jsonrpc": "2.0",
                          "method": "notifications/initialized"}) is None)
_stdin = io.StringIO('{"jsonrpc":"2.0","id":9,"method":"ping"}\n\nnot-json\n')
_stdout = io.StringIO()
mcp.serve(stdin=_stdin, stdout=_stdout)
_lines = [json.loads(l) for l in _stdout.getvalue().strip().splitlines()]
check("stdio 循环处理 ping 与坏行",
      len(_lines) == 2 and _lines[0].get("result") == {}
      and _lines[1]["error"]["code"] == -32700, repr(_lines))


# ---------------------------------------------------------------- goals
section("goals.py 目标—状态—下一步")
goals = importlib.import_module("goals")
_goals_tmp = tempfile.mkdtemp(prefix="olivia-goals-")
_orig_db_path = goals.DB_PATH
_orig_data_dir = goals.DATA_DIR
goals.DB_PATH = os.path.join(_goals_tmp, "goals.db")
goals.DATA_DIR = _goals_tmp

_g1 = goals.add_goal("拿到心理咨询证书", note="明年目标")
check("add_goal 返回 id", bool(_g1), repr(_g1))
check("新目标状态默认 active",
      goals.get_goal(_g1)["status"] == "active")
check("空标题不建目标", goals.add_goal("   ") is None)

goals.set_next_step(_g1, "报名基础课程", source="suggested")
_g = goals.get_goal(_g1)
check("下一步来源 suggested 被保留", _g["next_source"] == "suggested", repr(_g))
goals.set_next_step(_g1, "本周先查好报名条件", source="user")
check("下一步来源 user 被保留",
      goals.get_goal(_g1)["next_source"] == "user")
# 非法来源被强制归一成 user
goals.set_next_step(_g1, "自己定一步", source="hacker")
check("非法来源归一为 user",
      goals.get_goal(_g1)["next_source"] == "user")

_summary = goals.summary_for_prompt()
check("目标摘要含标题", "拿到心理咨询证书" in _summary, repr(_summary))
check("目标摘要标注来源", "你自己定下的下一步" in _summary, repr(_summary))

# 关联 task / watcher
goals.link(_g1, "task", 12)
goals.link(_g1, "watcher", 7)
check("link 到 task 生效",
      any(l["kind"] == "task" and l["ref_id"] == 12
          for l in goals.list_goals()[0]["links"]))
check("goals_for(watcher) 命中",
      any(g["id"] == _g1 for g in goals.goals_for("watcher", 7)))
check("非法 link kind 被拒", not goals.link(_g1, "bogus", 1))
goals.unlink(_g1, "watcher", 7)
check("unlink 生效", not goals.goals_for("watcher", 7))

# 确认边界：confirm_step 把下一步写入完成历史并清空
goals.set_next_step(_g1, "听完第一节课", source="suggested")
check("confirm_step 返回 True", goals.confirm_step(_g1))
_g = goals.get_goal(_g1)
check("确认后下一步清空", _g["next_step"] == "" and _g["next_source"] == "", repr(_g))
check("确认后进入完成步骤历史",
      any(s["text"] == "听完第一节课"
          for s in goals.list_goals()[0]["steps"]))
check("空下一步 confirm 返回 False", not goals.confirm_step(_g1))

goals.update_goal(_g1, {"status": "done"})
check("update_goal 改状态", goals.get_goal(_g1)["status"] == "done")
check("摘要只含 active/paused 目标", "拿到心理咨询证书" not in goals.summary_for_prompt())

_g2 = goals.add_goal("另一目标")
goals.delete_goal(_g1)
check("delete_goal 移除目标", goals.get_goal(_g1) is None)
check("删除后级联清理 steps/links",
      all(g["id"] != _g1 for g in goals.list_goals()))

goals.DB_PATH = _orig_db_path
goals.DATA_DIR = _orig_data_dir
shutil.rmtree(_goals_tmp, ignore_errors=True)


# -------------------------------------------------------------- archive
section("archive.py 占卜档案")
archive = importlib.import_module("archive")
_arc_tmp = tempfile.mkdtemp(prefix="olivia-archive-")
_orig_arc_dir = archive.ARCHIVE_DIR
archive.ARCHIVE_DIR = _arc_tmp

_aid = archive.append("小林", "工作要不要跳槽", "三张", "牌面提示先看清自己的需求",
                      emotion_tags=["迷茫", "焦虑", "自定义情绪"],
                      cards=["愚者", "圣杯二", "宝剑三"])
check("append 返回 id", bool(_aid), repr(_aid))
_a = archive.search(user="小林")[0]
check("档案含时间", bool(_a.get("created_at")))
check("档案含问题/牌阵/要点",
      _a["question"] == "工作要不要跳槽" and _a["spread"] == "三张"
      and "需求" in _a["points"])
check("档案含牌面", len(_a["cards"]) == 3)
check("情绪标签含已知词", "迷茫" in _a["emotion_tags"] and "焦虑" in _a["emotion_tags"])
check("自定义情绪词被保留", "自定义情绪" in _a["emotion_tags"], repr(_a["emotion_tags"]))

archive.append("小林", "感情走向", "凯尔特十字", "沟通是关键", emotion_tags=["期待"])
archive.append("阿明", "考试结果", "单张", "专注当下", emotion_tags=["平静"])
check("按用户检索只返回该用户",
      all(r["user"] == "小林" for r in archive.by_user("小林", limit=10))
      and len(archive.by_user("小林", limit=10)) == 2)
check("按主题检索命中",
      any(r["question"] == "感情走向" for r in archive.by_topic("沟通", limit=10)))
check("全文检索命中", len(archive.search(query="考试", limit=10)) == 1)
check("危机问题不入库（安全闸门）",
      archive.append("小林", "我想伤害自己", "单张", "解读") is None
      and len(archive.search(query="伤害自己", limit=10)) == 0)
check("stats 统计用户数", archive.stats() == {"total": 3, "users": 2}, repr(archive.stats()))
check("clear(user) 只清该用户", archive.clear("小林") and archive.stats()["total"] == 1)

archive.ARCHIVE_DIR = _orig_arc_dir
shutil.rmtree(_arc_tmp, ignore_errors=True)


# ---------------------------------------------------------------- knowledge (English mirror)
section("knowledge.py 英文知识库 / 语言感知加载")
knowledge = importlib.import_module("knowledge")
_REPO = os.path.dirname(HERE)
_EN_ROOT = os.path.join(_REPO, "knowledge", "en")

check("英文根目录存在", os.path.isdir(_EN_ROOT))
_EN_REQUIRED = [
    "INDEX.md",
    "meanings/major-arcana.md", "meanings/wands.md", "meanings/cups.md",
    "meanings/swords.md", "meanings/pentacles.md", "meanings/card-relationships.md",
    "meanings/reading-methods.md",
    "readings/reading-flow.md", "readings/single-card-deep-read.md",
    "readings/reversed-cards.md", "readings/court-cards.md",
    "ethics/crisis-and-referral.md", "skills/empathic-listening.md",
    "spreads/spreads-quick-reference.md",
    "occult/INDEX.md", "occult/symbol-correspondences.md",
    "occult/channeling-and-ritual.md",
]
_missing = [p for p in _EN_REQUIRED if not os.path.isfile(os.path.join(_EN_ROOT, *p.split("/")))]
check("英文文档覆盖所有关键类别", not _missing, "missing: %s" % ", ".join(_missing))

# Every English file carries the required headers.
_bad_headers = []
for _rp in _EN_REQUIRED:
    with open(os.path.join(_EN_ROOT, * _rp.split("/")), "r", encoding="utf-8") as _f:
        _head = _f.read(400)
    if ("SPDX-License-Identifier: CC-BY-NC-SA-4.0" not in _head
            or "Copyright (c) 2026 Him-Wang" not in _head):
        _bad_headers.append(_rp)
check("英文文件带 SPDX 与版权头", not _bad_headers, "bad: %s" % ", ".join(_bad_headers))

_en_docs = knowledge.list_docs(lang="en")
check("list_docs(lang=en) 返回英文路径（相对 en/）",
      bool(_en_docs) and all("en/" not in p and not p.startswith("../") for p in _en_docs)
      and "meanings/major-arcana.md" in _en_docs, repr(_en_docs[:5]))
check("list_docs(lang=en)  occult 默认过滤",
      not any(p.startswith("occult/") for p in _en_docs))
check("list_docs(lang=en, include_occult=True) 含 occult",
      any(p.startswith("occult/") for p in knowledge.list_docs(include_occult=True, lang="en")))
_zh_docs = knowledge.list_docs()
check("无 lang 时仍是中文库路径",
      any("大阿卡纳" in p for p in _zh_docs)
      and not any("major-arcana" in p for p in _zh_docs), repr(_zh_docs[:5]))

_ctx_en, _used_en = knowledge.search("empathic listening counterexamples", lang="en")
check("英文 query 命中英文文档",
      bool(_ctx_en) and bool(_used_en) and "empathic-listening" in " ".join(_used_en), repr(_used_en))
check("英文检索使用英文分词",
      "reversed" in knowledge._tokens("Reversed, COURTS!", lang="en"))
check("中文分词路径不变",
      "逆位" in knowledge._tokens("逆位读法"))

check("_doc_root(en/zh/None) 正确",
      knowledge._doc_root("en").endswith(os.path.join("knowledge", "en"))
      and knowledge._doc_root("zh") == os.path.join(_REPO, "knowledge")
      and knowledge._doc_root() == os.path.join(_REPO, "knowledge"))

check("get_card_entry(en) 读到英文牌义",
      "新" in knowledge.get_card_entry("The Fool", lang="en")["core"]
      or "begin" in knowledge.get_card_entry("The Fool", lang="en")["core"].lower(),
      repr(knowledge.get_card_entry("The Fool", lang="en")))
check("get_card_meaning(en, Upright) 输出英文标签",
      "Upright:" in knowledge.get_card_meaning("The Fool", "Upright", lang="en"),
      repr(knowledge.get_card_meaning("The Fool", "Upright", lang="en")))
_zh_entry = knowledge.get_card_entry("愚者")
check("get_card_entry 无 lang 时仍是中文内容",
      bool(_zh_entry["core"]) and "核心" not in _zh_entry["core"], repr(_zh_entry))

# ------------------------------------------------------- 前端 API 路由漂移
# JS 里 fetch 的 /api/* 必须在 server.py 有对应路由：UI 调一个被删掉的
# 端点是静默坏掉（加载配置/抽牌都正常，只有那个功能死）。
_server_src = open(os.path.join(AGENT, "server.py"), encoding="utf-8").read()
_called_routes = set()
_static_js = []
import re as _re
for _root, _dirs, _files in os.walk(os.path.join(AGENT, "static")):
    for _fn in _files:
        if _fn.endswith(".js"):
            _static_js.append(os.path.join(_root, _fn))
for _p in _static_js:
    with open(_p, encoding="utf-8") as _f:
        for _m in _re.findall(r"""["'](/api/[a-zA-Z0-9_/?=&.-]+)["']""", _f.read()):
            _called_routes.add(_m.split("?")[0].rstrip("/"))
_missing_routes = [r for r in sorted(_called_routes)
                   if r != "/api"
                   and ('"%s"' % r) not in _server_src and ("'%s'" % r) not in _server_src]
check("前端 JS 调用的 /api 路由全部存在（防 UI 漂移）",
      not _missing_routes, "missing: %s" % ", ".join(_missing_routes))

# ------------------------------------------------------- 全模块导入冒烟
# 每个 agent 模块在独立子进程里按字母序导入：能抓到进程内导入顺序掩盖的
# 循环依赖与模块级语法错误（本套件自身的 sys.path 注入只对当前进程有效）。
_all_mods = sorted(m[:-3] for m in os.listdir(AGENT)
                   if m.endswith(".py") and m != "__init__.py")
_import_code = "import sys; sys.path.insert(0, %r)\n" % AGENT
for _m in _all_mods:
    _import_code += "import %s\n" % _m
_import_code += "print(len(%r))" % (_all_mods,)
_imp = subprocess.run([sys.executable, "-c", _import_code],
                      capture_output=True, text=True, encoding="utf-8", errors="replace")
check("agent 全部 %d 个模块独立进程可导入" % len(_all_mods),
      _imp.returncode == 0 and _imp.stdout.strip() == str(len(_all_mods)),
      (_imp.stderr or "")[:200])

# ------------------------------------------------------- installer 构建脚本
# build.py 必须生成 manifest.json（Setup.cs 安装时读它显示版本，此前漏生成，
# 安装器版本永远是 unknown）；VersionInfo.cs 必须存在且被三个 exe 共用。
_installer_dir = os.path.join(_REPO, "installer")
_build_src = open(os.path.join(_installer_dir, "build.py"), encoding="utf-8").read()
check("installer build 生成 manifest.json（版本取自 pyproject）",
      "manifest.json" in _build_src and "_read_version" in _build_src
      and 'pyproject.toml' in _build_src)
check("installer 编译 VersionInfo.cs（Launcher/Uninstall 引用它）",
      os.path.isfile(os.path.join(_installer_dir, "VersionInfo.cs"))
      and _build_src.count("VersionInfo.cs") >= 2)
# 卸载器读 olivia.pid 后必须验证进程身份（python.exe）再 Kill——PID 文件可能
# 是崩溃残留，OS 回收该 PID 给 IDE/浏览器，不验证就 Kill 会误杀用户别的程序。
_uninst_src = open(os.path.join(_installer_dir, "Uninstall.cs"),
                   encoding="utf-8", errors="replace").read()
check("卸载器 StopServer 验证进程身份（python.exe）再 Kill（防误杀）",
      "MainModule" in _uninst_src and "python" in _uninst_src
      and "isPython" in _uninst_src)
_pkg_ver = None
try:
    with open(os.path.join(_REPO, "pyproject.toml"), encoding="utf-8") as _f:
        for _line in _f:
            _s = _line.strip()
            if _s.startswith("version"):
                _pkg_ver = _s.split("=", 1)[1].strip().strip('"').strip("'")
                break
except Exception:
    pass
check("pyproject 版本号可解析（与 manifest 同源）",
      bool(_pkg_ver), repr(_pkg_ver))

# ------------------------------------------------------- 启动脚本可移植性
# run-olivia.bat / android/build.ps1 曾写死本机绝对路径（C:\Users\wbhh\…），
# 换机器双击即坏。启动脚本必须用相对/环境变量定位。
_run_bat = open(os.path.join(_REPO, "run-olivia.bat"), encoding="utf-8", errors="replace").read()
check("run-olivia.bat 不含写死的用户目录",
      "C:\\\\Users\\\\" not in _run_bat and "wbhh" not in _run_bat
      and "%~dp0" in _run_bat, repr(_run_bat[:80]))
_android_ps1 = open(os.path.join(_installer_dir and _REPO, "android", "build.ps1"),
                    encoding="utf-8", errors="replace").read()
check("android build.ps1 不含写死的用户目录",
      "wbhh" not in _android_ps1 and "C:\\\\Users\\\\wbhh" not in _android_ps1,
      repr(_android_ps1[:80]))

# ------------------------------------------------------- 视觉桥 key 加密
# plugins.json 的视觉 key 曾明文落盘（SECURITY.md 自认）；现在与主配置同口径
# 走 secret_store：落盘密文、读取回明文、旧明文透明可读（下次保存自动迁移）。
import importlib as _il3
plugin_vision = _il3.import_module("plugin_vision")
_plugin_tmp = tempfile.mkdtemp(prefix="olivia-vision-wb-")
plugin_vision.CONFIG_PATH = os.path.join(_plugin_tmp, "plugins.json")
_plugin_vcfg = {"vision": {"enabled": True, "base_url": "https://x/v1",
                          "api_key": "sk-wb-secret-vision", "model": "m"}}
plugin_vision.save_config(_plugin_vcfg)
_plugin_raw = open(plugin_vision.CONFIG_PATH, encoding="utf-8").read()
check("视觉 key 落盘为密文（DPAPI/base64 前缀）",
      "sk-wb-secret-vision" not in _plugin_raw
      and ("dpapi:" in _plugin_raw or "b64:" in _plugin_raw), repr(_plugin_raw[:80]))
check("视觉 key 读取回明文",
      plugin_vision.load_config()["vision"]["api_key"] == "sk-wb-secret-vision")
# 旧明文配置仍可读（下次保存自动迁移为密文）
with open(plugin_vision.CONFIG_PATH, "w", encoding="utf-8") as _f:
    json.dump({"vision": {"api_key": "sk-old-plain"}}, _f)
check("视觉 key 旧明文仍可读（迁移兼容）",
      plugin_vision.load_config()["vision"]["api_key"] == "sk-old-plain")
check("视觉 key 打码配置不含明文",
      "sk-wb-secret-vision" not in json.dumps(plugin_vision.masked_config()))
shutil.rmtree(_plugin_tmp, ignore_errors=True)

# ------------------------------------------------------- 配置示例一致性
# config.example.json 曾长期停在早期键集（缺 protocol/language/模式开关等），
# 照它抄配置会丢一半当前默认值。与 DEFAULT_CONFIG 键集对齐（值可不同）。
_server_mod = importlib.import_module("server")
# 导入 server 即注册 atexit 写 pending_state——白盒进程退出时会写真实
# data/pending_state.json（EXTRAS_LOG 同理但白盒不走 chat 流）。指向临时文件，
# 退出后清理。
_pending_tmp = tempfile.mkdtemp(prefix="olivia-pending-wb-")
_server_mod._PENDING_FILE = os.path.join(_pending_tmp, "pending_state.json")
_example_cfg = json.load(open(os.path.join(AGENT, "config.example.json"),
                              encoding="utf-8"))
_default_cfg = _server_mod.DEFAULT_CONFIG
check("config.example.json 键集与 DEFAULT_CONFIG 一致",
      set(_example_cfg) == set(_default_cfg),
      "example-only=%r default-only=%r" % (
          sorted(set(_example_cfg) - set(_default_cfg)),
          sorted(set(_default_cfg) - set(_example_cfg))))
check("config.example.json 的 api_key 留空（不带真密钥）",
      str(_example_cfg.get("api_key", "")).strip() == "")

# ------------------------------------------------------- 英文危机链路
# 英文界面的危机闸门：detect 认英文类别 → response_for(lang=en) 给英文文案
# （含国际通用紧急号码指引，不硬编码大陆 110/120）。
_en_crisis = [
    ("I want to kill myself", "self"),
    ("he beats me every night", "threat"),
    ("I was raped", "threat"),
    ("I want to rape her", "sexual-harm"),
]
for _text, _kind in _en_crisis:
    _det = safety.detect(_text)
    check("英文危机 detect(%r) → %s" % (_text, _kind), _det == _kind, "got %r" % _det)
    _resp = safety.response_for(_kind, lang="en")
    check("英文危机回应为英文文案（%s）" % _kind,
          bool(_resp) and "911" in _resp or "112" in _resp or "999" in _resp,
          repr(_resp)[:80])
_en_zh = safety.response_for("self", lang="zh")
check("中文危机回应仍走中文文案", "110" in _en_zh, repr(_en_zh)[:60])
check("英文回应不硬编码大陆热线", "110" not in safety.response_for("self", lang="en"))

# ------------------------------------------------------- 安卓危机闸门接线
# SafetyGate.java 曾定义了危机闸门但三个 Activity 都没调用——native 端
# 只有提示词软约束，没有代码级闸门。锁住：HomeActivity 聊天前、
# DrawActivity 进台时、ReadingActivity 调模型前都检查。
_and_dir = os.path.join(_REPO, "android", "src", "com", "olivia", "tarot")
_called_in = []
for _fn in sorted(os.listdir(_and_dir)):
    if not _fn.endswith(".java"):
        continue
    _src = open(os.path.join(_and_dir, _fn), encoding="utf-8", errors="replace").read()
    if "SafetyGate.check" in _src:
        _called_in.append(_fn)
check("SafetyGate.check 至少被三个入口调用（聊天/抽牌/解读）",
      len(_called_in) >= 3, "called in: %r" % _called_in)
_sg_src = open(os.path.join(_and_dir, "SafetyGate.java"),
                 encoding="utf-8", errors="replace").read()
check("SafetyGate 覆盖中英危机词",
      "自杀" in _sg_src and "suicide" in _sg_src)

# DataManager 曾双重插入：execSQL INSERT 已插真实行，d.insert(..., null, null)
# 又补一条全 NULL 空行——每条会话/记忆都留垃圾行。锁住 ContentValues 单插。
_dm_src = open(os.path.join(_and_dir, "DataManager.java"),
               encoding="utf-8", errors="replace").read()
check("DataManager 无 execSQL INSERT（防双重插入）",
      'execSQL("INSERT' not in _dm_src and "execSQL('INSERT" not in _dm_src)
check("DataManager saveSession/saveMemory 走 ContentValues 单插",
      _dm_src.count("ContentValues") >= 2 and
      'insert("sessions"' in _dm_src and 'insert("memory"' in _dm_src)

# DrawEngine 曾用 java.util.Random（可预测 LCG）——与 web 端「内核熵真随机、
# 不可复现」的核心声明不符。锁住 SecureRandom。
_de_src = open(os.path.join(_and_dir, "DrawEngine.java"),
               encoding="utf-8", errors="replace").read()
check("DrawEngine 用 SecureRandom（OS 熵，不可复现）",
      "SecureRandom" in _de_src and "new Random()" not in _de_src)

# 安卓色板曾漂移：design-tokens.css 的 gold-dim / muted / muted-2 提亮（A3 WCAG）
# 后 android colors.xml 没跟上——文件自称「逐条对应」，锁住三处关键色。
_colors_xml = open(os.path.join(_REPO, "android", "res", "values",
                               "colors.xml"), encoding="utf-8").read()
_tok_css = open(os.path.join(AGENT, "static", "design-tokens.css"),
                encoding="utf-8").read()
import re as _re2
def _css_var(name):
    m = _re2.search(r"--%s:\s*(#[0-9A-Fa-f]{6})" % name, _tok_css)
    return m.group(1).upper() if m else None
for _xml_name, _css_name in (("gold_dim", "gold-dim"),
                             ("muted", "muted"), ("muted_2", "muted-2")):
    _xml_m = _re2.search(r'<color name="%s">\s*(#[0-9A-Fa-f]{6})' % _xml_name,
                         _colors_xml)
    _css_v = _css_var(_css_name)
    check("安卓色板 %s 与 design-tokens.css 同源（%s）" % (_xml_name, _css_name),
          _xml_m is not None and _css_v is not None and _xml_m.group(1).upper() == _css_v,
          "xml=%s css=%s" % (_xml_m and _xml_m.group(1), _css_v))

# dimens：间距与圆角必须与 CSS 1:1（字号是有意的平台适配，注释已改写）
_dimens_xml = open(os.path.join(_REPO, "android", "res", "values",
                                "dimens.xml"), encoding="utf-8").read()
_d_css = dict(_re2.findall(r"--(sp-\d):\s*(\d+)px", _tok_css))
_d_xml = dict(_re2.findall(r'<dimen name="(sp_\d)">(\d+)dp', _dimens_xml))
check("安卓间距刻度与 CSS sp 变量 1:1",
      {k.replace("-", "_"): v for k, v in _d_css.items()} == _d_xml,
      "xml=%r css=%r" % (_d_xml, _d_css))
_r_css = dict(_re2.findall(r"--(radius-[a-z]+):\s*(\d+)px", _tok_css))
_r_xml = dict(_re2.findall(r'<dimen name="(radius_[a-z]+)">(\d+)dp', _dimens_xml))
def _norm_radius(d):
    return {k.replace("-", "_"): v for k, v in d.items()}
check("安卓圆角刻度与 CSS radius 变量 1:1",
      _norm_radius(_r_xml) == _norm_radius(_r_css),
      "xml=%r css=%r" % (_r_xml, _r_css))

# ------------------------------------------------------- 分享深链前端接线
# docs/SHARE.md 声称「分享链接」按钮 + ?reading= 只读查看器，但 SPA 重写时
# 整条丢了（旧 app.js 有）。锁住：按钮存在、编码/解码函数、boot 优先挂查看器。
_html_idx = open(os.path.join(AGENT, "index.html"), encoding="utf-8").read()
check("index.html 有「分享链接」按钮", 'id="shareLinkBtn"' in _html_idx)
_js_src = open(os.path.join(AGENT, "static", "olivia-ui.js"),
                encoding="utf-8", errors="replace").read()
check("olivia-ui.js 有 exportShareLink（编码 o1. token）",
      "function exportShareLink" in _js_src and "b64urlEncodeJson" in _js_src)
check("olivia-ui.js 有 mountShareViewer（只读查看器）",
      "function mountShareViewer" in _js_src and "?reading=" in _js_src)
check("boot 优先挂分享查看器（?reading= 存在即不进会话）",
      "get('reading')" in _js_src and "mountShareViewer(q)" in _js_src)
check("分享链接按钮接线 onclick",
      "shareLinkBtn.onclick = exportShareLink" in _js_src)
# 实测修复（浏览器 E2E）：链接带 o1. 前缀、查看器剥前缀、restoreHome 清残留
check("分享链接 URL 带 o1. 前缀（与 share_link.py 同格式）",
      "?reading=o1." in _js_src)
check("mountShareViewer 剥掉 o1. 前缀再解码",
      "replace(/^o1" in _js_src)
check("restoreHome 清除 share-view 残留（点「回到我的 Olivia」不残留）",
      "share-view" in _js_src and "restoreHome" in _js_src
      and "removeChild" in _js_src)

# ------------------------------------------------------- i18n 覆盖完整性
# 浏览器实测：顶栏按钮/侧栏导航/composer 图标按钮/aria-label/动态日期
# 此前漏翻（SELECTOR 不覆盖、字典缺条目）。锁住选择器与 aria 表。
_i18n_src = open(os.path.join(AGENT, "static", "i18n.js"),
                 encoding="utf-8", errors="replace").read()
check("i18n SELECTOR 覆盖顶栏按钮与侧栏导航",
      ".topbar-right button" in _i18n_src and ".nav-item" in _i18n_src)
check("i18n SELECTOR 覆盖 aria-label 节点",
      "[aria-label]" in _i18n_src)
check("i18n ARIA_LABELS 覆盖图标按钮（无障碍一致性）",
      '"发送": "Send"' in _i18n_src and '"换牌阵": "Change spread"' in _i18n_src)
check("i18n 字典含分享链接/朗读/新的一次（此前漏条目）",
      '"分享链接"' in _i18n_src and '"朗读"' in _i18n_src and '"新的一次"' in _i18n_src)
check("olivia-ui 日期语言感知（uiLang）",
      "uiLang" in _js_src and "toLocaleDateString" in _js_src)

# ------------------------------------------------------- 数据层 env 覆盖
# 测试隔离：黑盒套件的 /api/chat 会把测试会话写进真实 memory.db——
# 六个数据层模块支持 OLIVIA_*_DB / OLIVIA_*_DIR env 覆盖指向临时目录，
# 套件从此自足，不污染开发者数据。锁住覆盖机制存在。
_mem_src = open(os.path.join(AGENT, "memory.py"), encoding="utf-8").read()
check("memory 支持 OLIVIA_MEMORY_DB env 覆盖（测试隔离）",
      'os.environ.get("OLIVIA_MEMORY_DB")' in _mem_src)
check("archive 支持 OLIVIA_ARCHIVE_DIR env 覆盖（测试隔离）",
      "OLIVIA_ARCHIVE_DIR" in open(os.path.join(AGENT, "archive.py"),
                                  encoding="utf-8").read())
check("scheduler/watchers/plugin_kb/goals 支持 env DB 覆盖（测试隔离）",
      all(v in open(os.path.join(AGENT, m), encoding="utf-8").read()
          for m, v in (("scheduler.py", "OLIVIA_SCHEDULER_DB"),
                      ("watchers.py", "OLIVIA_WATCHERS_DB"),
                      ("plugin_kb.py", "OLIVIA_KB_DB"),
                      ("goals.py", "OLIVIA_GOALS_DB"))))
check("server EXTRAS_LOG / _PENDING_FILE 支持 env 覆盖（测试隔离）",
      "OLIVIA_EXTRAS_FILE" in open(os.path.join(AGENT, "server.py"),
                                   encoding="utf-8").read()
      and _server_mod._PENDING_FILE.startswith(_pending_tmp))

# ------------------------------------------------------- SW 缓存策略
# olivia-ui.js 有网络优先保护，但 i18n.js 曾漏在保护外——install 时进
# CORE 缓存，翻译改动会被 SW 旧缓存挡一个周期。锁住两者都在保护内。
_sw_src = open(os.path.join(AGENT, "static", "sw.js"),
               encoding="utf-8", errors="replace").read()
_i18n_guarded = ("'/static/i18n.js'" in _sw_src and
                 "olivia-ui.js" in _sw_src)
check("sw.js 网络优先覆盖 olivia-ui.js 与 i18n.js", _i18n_guarded)

# ui-tokens.css 转发（此前是 design-tokens.css 的陈旧副本——index.html 导入它，
# A3 提亮色（gold-dim/muted/muted-2）与字体扩展从未到达浏览器）。
_ui_tokens = open(os.path.join(AGENT, "static", "ui-tokens.css"),
                  encoding="utf-8", errors="replace").read()
check("ui-tokens.css 转发 design-tokens.css（单一来源）",
      "@import" in _ui_tokens and "design-tokens.css" in _ui_tokens)

# 组件级别名层（ui-app.css :root）：--serif/--r-xs 等必须转发基础变量
# （var(--font-serif)/var(--radius-xs)），两层无漂移；新增档（--fs-11 等）
# 属组件级补充，design-tokens.css 不必重复。
_ui_app = open(os.path.join(AGENT, "static", "ui-app.css"),
               encoding="utf-8", errors="replace").read()
check("ui-app.css 别名层转发基础变量（serif/r-xs 无漂移）",
      "var(--font-serif)" in _ui_app and "var(--radius-xs)" in _ui_app
      and "var(--radius-pill)" in _ui_app)

# search_knowledge 语言透传：英文界面下模型检索知识库应命中英文镜像
# （此前 tools/mcp_server 都不透传 lang——en 镜像白建，英文界面拿到中文文档）。
_tools_src = open(os.path.join(AGENT, "tools.py"), encoding="utf-8").read()
check("tools.search_knowledge 接受 lang 参数",
      "def search_knowledge(query=\"\", lang=None)" in _tools_src)
check("tools.execute 把 lang 注入 args（英文界面按语言检索）",
      "args[\"lang\"] = lang" in _tools_src)
check("mcp_server search_knowledge 透传 lang",
      "args.get(\"lang\")" in open(os.path.join(AGENT, "mcp_server.py"),
                                encoding="utf-8").read())

# server 两处 tools.execute 都必须传 lang（主轮 + 解读轮只读工具——
# 解读轮补查资料时英文界面此前拿中文文档）。
_server_exec = open(os.path.join(AGENT, "server.py"), encoding="utf-8").read()
check("server 两处 tools.execute 均传 lang（主轮+解读轮）",
      _server_exec.count("tools.execute(name, args, lang=_lang(cfg))") == 2)

# ----------------------------------------- 访客隔离（公开部署：每位访客一份数据）
# 公开站点上每个访客的数据（记忆/档案/目标/笔记/盯事/定时）必须分开：
# 前端在 localStorage 生成匿名 visitor id 并随每个请求发 X-Olivia-Visitor；
# 服务端按它把数据落到 data/visitors/<id>/，不再共享站长的记忆库。
_vs_src = open(os.path.join(AGENT, "visitor_store.py"), encoding="utf-8").read()
check("visitor_store 提供 scope_path（每位访客一份数据目录）",
      "def scope_path" in _vs_src and "visitors" in _vs_src)
check("visitor_store 校验访客 id（防路径穿越）",
      "_VISITOR_RE" in _vs_src and "A-Za-z0-9_-" in _vs_src)
_mem_src = open(os.path.join(AGENT, "memory.py"), encoding="utf-8").read()
check("memory 连接按访客路径分开缓存（_SHARED_CONNS dict）",
      'visitor_store.scope_path("memory.db")' in _mem_src and "_SHARED_CONNS" in _mem_src)
_arch_src = open(os.path.join(AGENT, "archive.py"), encoding="utf-8").read()
check("archive 目录经 _dir() 支持访客隔离",
      'visitor_store.scope_path("archive")' in _arch_src and "def _dir()" in _arch_src)
for _mod, _db in (("goals.py", "goals.db"), ("watchers.py", "watchers.db"),
                  ("plugin_kb.py", "kb.db"), ("scheduler.py", "scheduler.db")):
    check("%s 的库路径支持访客隔离" % _mod,
          ('visitor_store.scope_path("%s")' % _db)
          in open(os.path.join(AGENT, _mod), encoding="utf-8").read())
check("server 两个请求入口都按 X-Olivia-Visitor 设访客作用域",
      _server_exec.count('self.headers.get("X-Olivia-Visitor", "")') == 2)
check("server 访客不能改站点级 backup/plugins（config 已改为各自一份）",
      "\"/api/backup\", \"/api/plugins\"" in _server_exec
      and "站点级设置由站长管理" in _server_exec
      and "\"/api/config\", \"/api/backup\", \"/api/plugins\"" not in _server_exec)
check("config 按访客作用域（config.json 每位访客一份）",
      "def _config_path" in _server_exec
      and 'visitor_store.scope_path("config.json")' in _server_exec)
check("server 访客不能导出整站备份",
      "备份仅站长可用" in _server_exec)
_ui_src = open(os.path.join(AGENT, "static", "olivia-ui.js"),
               encoding="utf-8", errors="replace").read()
check("前端生成匿名访客 id 并随请求发 X-Olivia-Visitor",
      "VISITOR_KEY" in _ui_src and "X-Olivia-Visitor" in _ui_src
      and "visitorId()" in _ui_src)

# ----------------------------------------- 牌面正逆位 / 真实坐标 / 今日一牌稳定
# 1) index.html 曾把今日一牌容器写死 class="tcard is-rev"，图片永远旋转 180°，
#    于是「文字正位、图片逆位」。正逆位必须由 refreshDaily 按数据切换。
_idx_html = open(os.path.join(AGENT, "index.html"), encoding="utf-8").read()
check("今日一牌不写死逆位 class（正逆位按数据切换）",
      'class="tcard is-rev"' not in _idx_html and 'id="railTodayCard"' in _idx_html)
check("refreshDaily 按正逆位切换图片旋转",
      "railTodayCard" in _ui_src and "classList.toggle('is-rev', rev)" in _ui_src)
# 2) 抽牌舞台横置牌位 .rot 曾转 180°（正位横牌看起来逆位）；
#    应为 90° 横置，逆位叠加 180° → 270°。
_stage_css = open(os.path.join(AGENT, "static", "ui-stage.css"),
                  encoding="utf-8", errors="replace").read()
check("stage 横置/逆位旋转正确（90/180/270，无 180 误转）",
      "#stageGrid .slot.rot img{transform:rotate(90deg)}" in _stage_css
      and "#stageGrid .slot.rot.rev img{transform:rotate(270deg)}" in _stage_css)
check("抽牌牌桌横置牌位不在 img 上重复叠加 90°",
      ".slot2.rot .frame 已由 CSS 转 90°" in _ui_src
      and "imgRot = it.orientation === '逆位' ? 180 : 0" in _ui_src)
# 3) foldEmpty 曾把 LAYOUTS 真实坐标压扁（二选一 5×4 → 3×4）。
check("foldEmpty 保留 spreads.py 真实坐标（不折叠空行空列）",
      "function foldEmpty(l) {\n    return l;" in _ui_src)
# 4) 今日一牌按北京时间落库 + 浏览器当天缓存，退出重进不重抽不闪。
_mem_src = open(os.path.join(AGENT, "memory.py"), encoding="utf-8").read()
check("今日一牌按北京时间判日（UTC 服务器不会白天换牌）",
      "def _today_cn()" in _mem_src and "today = _today_cn()" in _mem_src)
check("今日一牌前端当天缓存（退出重进稳定同一张）",
      "function _dailyKey()" in _ui_src and "localStorage.getItem(key)" in _ui_src)

shutil.rmtree(_pending_tmp, ignore_errors=True)

print("\n" + "=" * 46)
print("白盒自查：%d 通过 / %d 失败" % (PASS, FAIL))
print("=" * 46)
sys.exit(1 if FAIL else 0)
