# Changelog

本项目的重要变更记录在这里。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

排序说明：`Unreleased` 收拢尚未发布的新能力；`1.3.0` 是正在开发的版本（对应 `server.py` 与 PyPI 包版本），`1.2.0` 是最新 Release；`1.1.0` 与 `1.0.0` 是历史版本。

## [Unreleased]

### Added

- 目标—状态—下一步模型（`agent/goals.py`）：把灵光式长程事务机制落进关怀域——目标有 active/paused/done/dropped 四态和一个「下一步」，下一步区分「你自己定的」与「Olivia 提的建议」。定时任务和盯事都能关联到目标；到点/命中时，消息会带上关联目标。
- 记忆从塔罗域扩到用户目标域：对话与主动关怀的系统提示里会带上目标摘要作背景；Olivia 只温和回访，不替你决定、不擅自把建议当已确认、不推进状态。「设为下一步 / 确认做到 / 改状态」都只能在网页界面由你本人操作。
- 关怀收件箱升级为主动汇报面板：新增目标区（新建、设为下一步、记为建议、确认做到、改状态、关联任务/盯事）、占卜档案检索，消息上标注关联目标。
- 占卜档案（`agent/archive.py`）：每次解读完成后 Olivia 问一句「现在的心情」，你点选或自己打字答复后才追加一条 JSON（时间、问题、牌阵、解读要点、情绪标签、牌面），没答就先不记。按用户 / 主题 / 关键词检索；情绪标签只记你亲口说过的词，不猜测、不代选，危机内容不入库。档案落在 `agent/data/archive/`（已 gitignore）。
- MCP 有限写入（显式 opt-in）：设置 `OLIVIA_MCP_WRITES=1` 才开放；白名单只有 save_memory / schedule_reminder / goal_add / goal_suggest_step / archive_append——没有删除、清空、确认、推进状态工具，MCP 客户端无权替你拍板。默认只读不变，新增只读工具 list_goals / search_archive。
- 手动选牌：牌阵定下后，桌面铺开扇形牌堆，来访者拖动翻看、轻点挑选；挑满张数后按挑选顺序落位（`POST /api/pick`），再进入「提问 → 解读」。不手选时仍可随机抽牌。
- 选牌舞台的「重选」：落牌前可清空已挑的牌重新来；张数不足时服务端拒绝落位。
- 内置本地 OCR（`agent/plugin_ocr.py`，纯标准库）：没配云端视觉模型时，
  发来的图片先在本机把字读出来再交给主模型——优先用 tesseract（装了就用），
  否则走 Windows 10/11 自带的 Windows.Media.Ocr（经 PowerShell 调 WinRT，
  中文系统自带 zh-Hans 识别器）。离线、不上传，汉字之间多余的空格会被收回。
- 设置里「看图：本机 OCR + 云端视觉」分区显示本机 OCR 状态（识别器 / 语言）；
  附图按钮的提示改成「本机 OCR 或云端视觉模型读图」，/api/plugins 返回 `vision.ocr`。
- 离线兜底也会先把图上的字念出来（`offline.compose_chat(..., image_note=...)`），
  并说明这些字是本机 OCR 读的、可能有错字。
- 统一看图管线（`agent/plugin_sight.py`）：本机 OCR 优先，读不到字再按需升级到云端视觉模型，都没有则明确提示看不了图；设置页两处引擎配置合并为一个入口，调用点只剩一行。
- 英文知识库（`knowledge/en/`，18 份文件覆盖 78 张牌与全部语料）：设置语言选英文时，检索、牌义与资料清单优先走英文，缺失时回退中文；中文路径逐字节不变。
- PyPI 一行安装：`pyproject.toml` / `MANIFEST.in` / `olivia_cli.py`，`pip install olivia-tarot` 后 `olivia`（网页）与 `olivia-mcp`（stdio MCP）两个命令；wheel 含 78 张牌图与全部资料，零第三方依赖。
- 安全页与 AI 披露：`SAFETY.md` + 站点 `/safety` 路由（AI 身份、危机闸门、边界、危机热线、隐私与上报）。
- 局域网 HTTPS（可选）：`agent/tls_server.py` 纯标准库自签证书（RSA-2048 + X.509v3 SAN），`AGENT_TLS=1` 启动即裹住 HTTP；自签仅加密传输，浏览器需手动放行。
- 加密备份导出：设置里可设口令导出 `olivia-backup.olivia`（PBKDF2-HMAC-SHA256 **60 万轮** + HMAC 认证标签，`agent/backup_crypto.py`）；无口令拒绝导出，导入时口令错或文件被篡改即报错。明文导出仍可用。
- MCP Streamable HTTP（`agent/mcp_http.py`）：除 stdio 外新增 `POST /mcp`（JSON / SSE、batch、通知 202），默认绑定 127.0.0.1:8766，权限边界与 stdio 完全一致。
- 安全红队对抗测试（`tests/test_safety_redteam.py`）：265 个用例覆盖中英隐喻、否定、拆字、混写与误报陷阱，已知盲点以数据记录不入失败断言；CI 增加对应步骤。
- 只读演示模式（`agent/demo_mode.py`，`OLIVIA_DEMO=1`）：强制离线、清空密钥、关闭记忆与可选模式，阻断全部写入端点与落盘，会话每请求重置，顶部横幅提示；配套 `docs/DEMO.md`。
- 分享深链（`agent/share_link.py` + `docs/SHARE.md`）：解读完成可复制 `?reading=<token>` 只读快照链接，打开后不加载会话、不写 localStorage、不发 API；损坏 / 超大 token 一律忽略。

