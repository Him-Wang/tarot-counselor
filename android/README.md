<!-- SPDX-License-Identifier: CC-BY-NC-SA-4.0 -->
<!-- Copyright (c) 2026 Him-Wang -->
# Olivia · 安卓客户端（原生）

一个**完全本地运行**的原生安卓应用：牌库、牌阵、抽牌、记忆档案都装在手机里，
不需要电脑。不重新实现任何业务逻辑——牌义与 39 个牌阵来自同一份 `data.json`，
解读走用户自己在「设置」里填的 DeepSeek API Key。

```
android/
├── AndroidManifest.xml        # package com.olivia.tarot，minSdk 24 / targetSdk 34
├── build.ps1                  # 一条命令出签名 APK（aapt2 + d8 + apksigner，不用 Gradle）
├── app/src/main/assets/data.json   # 78 张牌 + 39 个牌阵（唯一数据源）
├── src/com/olivia/tarot/
│   ├── HomeActivity.java      # 对话主页（本地流式聊天，没 key 也能聊）
│   ├── DrawActivity.java       # 抽牌页（真随机抽牌、补牌、撤回）
│   ├── ReadingActivity.java    # 解读页（四层解读 + 存图）
│   ├── SpreadsActivity.java    # 全部 39 个牌阵
│   ├── CareActivity.java      # 每日一牌关怀（不调模型）
│   ├── ArchiveActivity.java   # 本地记忆与解读档案（SQLite）
│   ├── SettingsActivity.java   # API Key / 模型 / 温度等
│   ├── DataManager.java        # SQLite + SharedPreferences
│   ├── DrawEngine.java         # 本地真随机抽牌（java.security.SecureRandom）
│   ├── LlmClient.java          # DeepSeek 流式调用
│   ├── SafetyGate.java         # 危机表达闸门
│   └── StarSkyView.java        # 深空星幕背景
└── res/                       # 暗金主题（与电脑端窄屏一致）
```

## 手机上能做的事

| 操作 | 说明 |
|---|---|
| 对话 | 本地聊天，抽牌意图自动跳「抽牌」页；没填 API Key 也能先聊 |
| 抽牌 / 解读 / 补牌 | 与电脑端一致的暗金界面；SecureRandom 真随机 |
| 解读 | 流式输出；「存这次解读」生成解读图落相册 `Pictures/Olivia/` |
| 关怀 → 每日一牌 | 到点本地抽一张写进收件箱，不联网、不调模型 |
| 档案 | 本地 SQLite：记忆、解读记录、心情标签 |
| 设置 | 填自己的 DeepSeek API Key 即可在本地直接解读 |

## 自己出包

不需要 Android Studio，也不需要 Gradle。只要有 **JDK 17** 和 **Android SDK**
（`platforms/android-34` + `build-tools/34.0.0`）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File android\build.ps1 `
  -SdkRoot "C:\path\to\android\sdk" `
  -CardSrc "C:\path\to\repo\agent\cards"   # 牌面图，来自仓库 agent/cards/
# 产物：android\build\Olivia-release.apk
```

脚本流程：`aapt2 compile/link`（资源 + R.java）→ `javac` → `d8`（dex）→
`package_apk.py`（dex + assets 塞进 base.apk）→ `zipalign` → `apksigner` 签名验签。

### 签名

默认读 `android/keystore/olivia-release.jks`（别名 `olivia`，示例口令 `olivia123`）。
**这块密钥只用于本仓库的自测包，自己发布请换一把**，换了密钥的包不能覆盖安装旧包，先卸载。

## 调试

- release 签名包自动关闭 `setWebContentsDebuggingEnabled`（无 WebView，不涉及）。
- 抓图：`adb shell screencap -p /sdcard/s.png` 再 `adb pull`；
  **不要用** `adb exec-out screencap -p > file`，PowerShell 会把换行改坏导致 PNG 失效。

## 已知边界

- 只在 Android 14（Pixel 6 尺寸）上实测过；minSdk 24，更低版本没测。
- 解读质量取决于用户自己的 API Key；没有 key 时除「每日一牌」外都只给本地牌义。
