# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""test_context_budget.py — 整包请求字符预算：裁剪顺序、单条工具结果截断、
模型 400「input length」拒绝后的紧急瘦身重试（长会话不再硬失败）。"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT = os.path.normpath(os.path.join(HERE, "..", "agent"))
if AGENT not in sys.path:
    sys.path.insert(0, AGENT)

import server  # noqa: E402

passed = 0
failed = 0


def check(name, condition):
    global passed, failed
    if condition:
        passed += 1
        print("  ok   %s" % name)
    else:
        failed += 1
        print("  FAIL %s" % name)


def fake_provider(script):
    """script: list[call_index] -> 抛 RuntimeError 或 yield 事件序列。"""
    calls = []

    class _P(object):
        @staticmethod
        def stream_chat_events(m_list, cfg, tools=None):
            calls.append(len(m_list))
            script_fn = script[len(calls) - 1]
            return script_fn()

    server.provider = _P
    return calls


def test_fit_messages():
    # 未超预算 -> 原样返回（同一对象，零成本路径）
    msgs = [{"role": "system", "content": "S" * 100},
            {"role": "user", "content": "hi"}]
    check("未超预算原样返回", server._fit_messages(msgs, 60000) is msgs)

    # 超预算 -> 丢最旧的非 system 消息，system 与最新 user 保留
    msgs = [{"role": "system", "content": "S" * 100},
            {"role": "user", "content": "old " + "x" * 50000},
            {"role": "assistant", "content": "a" * 50000},
            {"role": "user", "content": "新问题"}]
    out = server._fit_messages(msgs, 60000)
    roles = [m["role"] for m in out]
    check("system 与最新 user 保留",
          roles[0] == "system" and roles[-1] == "user")
    check("最旧的非 system 消息被丢掉",
          "old " + "x" * 50000 not in json.dumps(out, ensure_ascii=False))
    check("裁剪后回到预算内", server._msgs_chars(out) <= 60000)

    # 只剩 system + user 仍超 -> 剥 system 尾部段落，首段不动
    msgs = [{"role": "system", "content": "人格首段\n\n---\n" + "附1\n\n---\n" + "附2" * 30000},
            {"role": "user", "content": "问题"}]
    out = server._fit_messages(msgs, 60000)
    check("system 首段保留", out[0]["content"].startswith("人格首段"))
    check("system 尾部段落被剥掉", "附2" not in out[0]["content"])

    # emergency -> 只留 system 首段 + 最新 user（尾部）
    msgs = [{"role": "system", "content": "人格\n\n---\n" + "junk" * 50000},
            {"role": "user", "content": "前" + "y" * 90000 + "尾问题"}]
    out = server._fit_messages(msgs, 60000, emergency=True)
    check("emergency 只留 system+user",
          len(out) == 2 and out[0]["role"] == "system" and out[1]["role"] == "user")
    check("emergency user 保留尾部", out[1]["content"].endswith("尾问题"))
    check("emergency system 只留首段", "junk" not in out[0]["content"])

    # system 首段本身超长 -> 硬截断
    msgs = [{"role": "system", "content": "人" * 200000},
            {"role": "user", "content": "问题"}]
    out = server._fit_messages(msgs, 60000, emergency=True)
    check("emergency system 超长硬截断",
          len(out[0]["content"]) <= 30000 + 40)


def test_tool_msg():
    big = server._tool_msg({"id": "c1"}, {"text": "z" * 20000}, 8000)
    check("超长工具结果截断",
          len(big["content"]) <= 8000 + 40 and big["tool_call_id"] == "c1")
    small = server._tool_msg({"id": "c2"}, {"ok": True}, 8000)
    check("短工具结果原样", json.loads(small["content"]) == {"ok": True})


def test_stream_with_shrink():
    # 首包 400「Range of input length」-> 紧急瘦身重试成功
    def first_call():
        # 真实 provider 是生成器函数：调用不抛错，第一次迭代才抛。
        raise RuntimeError("400 invalid_request_error: Range of input length "
                           "should be [1, 1048576]")
        yield  # 不可达：仅让本函数保持生成器身份（调用不抛、迭代抛）
    def second_call():
        for i in range(3):
            yield {"type": "token", "text": "t%d" % i}
        yield {"type": "done", "usage": {"in": 1, "out": 1, "total": 2}}
    calls = fake_provider([first_call, second_call])
    evs = list(server._stream_with_shrink(
        [{"role": "system", "content": "S" * 100000},
         {"role": "user", "content": "问题"}], {}, tools=None))
    check("400 后紧急瘦身重试拿到正文",
          [e["text"] for e in evs if e["type"] == "token"] == ["t0", "t1", "t2"])
    check("恰好调用两次（首包 + 瘦身重试）", len(calls) == 2)

    # 非超长错误 -> 直接抛出，不重试
    def bad_call():
        raise RuntimeError("401 invalid api key")
    fake_provider([bad_call])
    raised = False
    try:
        list(server._stream_with_shrink(
            [{"role": "system", "content": "S"}, {"role": "user", "content": "q"}],
            {}, tools=None))
    except RuntimeError:
        raised = True
    check("非超长错误直接抛出", raised)


if __name__ == "__main__":
    print("== 整包请求字符预算 ==")
    test_fit_messages()
    print("== 工具结果截断 ==")
    test_tool_msg()
    print("== 400 紧急瘦身重试 ==")
    test_stream_with_shrink()
    print("=" * 40)
    print("上下文预算：%d 通过 / %d 失败" % (passed, failed))
    sys.exit(1 if failed else 0)