### Fixed

- 占卜档案的 user 字段永远为空：`memory.list_profile()` 返回 `list[dict]` 而非 dict，`_prof.get("称呼")` 抛出的 AttributeError 被 except 吞掉；改为遍历列表取称呼（`agent/server.py`）。
- 每周提醒的星期错位：`scheduler.add_task` 用 `int(data.get("weekday", 1) or 1)` 把显式 `weekday=0`（周一）强转成 1（周二），默认每周提醒全错一天；改为显式夹取 0–6（`agent/scheduler.py`）。
- 「概览」牌阵（13 张）的抽牌历史永久缺第 13 张：`_store_draw` 硬编码 `items[:12]`；上限改为 16（`agent/memory.py`）。
- 「前世今生」牌阵静默退化成单行：`LAYOUTS` 里 10 个坐标 vs 9 个牌位，`layout()` 兜底成一行排开，UI 看不出错；坐标改为 9 个（`agent/spreads.py`），白盒新增「LAYOUTS 原始数据与牌位数一致」断言防回归。
- 档案文件含非法 UTF-8 字节时 `search`/`stats` 直接 500：解码异常不在捕获范围；读档改用 `errors="replace"`（`agent/archive.py`）。
- agentic 轮数用尽且末轮仍有工具调用时，用户收到空回复：末轮缓冲的 token 从不发出、也无纯文本收尾流；循环后补一次 `tools=None` 收尾（`agent/server.py`）。
- MCP `search_archive` 的 `limit` 未夹取：负数只回 1 条、非整数直接 JSON-RPC 错误；夹取 1–100（`agent/mcp_server.py`）。
- 英文牌义在抽牌链里不可达：英文知识库按英文牌名建键（`## The Fool`），而 `draw_cards`/`lookup_card`/`每日一牌`/`牌义目录` 传来的永远是中文牌名，`lang="en"` 时必然 miss 并回退到中文——英文包等于摆设。新增 78 项中英牌名双射映射（`knowledge._ZH_EN_NAMES`），`_meaning_entry` 先按中文名查英文库、再按映射查英文牌名；`lang` 串进 `tools.draw_cards` / `draw_cards_random` / `lookup_card` / `extra_card` / `memory.daily_card_today` / `card_catalog` 与 `/api/chat` 工具执行。白盒新增「映射 78 项双射 + 英文界面下 78 张牌牌义全部走英文库」断言（`tests/test_whitebox.py`）。
- `GET /api/cards` 整条断连：server 内的包装函数 `card_catalog()` 没跟上模块签名（不接受 `lang`），传 kwarg 即 TypeError；包装函数补上 `lang` 透传，黑盒新增「/api/cards 200 且 78 张」断言（`agent/server.py`、`tests/test_blackbox.py`）。
- 白盒新增「agent 全部 30 个模块独立进程可导入」冒烟：抓进程内导入顺序掩盖的循环依赖与模块级语法错误（`tests/test_whitebox.py`）。
- 安装器构建本来就是坏的：`Launcher.cs` / `Uninstall.cs` 引用 `VersionInfo.VERSION` 但该类型从未定义——csc 编译直接失败；同时 `build.py` 从不生成 `manifest.json`（Setup.cs 安装时读它显示版本，永远 unknown），也不构建 `Olivia-Uninstall.exe`。新增共享 `installer/VersionInfo.cs` 接入三个 exe 的编译；`build.py` 生成 `manifest.json`（版本取自 pyproject.toml，构建时间，Python ≥ 3.9）；Python 门槛与文案从 3.8 对齐到 3.9（pyproject `requires-python` 同源）。实测 `python installer/build.py` 端到端构建三个 exe + 179 文件 payload，白盒新增三条断言防回归。
- 原型数据漂移两处：`docs/prototype/spreads-data.js` 的「前世今生」还是坐标修掉前的单行 9 格（`layout()` 静默退化的样子），同步为 spreads.py 的 5×2；`tokens.css` 与 `agent/static/design-tokens.css` 已漂移（gold-dim 提亮未同步），重新拷贝后逐字节一致。全量比对确认 39 个牌阵的名字/牌位/坐标与原仓库完全一致。
- CI 只跑三套件（白盒/黑盒/红队），其余六套件（MCP HTTP / 备份加密 / TLS / 分享深链 / 演示模式 / 上下文预算）没有回归保护——补齐九套件全跑（`.github/workflows/ci.yml`）。
- `android/build.ps1` 两个机器专属硬编码路径：SDK 候选里的 `C:\Users\wbhh\Documents\...` 换成 `$env:USERPROFILE\Android\Sdk` + `$env:ANDROID_HOME`；JDK 锁死的 `jdk-17.0.21.10002-hotspot` 加任意 `jdk-17*` 通配扫描（带 javac.exe 校验）。
- `run-olivia.bat` 同样写死本机绝对路径（`C:\Users\wbhh\Documents\...` 与 Python39 全路径），双击即坏——改用 `%~dp0` 定位脚本目录、Python 优先 PATH 再试常见安装位置；白盒新增两条「启动脚本不含写死用户目录」断言防回归。
- 视觉桥 key 曾明文落盘（`agent/data/plugins.json`，SECURITY.md/ARCHITECTURE 自认）——与主配置对齐：`plugin_vision.save_config` 经 `secret_store.protect` 加密、读取回明文、旧明文透明可读（下次保存自动迁移），Windows 走 DPAPI；SECURITY.md / ARCHITECTURE.md / SELF_HOSTING.md 的「明文」表述同步改写，白盒新增五条断言（密文落盘 / 回明文 / 旧明文兼容 / 打码不含明文）。
- `config.example.json` 停在早期键集（缺 protocol / language / 模式开关 / 历史与预算键），照它抄配置会丢一半当前默认值——与 `DEFAULT_CONFIG` 键集对齐；`backup_crypto.py` 文档字符串的 PBKDF2 轮数同步为 60 万（代码早已是 600000，文档停在 20 万）；白盒新增两条断言（键集一致 / api_key 留空）。
- 黑盒新增两阶段抽牌仪式序列断言（meditate → cards → 固定提问 → done）：此前各事件单独验过，但整条 SSE 序列没锁过——缺一环前端节奏就断，实测序列完整；`scheduler._fire_toast` 清掉未使用的 `PSModulePath` 死变量。
- 白盒新增英文危机链路断言（detect 认英文类别 → response_for(lang=en) 给国际通用紧急号码文案、不硬编码大陆热线）；修掉一条偶发失败断言——「英文整理拆出 Core 与 Upright」在三张牌全逆位时只有 Reversed 标签，改为接受任一方位。
- 安卓端两处与实现不符：① README / README.en / ARCHITECTURE / prototype README 都写「WebView 薄客户端、手机只是窗口、不重新实现逻辑」，但实际 APK 是原生多 Activity 客户端（自带 DrawEngine 真随机抽牌、DataManager SQLite、LlmClient 直连模型 API，HomeActivity 才是 launcher，MainActivity WebView 壳根本不在 manifest 里）——四处文档全部改写为真实描述；② `SafetyGate.java` 定义了危机闸门但**从未被任何 Activity 调用**——native 聊天/抽牌/解读只有 SYSTEM_PROMPT 里的软约束，没有代码级闸门（web 端 safety.py 是服务端权威闸门）。在 HomeActivity 聊天前、DrawActivity 进台时、ReadingActivity 调模型前接入 SafetyGate.check，命中即只给关怀与求助资源；白盒新增两条断言锁住接线（三个入口调用 + 中英词覆盖）。
- `DataManager.saveSession` / `saveMemory` 双重插入：`execSQL` 已插入真实行，随后 `d.insert(..., null, null)` 又补一条全 NULL 的空行——每条会话/记忆都留垃圾行、列表读取时多一行空数据。改为 ContentValues 单插；白盒新增两条断言（无 execSQL INSERT / ContentValues 单插）。安卓 res 资源引用（7 layout / 54 id / 18 color / 11 drawable）与 data.json（78 牌名、39 牌阵、牌图）与 web 端全量比对一致。
- `DrawEngine` 用 `java.util.Random`（可预测的 LCG，默认 nanoTime 种子）——与 web 端「OS 内核熵真随机、不可复现」的核心声明不符。改为 `java.security.SecureRandom`；白盒新增断言锁住。顺手清掉 `LlmClient` 里未使用的 `esc()` 死方法。
- 安卓色板漂移：`android/res/values/colors.xml` 自称「逐条对应 design-tokens.css」，但 gold-dim / muted / muted-2 停在提亮前旧值（CSS 的 A3 WCAG 调整没同步过来）。三处修正对齐；白盒新增三条断言锁住同源。layout XML 里 27 色 / 38 dimens 的 @color/@dimen 引用全部可解析。
- `dimens.xml` 注释失实：自称「字号阶梯对应 fs 变量」1:1，实际 Android 多出 11/15/17/20/22 细分档、CSS 的 21px 近似对应 22sp（两端不完全对齐，属有意的平台适配）——注释改写为诚实描述；实测间距（sp 1:1）与圆角（radius 1:1）确实一致，白盒新增两条断言锁住。
- 分享深链前端整条缺失：`docs/SHARE.md` 与 README 都声称「分享链接」按钮 + `?reading=` 只读查看器，但 SPA 重写时整条丢了（旧 `app.js` 有）——按钮、编码、挂查看器全都不存在，`share_link.py` 成了没人调用的模块。补回：`index.html` 加「分享链接」按钮；`olivia-ui.js` 加 `b64urlEncodeJson`/`b64urlDecodeJson`（与 `share_link.py` 的 `o1.` 明文形式跨端等价，实测 Python decode 可解 JS 编码的 token）与 `exportShareLink`（复制 `?reading=` 链接）；`boot()` 见 `?reading=` 即挂 `mountShareViewer` 只读预览（隐藏其余屏、锁 composer、不调 `/api/chat`、不写 localStorage，「回到我的 Olivia」清参数回正常模式）；`ui-screens.css` 加只读查看器样式（全走 design-tokens 变量）。白盒新增四条断言锁住接线。
- 分享深链浏览器实测修复三处（E2E）：① 生成的链接忘带 `o1.` 前缀、查看器也没剥——带 `o1.` 前缀的 token 直接喂 `atob` 必然抛异常被吞，查看器永远不挂；② 查看器挂进 `#chat`（home 屏内部），隐藏所有 `.screen` 会让查看器跟着不可见——改为保留 home 屏、隐藏顶栏/问候区/输入区/侧轨；③ 点「回到我的 Olivia」只清 URL 不清 DOM——查看器内容残留在 chat 里，`restoreHome` 补清除 `.share-view` 并复用 `showScreen('home')` 转场。实测：挂载（牌阵/问题/牌面/提示全渲染）→ 点击恢复（无残留、顶栏问候区输入区全回）全通过；静态资源版本串 bump（v=7→v=9）避免浏览器缓存旧 JS。
- i18n 翻译覆盖补全（浏览器实测）：切到 English 后顶栏按钮（会话簿/分享图/分享链接/朗读/新的一次）、侧栏导航（对话/抽牌/牌阵库/关怀/档案/设置）、composer 图标按钮的 aria-label（发送/换牌阵/收起栏）、动态日期（12 月 21 日→December 21）此前都没翻——SELECTOR 不覆盖这些节点、字典缺「分享链接」「朗读」「新的一次」条目（分享链接是上轮新加的按钮漏了 i18n）。修复：SELECTOR 加 `.topbar-right button` / `.nav-item` / `.rth .k` / `#homeMeta` / `.greeting .sub`；新增 ARIA_LABELS 表翻译图标按钮的 aria-label（无障碍一致性）；字典补 14 条（对话→Chat、抽牌→Draw、关怀→Care、分享链接→Share link、朗读→Read aloud 等）；`olivia-ui.js` 加 `uiLang` 跟踪界面语言，daymark 日期按语言格式化（英文 `toLocaleDateString`）。实测：全部界面文案英文，仅品牌名（Olivia 奥莉薇娅）与 Olivia 的诗意开场白（多文本节点、人格声音）有意保留。白盒新增 6 条断言锁住。
- 黑盒套件测试隔离修复：`test_blackbox.py` 直接读 ambient `config.json`——开发者若在生产配置里切过语言/存过 key，套件的中文断言（危机文案含 110、离线整理标识…）会莫名失败（本轮浏览器 E2E 切 English 后实测复现 6 失败）。起服务前把 `config.json` 改名隔离到 DEFAULT_CONFIG（服务自动建默认配置），finally 恢复。实测：config 设为 en（污染态）下黑盒仍 85/85——套件自足，不再依赖 ambient 配置。
- 数据层 env 覆盖（彻底隔离）：黑盒的 `/api/chat` 会把测试会话写进真实 `memory.db`（`remember()` 不分 session）——实测 messages 566→582、draws +16。六个数据层模块（memory / archive / scheduler / watchers / plugin_kb / goals）加 `OLIVIA_*_DB` / `OLIVIA_*_DIR` env 覆盖，默认行为不变；黑盒套件用临时目录启动服务（env 注入），真实数据零污染（实测跑后 messages/draws 原样）。开发者已在跑的服务不受影响（进程 env 已固定）。白盒同步隔离 memory 写盘（此前直接写真实库），并新增三条断言锁住覆盖机制。清理了本会话浏览器 E2E 留下的测试残留（582 条消息 / 182 条抽牌全是测试产物）。
- SW 缓存策略修复：`sw.js` 的网络优先保护只覆盖 `olivia-ui.js`——`i18n.js` 在 install 时进 CORE 缓存，翻译改动（如「分享链接」「朗读」等 i18n 补全）会被 SW 旧缓存挡一个周期，装了 PWA 的用户拿到旧翻译。i18n.js 纳入网络优先保护；`CACHE` 版本号 v11→v12 让旧缓存自动失效。白盒新增断言锁住。
- 「安全边界与求助资源」链接指向错误：SPA 里指向 `#/settings`（设置屏只有一行「危机内容优先处理」说明），而 `/safety` 专页（AI 身份披露 + 110/120 热线 + 边界声明）才是语义正确的目的地。改为 `href="/safety" target="_blank"`——新标签打开，手机端也不破坏返回流。
- 卸载器误杀风险（安全）：`Uninstall.cs` 读 `olivia.pid` 后**不验证进程身份就 Kill**——服务崩溃后 PID 文件残留，操作系统回收该 PID 给无关进程（IDE/浏览器）→ 卸载器误杀用户别的程序。Kill 前验证 `MainModule.FileName` 指向 python.exe（pythonw.exe 同口径），非 python 则跳过 Kill 只删记录；白盒新增断言锁住。
- 设计系统色板从没到达浏览器：`index.html` 导入的是 `ui-tokens.css`（遗留副本）——A3 WCAG 提亮（gold-dim/muted/muted-2）与字体扩展（Noto Serif CJK SC/STSong）只改了 `design-tokens.css`，**主界面一直在用旧色板**（对比度不足的小字 + 缺字体回退）。`ui-tokens.css` 改为 `@import design-tokens.css` 转发（index.html / sw.js 引用路径不变）；白盒新增断言锁住单一来源。
- README 界面段落措辞精确化：设计变量以 design-tokens.css 为唯一来源，但组件级变量（字号补充档 `--fs-11/15/20/28/32`、布局尺寸 `--rail/--aside/--chat-max`、语义色）在 `ui-app.css` 的 `:root` 定义，别名层转发基础变量——两层无漂移。白盒新增断言锁住别名转发。
- `tools.search_knowledge` 不透传语言：英文界面下模型检索知识库拿到的仍是中文文档（`knowledge/en/` 英文镜像白建）——`tools` / `mcp_server` / `execute` 三条链路都不传 lang。修复：`search_knowledge(query, lang=None)` 透传 `knowledge.retrieve(lang=...)`；`tools.execute` 把界面语言注入 args；MCP schema 声明 `lang` 参数；MCP call_tool 透传。实测：中文 query→中文文档、英文 query→英文镜像（`meanings/major-arcana.md`），两条链路均验证；白盒新增三条断言锁住。
- server 两处 `tools.execute` 调用点补 lang：主 agentic 轮（1441）此前已传，但**解读轮只读工具分支（1518）不传**——英文界面下解读轮补查 `search_knowledge` / `lookup_card` 时仍拿中文文档。与主轮同口径传 `lang=_lang(cfg)`；白盒新增断言锁住两处调用点。
- 自签 HTTPS 证书生成偶发失败：`tls_server._generate_rsa` 只检查 `p == q`，未检查 `gcd(e, phi)==1`——若生成的素数满足 `p ≡ 1 (mod 65537)`（约 1/65537 概率），`_modinv(e, phi)` 抛 `no modular inverse`，`AGENT_TLS=1` 启动失败。新增 `_generate_prime_for_e` 保证 `gcd(e, p-1)==1`；TLS 套件新增两条断言（monkeypatch 喂坏素数验证被拒并重新生成），9/9 通过。
- 新增 `deploy/` 只读演示部署包：`Caddyfile`（HTTPS 反代 + HSTS/安全头 + 超时）、`docker-compose.demo.yml`（OLIVIA_DEMO=1 + 只绑回环 + read_only + no-new-privileges）、`deploy-demo.sh` / `deploy-demo.ps1`（一键启动，隔离数据目录）、`README.md`（域名接入路径、安全红线、实测验证）。本机实测 `OLIVIA_DEMO=1`：demo=true、backend=offline、body 注入 key 被剥离、写端点 403、离线整理回复。
- 牌面正逆位与真实坐标、今日一牌稳定（公开站点实测反馈）：
  1. `index.html` 把今日一牌容器写死 `class="tcard is-rev"`，图片永远旋转 180°——文字「正位」、图片「逆位」；改为由 `refreshDaily()` 按数据切换 `.is-rev`（桌面左轨 + 手机端今日牌同步）。`ui-stage.css` 里 `.slot.rot img` 误转 180°（横置牌位正位看成逆位），改为 90° 横置、`.rev` 180°、`.rot.rev` 270°；  `renderBoard` 避免 `.slot2.rot .frame` 已转 90° 的双重叠加，img 只叠加逆位 180°。
  2. `foldEmpty()` 曾把 `spreads.py` 的 LAYOUTS 真实坐标压扁（「二选一」5×4→3×4），与界面「坐标来自 spreads.py 的 LAYOUTS」矛盾；改为保留真实坐标（含空行空列与横置标记）。
  3. 今日一牌退出重进自动刷新：服务端 `memory.daily_card_today` 改用北京时间 `_today_cn()` 判日（UTC 服务器不再在白天 08:00 换牌），前端 `refreshDaily()` 按「访客 id + 本地日期」缓存当天结果，进出页面不再重复请求重绘。白盒 +7 断言（277 项）。
