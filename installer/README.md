<!-- SPDX-License-Identifier: CC-BY-NC-SA-4.0 -->
<!-- Copyright (c) 2026 Him-Wang -->
# Olivia 奥莉薇娅 · Windows 一键安装器

一个自包含的 `Olivia-setup.exe`：双击即装，无需 Python 安装包以外的任何东西，也不需要 `.bat` / `.ps1` / `pip` / 解压工具。

## 使用者：双击即装

1. 从 Release 下载 `Olivia-setup.exe`（约 11 MB），双击。
2. 若提示未安装 Python 3，点确定打开 <https://www.python.org/downloads/>，安装时勾选 **Add Python to PATH**，装完重新双击安装器。
3. 选择安装目录（默认 `%LOCALAPPDATA%\Olivia`）。
4. 选择是否开机自启。
5. 安装器自动解压内置文件、建桌面/开始菜单快捷方式、后台启动服务并打开浏览器 <http://127.0.0.1:8765>。
6. 点右上角「设置」填入自己的 API key（DeepSeek 等）即可使用。

以后双击桌面「Olivia 奥莉薇娅」即可启动；命令行窗口不会出现，服务在后台运行。

## 卸载

开始菜单「Olivia 奥莉薇娅」文件夹里有「卸载 Olivia」：

- **保留数据**：停止服务、删快捷方式与自启项，保留 API key / 记忆 / 知识库（重装后还在）。
- **彻底删除**：二次确认后连 `config.json` 与 `agent/data/` 一起删掉。

也可以直接删安装目录，但建议先用卸载器（它会精确停掉服务进程，不留孤儿进程）。

## 排错

- 服务日志在安装目录 `agent\olivia.log`（UTF-8），启动失败时安装器/启动器会弹出日志尾部。
- 端口被占用时启动器只打开浏览器（服务已在跑）。
- 升级安装：识别旧版 `installed.json`，API key 与记忆原样保留。

## 开发者：重新构建安装包

环境：Windows + Python 3 + .NET Framework 4（系统自带 `csc.exe`，无需 Visual Studio / dotnet SDK）。

```bash
python installer/build.py
```

产物在 `installer/dist/`：

- `Olivia.exe` —— 启动器，后台起服务并打开浏览器。
- `Olivia-Uninstall.exe` —— 卸载器（停止服务 / 删快捷方式 / 可选清数据）。
- `payload.zip` —— 打包的 agent/knowledge/prompts/skills（自动排除 config.json / 数据库 / 缓存），附 `manifest.json`（版本取自 pyproject.toml / 构建时间 / 要求 Python ≥ 3.9）。
- `Olivia-setup.exe` —— 最终单文件安装器，已内嵌上面三者。

源码：`Setup.cs`（安装器）、`Launcher.cs`（启动器）、`Uninstall.cs`（卸载器）。改完 C# 源码后重新运行 `build.py` 即可。

## 设计说明

- **单文件**：payload 与三个 exe 作为 Win32 资源嵌进 setup.exe，分发只发一个文件。
- **版本唯一事实源**：`build.py` 从仓库根 `pyproject.toml` 读版本号，生成 `VersionInfo.cs`（exe 文件属性可见），并写进 `manifest.json` 供安装器展示。
- **零依赖**：C# 只用 .NET Framework 4 与 `System.IO.Compression`；服务端只用 Python 3 标准库。
- **隐私零泄漏**：打包时排除 `config.json`、`agent/data/*.db`、`olivia.pid`、`__pycache__`、日志，安装后再兜底清理一次。
- **完整性自检**：解压后校验 `agent/server.py`、`agent/index.html` 存在，缺失即中止，不留半套安装。
- **无黑窗口**：服务由 `python.exe` 以 `CreateNoWindow` 后台启动，输出重定向到 `olivia.log`，快捷方式直接指向原生 `Olivia.exe`。
