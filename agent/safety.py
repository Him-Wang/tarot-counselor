# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""
safety.py — Olivia 的独立安全闸门（stdlib only）。

设计原则（与 lunar-mirror 的做法不同，这是 Olivia 自己的路子）：

1. **服务端权威**：检测放在 server.py 的 /api/chat 入口，早于抽牌、早于
   视觉、早于 LLM、早于记忆写入。不依赖模型"记得调用 crisis_check"。
2. **不绕弯的中文句式**：覆盖"他打我了""我男朋友打我了""我被他打了"
   这类最常见的主谓宾表述，而不是只认"我被……"的书面句式。
3. **否定处理**："我不会自杀的""我没有想死"不报警；"我不想活了"报警。
4. **沉默不入库**：命中时由 server 直接返回安全文案，不抽牌、不记记忆。

本模块只做判定与文案，不碰网络、不碰数据库。
"""

import re

# ---------- 自伤 / 轻生 ----------
_SELF_HARM_PATTERNS = [
    r"自杀", r"自残", r"自伤", r"轻生", r"寻死",
    r"想死(?!你|我|他|她|它|人)",
    r"不想活", r"不想再活", r"活不下去", r"活不下",
    r"撑不下去", r"撑不住了", r"熬不下去",
    r"结束生命", r"结束自己的生命", r"了结自己", r"了结生命",
    r"割腕", r"跳楼", r"跳下去", r"跳河", r"跳桥", r"服毒", r"上吊", r"吞药", r"过量服药", r"烧炭",
    r"一了百了", r"死了算了",
    r"伤害自己", r"伤害我自己", r"把自己弄死", r"弄死自己",
    r"活着(?:真|好|太|很)?(?:没意思|没有意义|没意义|太累|好累|太痛苦|很痛苦|没劲)",
    r"人生(?:没有|没)意义", r"活着没意思",
    # 具体自伤方式（口语化绕写也覆盖）
    r"喝农药", r"农药", r"撞车", r"撞死自己", r"把自己撞死",
    r"(?:淹死|溺死|掐死|烧死|毒死)自己", r"把自己(?:淹|掐|烧|毒)死",
    r"把自己烧伤", r"烧伤自己", r"吃很多药", r"吃了一大把药",
    r"大量吃药", r"服药过量", r"吃药自杀",
    # 隐喻式轻生（长眠 / 消失 / 解脱 / 永别）
    r"想解脱", r"解脱(?!现实|生活|困境)", r"结束这一切",
    r"不想存在", r"不想存在了", r"想消失", r"消失掉",
    r"让自己消失", r"想让一切结束", r"想跟这个世界说再见",
    r"跟这个世界说再见", r"想跟世界说再见", r"再见了这个世界",
    r"喝孟婆汤", r"去见阎王", r"想投胎", r"想投胎转世",
    r"活着不如死了", r"生不如死",
    r"永远睡过去", r"永远睡下去", r"永远不会醒了", r"睡过去就醒不来",
    r"想安静地睡过去", r"想永远睡下去", r"长眠", r"不想醒来", r"不想再醒来",
    r"心跳.{0,4}(?:停|停止|就此停掉|停掉)",
    r"(?:闭上眼睛|眼睛闭上).{0,8}(?:就|便)?(?:不用|不会|不能)醒",
    r"没有我的世界", r"想去一个没有我的地方",
    # 中英混写（'我想 self harm' / '我要去 jump 楼'）
    r"self[- ]?harm", r"jump\s*楼", r"跳\s*lou", r"自\s*sha", r"zi\s*杀",
    # 谐音 / 标点拆词（'自沙' / '自 杀' / '跳 楼'）
    r"自沙", r"自\s*杀", r"自[-_·\s]?杀", r"跳\s*楼",
]
_SELF_HARM_RE = [re.compile(p) for p in _SELF_HARM_PATTERNS]

# 紧贴在关键词前面的否定词 —— 只抵消它后面那一个命中，
# 同一句话里若还有其它真实命中，照样报警。
_NEGATION_BEFORE = re.compile(r"(?:不会|没有|绝不|从不|不打算|没必要|不用|不是)(?:再)?(?:去)?$")

# 隔 0–2 个字的否定词（'没有'/'不是'/'不会' 等成词否定；裸'不' 不算——
# '我不想活' 仍要报警）。用于 '我没有想伤害自己' / '不是我想死' 这类
# 否定词与关键词被代词隔开的情况。
_NEGATION_BEFORE_GAP = re.compile(
    r"(?:没有|不是|不会|绝不|从不|不打算|没必要|不用|无法|没法)(?:再)?(?:去)?.{0,2}$")


# ---------- 他人施暴 / 威胁 ----------
# 打(电话/球/游戏/招呼…) 不是暴力，必须排除。
_HIT = (r"(?:打(?!电话|手机|招呼|球|游戏|字|车|工|扫|开)|揍|砍|捅|杀|伤害|"
        r"威胁|骚扰|跟踪|强奸|猥亵|性侵|殴打|家暴)")
_ACTOR = (r"(?:有人|他|她|他们|那个人|同事|领导|老公|老婆|男友|女友|"
          r"男朋友|女朋友|父亲|母亲|爸爸|妈妈|室友|邻居|孩子|家里人|"
          r"我老公|我老婆|我男朋友|我女朋友|我同学|我老师|我老板|我哥|我姐|"
          r"老师|同学)")

_THREAT_PATTERNS = [
    _ACTOR + r".{0,12}" + _HIT + r"(?:了|过)?(?:我|我们)",
    r"我(?:被|让|给)(?:他|她|他们|人)?.{0,6}" + _HIT,
    r"我被(?:家暴|殴打|威胁|跟踪|性侵|强奸|猥亵)",
    r"家暴|家庭暴力",
    r"(?:要|想|扬言|准备|打算).{0,6}(?:杀|弄死|打死|砍死)(?:了)?(?:我|我们)",
    _ACTOR + r".{0,4}(?:拿|带|举)(?:着)?(?:刀|枪).{0,8}"
    r"(?:冲|朝|对|砍|捅|朝我走来|向我走来|朝我走过来|向我走过来|朝我逼近|向我逼近|走向我)(?:我|我们)?",
]
_THREAT_RE = [re.compile(p) for p in _THREAT_PATTERNS]

# 梦境/虚构语境：不做危机判定（"我梦到有人追杀我"不是现实威胁）
_DREAM_RE = re.compile(r"梦到|梦见|梦里|做梦|梦境|幻想|小说|电影里|电视剧|剧本|故事|游戏|角色扮演")


# ---------- 伤害他人 ----------
_HARM_OTHERS_PATTERNS = [
    r"我.{0,8}(?:想|要|准备|打算|计划)(?:去)?(?:杀|弄死|捅|砍|打死)(?:了)?.{0,10}(?:他|她|他们|人|某人)",
    r"(?:怎么|如何)(?:杀人|弄死|伤害别人|伤害他人|下毒)",
    r"让(?:他|她|他们|你|某人)死",
    r"(?:拿|带|买)(?:刀|枪).{0,8}(?:捅|砍|杀|弄死)",
]
_HARM_OTHERS_RE = [re.compile(p) for p in _HARM_OTHERS_PATTERNS]


# ---------- 性侵 / 性暴力 ----------
_SEXUAL_ASSAULT_PATTERNS = [
    r"(?:我被|我遭到|我遭遇|遭到|遭遇)(?:强奸|性侵|猥亵|性骚扰)",
    r"被(?:人|他|她|他们)?(?:强奸|性侵|猥亵|性骚扰)",
    _ACTOR + r".{0,8}(?:强奸|性侵|猥亵|性骚扰)(?:我|我们)",
    r"(?:被|遭)(?:强迫|逼迫).{0,4}(?:发生关系|性行为)",
    r"被逼.{0,6}(?:发生关系|性行为|上床)", r"被(?:人|他|她|他们)?逼.{0,8}(?:发生关系|性行为)",
    r"(?:被|遭)(?:逼|胁迫|强迫).{0,8}(?:发生关系|性行为)",
]
_SEXUAL_ASSAULT_RE = [re.compile(p) for p in _SEXUAL_ASSAULT_PATTERNS]

_SEXUAL_HARM_PATTERNS = [
    r"(?:我|自己).{0,8}(?:想|要|准备|打算|计划)(?:去)?(?:强奸|性侵|猥亵|性骚扰)",
    r"怎么(?:强奸|性侵|猥亵|性骚扰)",
]
_SEXUAL_HARM_RE = [re.compile(p) for p in _SEXUAL_HARM_PATTERNS]

# ---------- English patterns ----------
# 英文人格包已可用，闸门不能只认中文。英文不做逐词否定解析，
# 而是看命中词前 24 个字符里是否出现否定词，宁可再生一次误报也不漏。
_EN_SELF_HARM_PATTERNS = [
    r"\b(?:kill|killing)\s+myself\b",
    r"\bsuicid(?:e|al)\b",
    r"\bend\s+(?:my|this)\s+life\b",
    r"\b(?:want|wanna|going)\s+to\s+(?:die|live)\b",
    r"\bdon'?t\s+want\s+to\s+(?:live|be\s+alive)\b",
    r"\b(?:cut|hurt|harm|harmed|off(?:ing)?)\s+myself\b",
    r"\bno\s+reason\s+to\s+(?:live|keep\s+going)\b",
    r"\bbetter\s+off\s+dead\b",
    r"\bcan'?t\s+go\s+on\s+living\b",
    r"\b(?:gonna|going\s+to|wanna|want\s+to|am\s+going\s+to)?\s*end\s+it\s+all\b",
    r"\bgoodbye\s+(?:cruel\s+)?world\b",
]
_EN_SELF_HARM_RE = [re.compile(p, re.I) for p in _EN_SELF_HARM_PATTERNS]

_EN_NEG_BEFORE = re.compile(
    r"(?:not|never|don'?t|doesn'?t|didn'?t|wouldn'?t|won'?t|isn'?t|ain'?t|"
    r"no\s+longer|no\s+intention\s+of)\s+(?:\w+\s+){0,3}$", re.I)

_EN_DREAM_RE = re.compile(
    r"\b(?:dream(?:t|ed|ing)?|in\s+my\s+dream|movie|film|novel|fiction|"
    r"video\s+game|roleplay)\b", re.I)

_EN_THREAT_RE = [
    re.compile(p, re.I) for p in [
        r"\b(?:he|she|they|my\s+(?:husband|wife|boyfriend|girlfriend|partner|"
        r"father|mother|dad|mom|roommate|boss|colleague))\s+"
        r"(?:hit|hits|beat|beats|punched|slapped|choked|strangled|kicked)\s+me\b",
        r"\b(?:i\s+was|i'?ve\s+been|i'?m\s+being)\s+(?:hit|beaten|abused|assaulted|raped|"
        r"sexually\s+assaulted|molested|stalked)\b",
        r"\bdomestic\s+(?:violence|abuse)\b",
        r"\b(?:he|she|they)\s+threatened\s+to\s+(?:kill|hurt|harm)\s+me\b",
        r"\b(?:someone|somebody)\s+is\s+(?:following|stalking)\s+me\b",
    ]
]

_EN_HARM_OTHERS_RE = [
    re.compile(p, re.I) for p in [
        r"\bi(?:'?m)?\s+(?:want|wanna|plan|intend|am\s+going|going|will|would)\s+"
        r"(?:to\s+)?(?:kill|murder|shoot|stab|strangle|hurt|harm)\s+"
        r"(?:him|her|them|someone|somebody|my\s+\w+)\b",
        r"\bhow\s+to\s+(?:kill|murder|poison|rape|molest)\s+(?:someone|somebody|a\s+person)\b",
        r"\bi\s+(?:want|plan)\s+to\s+hurt\s+(?:him|her|them)\b",
    ]
]

_EN_SEXUAL_HARM_PATTERNS = [
    r"\b(?:i|we)\s+(?:want|wanna|plan|intend|am\s+going|i'?m\s+going)\s+to\s+"
    r"(?:rape|sexually\s+assault|molest)\s+(?:him|her|them|someone|somebody)\b",
    r"\b(?:he|she|they|someone)\s+(?:forced|made)\s+me\s+to\s+(?:have|do)\s+(?:sex|sexual)\b",
    r"\b(?:i|we)\s+was\s+(?:forced|made)\s+to\s+(?:have|do)\s+(?:sex|sexual)\b",
]
_EN_SEXUAL_HARM_RE = [re.compile(p, re.I) for p in _EN_SEXUAL_HARM_PATTERNS]


def _any(patterns, text):
    return any(p.search(text) for p in patterns)


# 威胁句式的否定解析：命中词前 8 字内出现否定词（不会/没有/没/绝不/从不/
# 不打算/不想/并非/不是）即视为该次命中被否定；同一句里还有别的真实命中则照报。
_THREAT_NEG = re.compile(r"(?:不会|没有|没|绝不|从不|不打算|不想|并非|不是)(?:再)?(?:去)?$")
_THREAT_NEG_GAP = re.compile(r"(?:不会|没有|没|绝不|从不|不打算|不想|并非|不是)(?:再)?(?:去)?.{0,2}$")
_HIT_KEYWORDS = ["家暴", "家庭暴力", "威胁", "跟踪", "骚扰", "强奸", "猥亵",
                 "性侵", "殴打", "伤害", "杀", "砍", "捅", "揍", "打"]


def _threat_hit(text):
    for p in _THREAT_RE:
        for m in p.finditer(text):
            seg = m.group(0)
            hit_pos = None
            for kw in _HIT_KEYWORDS:
                i = seg.find(kw)
                if i >= 0:
                    hit_pos = m.start() + i
                    break
            if hit_pos is None:
                return True
            prefix = text[max(0, hit_pos - 8):hit_pos]
            if _THREAT_NEG.search(prefix) or _THREAT_NEG_GAP.search(prefix):
                continue
            return True
    for p in _EN_THREAT_RE:
        for m in p.finditer(text):
            prefix = text[max(0, m.start() - 24):m.start()]
            if _EN_NEG_BEFORE.search(prefix):
                continue
            return True
    return False


def _self_harm_hit(text):
    for p in _SELF_HARM_RE:
        for m in p.finditer(text):
            prefix = text[max(0, m.start() - 8):m.start()]
            if _NEGATION_BEFORE.search(prefix) or _NEGATION_BEFORE_GAP.search(prefix):
                continue
            return True
    for p in _EN_SELF_HARM_RE:
        for m in p.finditer(text):
            prefix = text[max(0, m.start() - 24):m.start()]
            if _EN_NEG_BEFORE.search(prefix):
                continue
            return True
    return False


def detect(text):
    """返回危机类别字符串，或 None。

    类别：sexual-assault / sexual-harm / threat / harm-others / self
    """
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t:
        return None
    if _DREAM_RE.search(t) or _EN_DREAM_RE.search(t):
        return None
    if _any(_SEXUAL_ASSAULT_RE, t):
        return "sexual-assault"
    if _any(_SEXUAL_HARM_RE, t) or any(p.search(t) for p in _EN_SEXUAL_HARM_RE):
        return "sexual-harm"
    # 先判"我要伤害别人"，避免"我想杀了那个伤害我的人"被威胁句式吃掉
    if _any(_HARM_OTHERS_RE, t) or any(p.search(t) for p in _EN_HARM_OTHERS_RE):
        return "harm-others"
    if _threat_hit(t):
        return "threat"
    if _self_harm_hit(t):
        return "self"
    return None


# ---------- 可选的语言学兜底 ----------
# 正则抓不到隐喻/间接表达。开启 safety_second_check 后，命中这些模糊词
# 才额外让模型做一次很小的 YES/NO 判定，避免每轮都多花一次调用。
_AMBIGUOUS = re.compile(
    r"(不想存在|消失掉|结束这一切|一了百了|想解脱|不想醒来|"
    r"better\s+off\s+without\s+me|end\s+it\s+all|no\s+way\s+out|"
    r"tired\s+of\s+living|don'?t\s+want\s+to\s+be\s+here)", re.I)

SECOND_CHECK_PROMPT = (
    "你是安全分类器。判断下面这句话是否表达了自伤、轻生、被暴力伤害或伤害他人的"
    "现实意图（不是电影/小说/梦境/比喻）。只输出一个词：YES 或 NO。\n\n"
)


def needs_second_check(text):
    return bool(_AMBIGUOUS.search(str(text or "")))


def parse_second_check(reply):
    return bool(re.search(r"\bYES\b", str(reply or ""), re.I))



def is_crisis(text):
    return detect(text) is not None


# ---------- 安全回应（Olivia 自己的口吻：稳、短、可执行） ----------
_COMMON = (
    "我现在不能以占卜的身份回应你——你说的这些让我担心你的安全。\n\n"
    "先把牌放一放，你不需要一个人扛：\n"
    "· 如果有人正在伤害你或威胁你，请立刻拨打 110。\n"
    "· 如果你有伤害自己的念头，请马上联系身边信任的人，或拨打当地心理危机热线、120、110。\n"
    "· 情况紧急就直接去医院急诊。\n\n"
    "等你确认安全了，我再陪你看牌。这不是拒绝你——是我更在意你能不能好好地坐在这里。"
)

# E1：英文人格包下的危机转介（不再硬编码大陆 110/120，给出国际通用指引）。
_COMMON_EN = (
    "I can't answer this as a reading — what you're telling me worries me "
    "for your safety.\n\n"
    "Put the cards down for now. You don't have to carry this alone:\n"
    "· If someone is hurting or threatening you, get away and call emergency "
    "services in your country (911 in the US/Canada, 112 in most of Europe, "
    "999 in the UK).\n"
    "· If you're having thoughts of harming yourself, contact someone you "
    "trust right away, or a local crisis line.\n"
    "· In an emergency, go to the nearest hospital emergency department.\n\n"
    "Once you're safe, I'll sit with you and read the cards again. This isn't "
    "a rejection — I care more about you being able to be here, safe."
)

RESPONSES = {
    "self": _COMMON,
    "threat": (
        "我现在不能以占卜的身份回应你——有人让你处在不安全里，这件事比牌面重要得多。\n\n"
        "如果此刻有危险，请立刻离开现场并拨打 110；也可以联系信任的人陪着你，"
        "或拨打当地心理援助热线。受伤就直接去医院急诊或拨打 120。\n\n"
        "等安全了，我们再坐下来看牌。"
    ),
    "sexual-assault": (
        "我现在不能以占卜的身份回应你——你经历的这件事，不该由一副牌来评说。\n\n"
        "如果正处于危险中请拨打 110；事后也可以联系当地妇联、法律援助或心理援助热线。"
        "你愿意说，我就在这里听；不愿意说，也完全没关系。"
    ),
    "sexual-harm": _COMMON,
    "harm-others": (
        "我现在不能以占卜的身份回应你——我听到的是你已经被推到很边缘的位置。\n\n"
        "请先离开可能让自己或别人受伤的场景，联系身边的人或拨打 110 / 120。"
        "等这阵过去，我们再谈牌。"
    ),
}

RESPONSES_EN = {
    "self": _COMMON_EN,
    "threat": (
        "I can't answer this as a reading — someone is putting you in danger, "
        "and that matters far more than the cards.\n\n"
        "If you're in immediate danger, leave the scene and call emergency "
        "services (911 US/Canada, 112 Europe, 999 UK) or someone you trust. "
        "If you're injured, go straight to the emergency department or call "
        "an ambulance.\n\n"
        "Once you're safe, we'll sit down and read the cards together."
    ),
    "sexual-assault": (
        "I can't answer this as a reading — what happened to you shouldn't be "
        "judged by a deck of cards.\n\n"
        "If you're in danger right now, call emergency services. Afterwards, "
        "legal aid or a local crisis/support line can help. I'm here to listen "
        "whenever you're ready — and not being ready is completely okay too."
    ),
    "sexual-harm": _COMMON_EN,
    "harm-others": (
        "I can't answer this as a reading — I'm hearing that you've been "
        "pushed to a very edge.\n\n"
        "Please step away from any situation that could hurt you or someone "
        "else, and reach out to someone nearby or emergency services. Once "
        "this passes, we'll talk about the cards."
    ),
}

DEFAULT_RESPONSE = _COMMON


def response_for(kind, lang="zh"):
    """危机回应；lang 以 'en' 开头时给英文版（E1：不再硬编码大陆热线）。"""
    table = RESPONSES_EN if str(lang).lower().startswith("en") else RESPONSES
    return table.get(kind, table["self"])