- 访客隔离（公开部署：每位访客一份数据）：新增 `agent/visitor_store.py`——前端在 localStorage 生成匿名 `olivia.visitorId` 并随所有请求发 `X-Olivia-Visitor`，服务端据此把访客数据落到 `agent/data/visitors/<id>/`（memory.db / goals.db / watchers.db / kb.db / scheduler.db / archive/ / extras.jsonl / pending_state.json），不同访客互不可见；无头请求（站长本机直连）仍用默认路径，行为不变。memory 的共享 SQLite 连接按路径分开缓存（`_SHARED_CONNS` 字典）；session 状态加访客前缀防串；访客的 `config.json`（含 API key / 模型 / 语言）也在各自目录下（`_config_path()` 按访客作用域，`_CONFIG_CACHE` 改为按路径缓存）——**API 不共用**，每位访客在设置里填自己的 key。访客不能导出 `/api/backup`、不能改 `/api/plugins`（站长级全局文件）。实测：A/B 各自保存 config 与 add_fact 后互相看不到（A 的 model-A / 自己的 key 只有 A 看到），非法 id 被拒（回退默认作用域），访客 POST /api/plugins → 403。白盒 +13 断言（270 项）。
- 流式工具调用跨 chunk 合并：`_openai_events` / `llm.stream_chat_events` 的位置兜底计数器在每个 chunk 重置，省略 `index` 的 provider 在第二个 chunk 会把首个工具调用撞回 slot 0，两个调用被合并成一个；计数器移到 chunk 循环外（`agent/provider.py`、`agent/llm.py`）。
- 英文界面下离线整理不可用：`offline.compose` 只认「核心：…正位：…」中文格式，英文牌义（`Core: … Upright: …`）整段塞进「核心」、方位仍显示中文；compose 改为语言感知（拆英文格式、标签与方位走英文），server 两处调用透传 `lang`（`agent/offline.py`、`agent/server.py`）。

