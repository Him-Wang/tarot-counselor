# 部署 Olivia 到子域名（不覆盖现有站点）

## 现状核查（2026-12-23）

| 项 | 实测结果 |
|---|---|
| 主域名 `xn--9iqu52d.site` | CNAME → `xn--9iqu52d.site.w.kunlunea.com` → 阿里云 OSS/CDN（`155.102.4.x`），**已有建站 SPA，保持不动** |
| 子域名 `olivia.xn--9iqu52d.site` | **NXDOMAIN**（尚未创建，无泛解析） |
| 当前开发机 | 私网 `172.22.x.x`，NAT 出口 `18.141.182.82`，无公网 IP |
| 隧道/反代/云凭据 | 均未配置 |

**结论**：主站不动，需新增一条子域名记录指向能运行 Python 的服务器（OSS 静态托管跑不了 Olivia 的 `/api/chat`）。

## 安全红线（不可绕过）

项目 README / `docs/DEMO.md` 明确要求：**绝不能把非演示模式直接暴露公网**。公网只能用只读演示模式：

- `OLIVIA_DEMO=1`：丢弃所有 API key、强制 `backend=offline`、关闭记忆/预言/神秘学/安全二次检查
- 写端点（`/api/config`、`/api/memory`、`/api/goals`、`/api/archive`、`/api/schedule`）返回 **403**
- 不写 `config.json` / `memory.db` / `extras.jsonl` / `pending_state.json` / PID 文件
- 每请求清空内存会话状态，访客不串味
- 后端只绑 `127.0.0.1:8765`，**必须置于 HTTPS 反向代理之后**

本机已实测通过（见文末「验证」）。

## DNS 配置（只需新增一条，不动主域名）

在域名控制台添加：

| 类型 | 主机记录 | 记录值 | 说明 |
|---|---|---|---|
| `A` | `olivia` | `<你的服务器公网 IP>` | 服务器方案（配 Caddy 自动 HTTPS） |
| 或 `CNAME` | `olivia` | `<隧道地址，如 xxx.trycloudflare.com>` | 隧道方案（HTTPS 由隧道提供方终止，无需 Caddy） |

主域名 `xn--9iqu52d.site` 的现有 CNAME 保持原样 → OSS 站点不受影响。

## 方案 A：子域名指到一台有 Python 的服务器（推荐）

1. 服务器（Linux，Python 3.9+，放行 80/443）上拉仓库：
   ```bash
   git clone https://github.com/Him-Wang/tarot-counselor.git
   cd tarot-counselor
   ```
2. 按上表把 `olivia.xn--9iqu52d.site` A 记录指到服务器 IP。
3. 启动后端（只绑回环，带隔离数据目录）：
   ```bash
   bash deploy/deploy-demo.sh
   ```
   或 `docker compose -f deploy/docker-compose.demo.yml up -d --build`（只读根文件系统）。
4. 配 HTTPS 反代（Caddy 自动申请 Let's Encrypt）：
   ```bash
   caddy run --config deploy/Caddyfile
   ```
5. 验证：
   ```bash
   curl -s https://olivia.xn--9iqu52d.site/api/config | python3 -c "import json,sys; print(json.load(sys.stdin)['demo'])"
   # 应输出 True
   ```

## 方案 B：子域名指到内网穿透（无需公网服务器）

1. 本机启动只读演示后端：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\deploy-demo.ps1
   ```
2. 起隧道：
   ```bash
   cloudflared tunnel --url http://127.0.0.1:8765
   ```
3. 把 `olivia.xn--9iqu52d.site` CNAME 到隧道分配的地址（Cloudflare 自带 HTTPS 证书，无需 Caddy）。
4. 适合临时演示；长期运行建议方案 A。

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
- `deploy/Caddyfile` 已含 HSTS、安全头、超时控制；`docker-compose.demo.yml` 已含 `read_only` + `no-new-privileges`；公网限速可加装 `caddy-ratelimit` 插件
- 详细安全边界见 [`docs/DEMO.md`](../docs/DEMO.md) 与 [`SECURITY.md`](../SECURITY.md)
