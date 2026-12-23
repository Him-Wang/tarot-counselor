# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""Per-visitor data directories for a public Olivia (stdlib only).

公开部署时，不同访客的私人数据必须分开。前端在 localStorage 生成一个随机
visitor id（无需登录），每个请求带 `X-Olivia-Visitor: <id>`。服务端把它
映射到自己的数据目录：

    agent/data/visitors/<id>/{memory.db, goals.db, watchers.db, kb.db,
                              scheduler.db, extras.jsonl, pending_state.json,
                              archive/}

当前访客 id 存在 threading.local（ThreadingHTTPServer 每个连接一个线程），
所以并发的不同访客互不串数据。没有 visitor 头（站长本机直连/本地开发）时
返回 None，各模块回退到默认路径，行为完全不变。
"""

import os
import re
import threading

_LOCAL = threading.local()

# 只允许 URL 安全字符，长度 8-64——避免路径穿越和奇怪的键。
_VISITOR_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("OLIVIA_DATA_DIR") or os.path.join(BASE_DIR, "data")
VISITOR_ROOT = os.environ.get("OLIVIA_VISITOR_DIR") or os.path.join(DATA_DIR, "visitors")


def valid(vid):
    return bool(vid and _VISITOR_RE.match(str(vid)))


def set_visitor(vid):
    """设置当前线程的访客 id；空或非法 -> 回到站长/本地默认作用域。"""
    v = str(vid or "").strip()
    _LOCAL.vid = v if valid(v) else None


def current():
    return getattr(_LOCAL, "vid", None)


def clear():
    _LOCAL.vid = None


def visitor_dir(vid=None):
    """访客的数据目录（默认取当前线程）；没有访客时返回 None。"""
    v = vid or current()
    if not v:
        return None
    return os.path.join(VISITOR_ROOT, v)


def scope_path(name):
    """当前访客作用域下的文件路径（自动建目录）；不在访客作用域时返回 None。

    调用方写法：`path = visitor_store.scope_path("memory.db") or DB_PATH`
    """
    d = visitor_dir()
    if not d:
        return None
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return os.path.join(d, name)