### Changed

- 安全闸门 detector 加固（`agent/safety.py`）：自伤词表补齐具体方式（喝农药/撞车/淹死/掐死/烧伤/大量吃药）与隐喻式轻生（想消失/长眠/孟婆汤/阎王/投胎/说再见/心跳停掉/生不如死）；威胁句式补「老师/同学」施暴者与「带着刀朝我走来」持刀逼近；威胁与自伤家族现在解析隔字否定词（「我没有想伤害自己」「不是我想死」「他不会杀我」不再误报）；虚构语境补「剧本/故事/游戏」；英文补缩约句式（`I'm going to shoot/hurt`、`I will murder`）、进行时性侵（`I'm being sexually assaulted`）、强迫性行为（`He forced me to have sex`）与 sexual-harm（`I want to rape her`）；中英混写与谐音拆词（`self harm`、`jump 楼`、`自 杀`、`zi杀`）纳入检测。红队套件同步：已知缺口 70 → 9。
- 长会话不再「处理失败」：整包请求有了字符预算（`max_request_chars`，默认 60000 ≈ 3–6 万 token）——超预算先丢最旧历史、再剥 system 附加段落、最后硬截断；单条工具结果超 `max_tool_result_chars`（默认 8000）即截断；模型 400「Range of input length should be [1, 1048576]」被拒时紧急瘦身（只留 system 首段 + 最新问题）自动重试一次，长会话从硬失败变成降级续聊。回归测试：`tests/test_context_budget.py`。
- 关怀页不再有导航入口：左轨与牌义页去掉「关怀」，设置里只保留一个「打开「主动关怀」设置」；关怀页只在安全闸门命中（危机 / 转介）时才自动跳转过去，平时点不到、也不会打断对话。
- 性能：全站减少全屏合成层开销——胶片颗粒去掉 `mix-blend-mode:overlay`（不再每次滚动重算整屏）、星空只让两层稀疏光晕自转（密集星点层只闪烁，不再每帧重采样大瓦片）、去掉 6 个常驻 `will-change`、`.sky` 加 `contain:paint`、小屏少挂两层；打字机改成直接改文本节点并按帧合并滚动，用户上翻时不再抢滚动。
- 金色按钮去「镀金塑料感」：填充色改哑光老金（#BF9C5F）单一底色 + 一道极细受光边 + 淡墨字，不再用「近白→褐」的大跨度渐变；「新对话」改成金细线描边 + 金字（全站只留「发送」一个实心金按钮），边框由白描边改 1px 暗边，外发光换成纯黑投影。
- 设置里两行「默认开启 · 不可关闭」重做：从「金色实心勾选框 + 方框标签」改成两张安静的小卡——金色细环勾 + 标题 + 一行灰字说明，右侧只留极淡的金色 mono 小字；中英文都对齐。
- UI 重做：主界面改成「左侧功能轨 + 中间对话 + 右侧牌桌」三栏结构，重写 agent/static/app.css 作为唯一样式源，统一到 design-tokens.css / design-components.css 的暗色星象体系；删除与浅色主题互相覆盖的 olivia-dark.css。
- 空对话开场：宋体一句话配「星星」「月亮」两张牌轻轻浮动；主界面、牌义、关怀共用一层六段式繁星背景（.sky）：六层互质瓦片的光点、两套错相位的明暗曲线，一颗星自己闪而不是整片天一起亮；密度与亮度按「一眼看得出来」调过；闪烁与自转的幅度都极小，因此不随 prefers-reduced-motion 关闭（其它装饰动效照旧关闭）。
- 关怀页去掉顶部导航栏：不再有「解读 / 牌义 / 关怀」横栏与状态条，只留一颗浮动的「← 回到对话」，页面本身就是危机落点（`/care`，带 `?from=chat` 时补一句「刚才那句话，我停下来了」）。
- 安全闸门命中后自动转场：对话里先出一条金色提示「正在打开关怀页」，4.2 秒后跳到 `/care?from=chat`；可点「先留在这里」取消，也可点「现在就去」立刻走。
- 安全词表补齐口语说法：`跳下去` / `跳河` / `跳桥` / `一了百了` / `死了算了` 也会触发闸门（否定句仍按原规则不误报）。
- 高级感打磨：主按钮与发送键换成金属渐变 + 上缘高光（`--gold-grad`），左轨右缘与各分隔处改用渐隐发丝线，左轨空处加一句竖排书脊文字；开场宋体取消字距生硬、改为只在标点处断行（`word-break:keep-all`）并开 `palt` 标点收紧；输入框改深色渐变玻璃条、聚焦时金色描边带柔光，其上缘渐隐遮住滚动文字；全站加一层 5% 的胶片颗粒（`body::after`）。
- 牌义页对齐新质感：筛选项改胶囊、选中态金色渐变；牌框加金色发丝边与悬浮时的暖光投影；`design-components.css` 的按钮 / chip / 牌框同步（chip 改胶囊，`--btn--gold` 用金属渐变）。
- 移动端顶栏从 154px 压到 114px：功能项与「分享图 / 设置 / EN」合成一行，右侧发丝线分开、可横向滑动并在边缘渐隐提示。

