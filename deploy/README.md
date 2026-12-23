# 部署 Olivia 到 `https://xn--9iqu52d.site/`

## 现状核查（2026-12-23）

| 项 | 实测结果 |
|---|---|
| `xn--9iqu52d.site` DNS | CNAME → `xn--9iqu52d.site.w.kunlunea.com` → 阿里云 OSS/CDN（`155.102.4.x`） |
| 域名现有内容 | 另一个阿里云建站 SPA（`siteId: WS20261216002435000001`），响应头 `x-oss-*` / `Tengine` |
| 当前开发机 | 私网 `172.22.x.x`，NAT 出口 `18.141.182.82`，无公网 IP |
| 隧道/反代/CI 凭据 | 均未配置 |

**关键结论：阿里云 OSS 是静态文件托管，无法运行 Olivia 的 Python HTTP 服务**（`/api/chat`、抽牌、安全闸门都在 `agent/server.py`）。把仓库上传到 OSS 只会得到一堆无法执行的 `.py` 文件。要挂到这个域名，必须让域名指向一台能跑 Python 的服务器（或容器服务 / 隧道）。

## 安全红线（不可绕过）

项目 README / `docs/DEMO.md` 明确要求：**绝不能把非演示模式直接暴露公网**。公网只能用只读演示模式：

- `OLIVIA_DEMO=1`：丢弃所有 API key、强制 `backend=offline`、关闭记忆/预言/神秘学/安全二次检查
- 所有写端点（`/api/config`、`/api/memory`、`/api/goals`、`/api/archive`、`/api/schedule`）返回 **403**
- 不写 `config.json` / `memory.db` / `extras.jsonl` / `pending_state.json` / PID 文件
- 每个请求开头清空内存会话状态，访客之间不串味
- 只绑回环 `127.0.0.1:8765`，**必须置于 HTTPS 反向代理之后**

本机已实测通过（见下方「验证」）。

## 三条可行路径

### 路径 A：把域名改指到一台有 Python 的服务器（推荐）

1. 准备一台 Linux 服务器（Python 3.9+，放行 80/443，无需装 pip 依赖），把仓库放上去：
   ```bash
   git clone https://github.com/Him-Wang/tarot-counselor.git
   cd tarot-counselor
   ```
2. 在域名 DNS 控制台把 `xn--9iqu52d.site` 的 CNAME/A 记录**从 OSS 改指到该服务器 IP**（会覆盖现有 OSS 站点，需你确认）。
3. 二选一启动后端（只绑回环）：
   - `bash deploy/deploy-demo.sh`（Python 直跑，带隔离数据目录）
   - `docker compose -f deploy/docker-compose.demo.yml up -d --build`（只读根文件系统）
4. 配 HTTPS 反代（自动申请 Let's Encrypt 证书）：
   ```bash
   # 安装 Caddy 后
   caddy run --config deploy/Caddyfile
   ```
   或自行用 nginx（见 `docs/DEMO.md` 的 nginx 示例）。
5. 验证：`curl -s https://xn--9iqu52d.site/api/config | python -c "import json,sys; print(json.load(sys.stdin)['demo'])"` → `True`

### 路径 B：内网穿透临时公开（无需公网服务器）

1. 在本机启动只读演示后端：`powershell -NoProfile -ExecutionPolicy Bypass -File deploy\deploy-demo.ps1`
2. 用 Cloudflare Tunnel 等把 `127.0.0.1:8765` 暴露出去：
   ```bash
   cloudflared tunnel --url http://127.0.0.1:8765
   ```
3. 在域名 DNS 把 `xn--9iqu52d.site` CNAME 到隧道提供的地址（Cloudflare 自带 HTTPS 证书）。
4. 适合临时演示；长期运行建议路径 A。

### 路径 C：保留 OSS 上的现有站点，另开子域名

若不想覆盖 `xn--9iqu52d.site` 上现有的建站页面，可为 Olivia 单独添加子域名（如 `olivia.xn--9iqu52d.site`），解析到上述服务器/隧道，然后按路径 A/B 的第 3–5 步配置。

## 验证（本机已实测 `OLIVIA_DEMO=1`）

```
GET  /api/config        -> 200, demo=true, backend=offline, api_key=""
POST /api/chat (抽牌)    -> 200, 本地真随机发牌 + 默念引导（无模型调用）
POST /api/chat (对话)    -> 200, 明确标注【离线整理】不是 AI 解读
POST /api/chat 注入 key  -> 被 enforce 剥离，仍离线
POST /api/memory|goals|archive|config -> 403 只读拒绝
```

## 运维建议

- 反代超时 30–60s（演示只走本地离线整理，不等模型）
- 不记录请求正文的代理日志（问题文本本身就是用户数据）
- 每天或每次升级后重启进程，内存态归零
- 本目录 `Caddyfile` 已含 HSTS、安全头、超时控制；`docker-compose.demo.yml` 已含 `read_only` + `no-new-privileges`；公网限速可加装 `caddy-ratelimit` 插件
- 详细安全边界见 [`docs/DEMO.md`](../docs/DEMO.md) 与 [`SECURITY.md`](../SECURITY.md)
