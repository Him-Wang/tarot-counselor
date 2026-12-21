// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Copyright (c) 2026 Him-Wang
// VersionInfo —— 安装版本号的单一出口：manifest.json 读不到时回退 unknown。
// Launcher.cs / Uninstall.cs / Setup.cs 共用（build.py 把这一个文件编进三个 exe）。
internal static class VersionInfo
{
    public const string VERSION = "unknown";
}