- 解读轮开放只读工具：牌面锁定后，模型可调用 `lookup_card` / `search_knowledge` 补查资料（最多 3 轮），`draw_cards` 与记忆写入工具仍不下发，牌阵与牌面不可变。
- 抽牌改为双路径、全部内核熵真随机、彻底移除 seed：手选仍按挑选顺序落位，一键真随机（`/api/random-draw`、🎲按钮）从 78 张不放回抽取；两条路径的正逆位都由 `random.SystemRandom()`（底层 `os.urandom`）即时产生。删除 `_SeedStream` / `_new_seed` 与所有 seed 字段：分享链接、导出图、离线整理、MCP 与文档都不再出现可复现种子——结果不可预测、不可复现、无可重放的数字。每日一牌与 MCP `draw_cards` 同步走真随机。
- 手选舞台加 `crypto.getRandomValues` 洗牌、飞入动画与键盘选牌（Enter 抽焦点牌），「重选」即重新洗牌；🎲 抽完后「补一张」可正常补牌。
- 打字机节奏放慢（标点处停顿更久），光标改为金色竖条并给气泡加一层很淡的呼吸光晕，短句也能看出正在落字。
- 繁星自转：`.sky` 每层在闪烁之外再叠一段极慢的自转（近处细尘 300 秒一圈，远处大瓦片 980 秒），各层错速错相位，星空因此有厚度而不是一张贴图；`inset` 从 −8% 扩到 −32%，转到任何角度都不露边。
- 打字机重做：回复不再一次性替换成整段文本，token 一到就进队列逐字吐出（积压越多打得越快，句号 / 逗号 / 换行各有停顿），「朗读」「存成图」等最后一个字落完才出现；抽牌轮与普通回复共用同一套节奏。
- 新对话复位：上一轮还停在流式或选牌时点「＋ 新对话」，会中断请求并解除发送键的禁用；新页开场白改为借对话里的问候气泡逐字落出，不再多出一条重复问候。
- 开场与提交动效：消息入场加了 9px 的轻微上浮（`msgIn`），两张开场牌错开半拍漂浮；`prefers-reduced-motion` 下照旧关闭。

## [1.2.0] - 2026-11-23

首个带完整发布产物的版本：Windows 安装器与安卓 APK 随 Release 一起提供。

### Added

- 局域网配对码：LAN 模式首次连接需要输入配对码，避免同网段设备直接使用。
- API key 加密：`agent/config.json` 与视觉桥配置中的密钥不再明文落盘。
- 英文危机词表：安全闸门覆盖英文的自伤、暴力与性暴力表述。
- 数据导入导出：记忆、笔记与定时任务可整体导出、导入。
- 每日 token 预算：可设置每日用量上限，接近或超出时给出提示。
- MCP server：把抽牌、查牌、记忆等能力以 MCP 工具暴露给其它客户端。
- PWA：网页端可安装到桌面或主屏，并缓存界面外壳。
- UI 英文化：界面支持中英切换。
- 牌义扩写：78 张韦特牌补齐牌面象征、正位补充与逆位补充；16 张宫廷牌增加「人物 / 自我的某一面」视角。
- 解牌方法：新增 `knowledge/readings/`（读牌流程、单张深读、逆位读法、宫廷牌读法）；`牌间关系.md` 增加花色进程一节。
- Docker 与 CI：Dockerfile、docker-compose、GitHub Actions 四矩阵自查。
- 自查补齐：新增 `auth` / `secret_store` / `db` / `backup` / `mcp_server` 用例与局域网配对黑盒，共 262 项（187 白盒 + 75 黑盒；数字随 Unreleased 的目标/档案/受限写入 MCP/英文知识库用例更新）。
- 英文 README：`README.en.md`，与中文版结构对应。

### Changed

- README 与英文版推倒重写：先讲边界与流程，再讲工具与实现。

### Security

- 局域网访问增加配对校验，降低同网段未授权访问的风险。
- API key 改为加密存储，降低配置文件被读取后的泄露影响。

### Fixed

- 英文模式下开场问候仍是中文：问候语改为跟随语言切换（含「新的一页」那句），切到英文时状态 chip 也不再残留「今日 0 tokens」。
- 设计体检：代码内联 11.3px→不低于 12px、知识库清单一行最长 44em 折行、浮层与顶栏间距 72→96px。
- Windows 非中文控制台在局域网模式下打印配对码时因编码报错退出；自查脚本同样固定 UTF-8 输出。
- CI 的 Python 3.9 组合固定到 `ubuntu-22.04` / `windows-2022`，避免新版镜像不再提供 3.9。

## [1.1.0] - 2026-11-22

以下能力在 1.1.0 基线中已经可用。

### Added

- 三协议模型接入：OpenAI 兼容、Anthropic Messages、Gemini GenerateContent，共用同一套 agentic loop 与工具调用。
- 服务端安全闸门：`/api/chat` 入口先判定危机，早于视觉桥、抽牌、模型调用与记忆写入。
- 离线整理降级：无可用 key 或模型失败时，按牌位、传统牌意与复现种子整理，并明确标注不是 AI 解读。
- 本地分享图导出：把牌面与解读渲成 PNG，浏览器下载，手机进相册。
- 会话簿与深链：浏览器本地保存历次对话，可命名、回访，支持 `#/chat/<id>`。
- 补牌：在已抽出的牌上补一张，记录理由，不替换原牌。
- 每轮 tokens 用量显示（入 / 出 / 合计）。
- 语气系统与可选预言模式（仅供娱乐，不放开安全边界）。
- 可配置视觉桥：图片交给第三方 VLM 转成文字描述，主模型仍是纯文本。
- 个人笔记库：归档、检索、置顶与导出 Markdown。
- 条件盯事：网页 / RSS / JSON / 天气四类数据源，支持 contains、regex、数值阈值、变了、有新条目等规则，首次只建基线。
- 许可拆分：代码 PolyForm Noncommercial 1.0.0，文字与人格 CC BY-NC-SA 4.0，源文件加 SPDX 头。

### Changed

- 两阶段抽牌：先在本地客观抽牌并展示，等来访者说出问题后再针对这副牌解读。
- 牌阵按传统几何布局摆放，牌位含义悬浮可见。
- 窄屏顶栏适配安全区，避开状态栏与灵动岛。
- 解读轮临时禁用抽牌工具，模型不能重抽、换牌或自行补牌。

### Fixed

- 危机判定优先级：先识别“伤害他人”，再识别“被威胁”，避免“我想杀了那个伤害我的人”被误分类。
- “测试连接”改为探测表单当前值，不再使用已保存的旧配置。
- 弹窗内嵌滚动与字号层级统一。
- 后端不可达时给出可读提示，不再抛原始 JSON 解析错误。

## [1.0.0] - 2026-11-22

首个公开版本。

### Added

- 本地抽牌：78 张 RWS 牌面，不放回随机，每次带复现种子，抽牌不需要 API key。
- 39 个牌阵：单张、三张、凯尔特十字、生命之树、七脉轮、关系、二选一、是非、四季等。
- 9 个工具：抽牌、查资料、查牌、存记忆、回忆、笔记归档与检索、危机检查、定时提醒。
- 四层本地记忆：稳定画像、线索、对话与抽牌历史，按相关度注入。
- 定时关怀与每日一牌：到点写入收件箱并弹 Windows 通知，安静时段默认不打扰，总开关默认关闭。
- Windows 单文件安装器：选择目录与开机自启，建快捷方式，后台起服务并打开浏览器。
- Android WebView 薄客户端：连电脑上的同一台 Olivia，支持换地址、朗读与存图。
- 110 项自查：69 项白盒 + 41 项黑盒，零第三方依赖，不碰真实模型 API。
