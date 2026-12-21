// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Copyright (c) 2026 Him-Wang
// Olivia-uninstall.exe —— 卸载器：停服务、删快捷方式、按用户选择保留或删除数据。
// 纯 .NET Framework 4，用 csc.exe 编译。数据（config.json / agent/data/）默认保留。
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

internal class Uninstall
{
    private static string _baseDir;
    private static string _version = "?";

    [STAThread]
    private static void Main()
    {
        try { Run(); }
        catch (Exception ex)
        {
            MessageBox.Show("卸载失败：" + ex.Message, "Olivia 卸载", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private static void Run()
    {
        _baseDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        _version = ReadVersion();

        DialogResult choice = MessageBox.Show(
            "卸载 Olivia " + _version + "？\n\n" +
            "「是」= 保留数据（API key、记忆、知识库），只删程序文件\n" +
            "「否」= 彻底删除（含 API key 与全部记忆，不可恢复）\n" +
            "「取消」= 不卸载",
            "Olivia 卸载", MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question);
        if (choice != DialogResult.Yes && choice != DialogResult.No) return;
        bool wipeData = choice == DialogResult.No;

        if (wipeData)
        {
            DialogResult again = MessageBox.Show(
                "确定要连 API key 与全部记忆一起删掉吗？\n删了就找不回来了。",
                "Olivia 卸载 · 最后确认", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (again != DialogResult.Yes) return;
        }

        StopServer();
        RemoveShortcuts();

        // 程序文件（数据目录与否由 wipeData 决定）
        foreach (string d in new[] { "agent", "knowledge", "prompts", "skills" })
        {
            string p = Path.Combine(_baseDir, d);
            try { if (Directory.Exists(p)) Directory.Delete(p, true); } catch { }
        }
        foreach (string f in new[] { "Olivia.exe", "Olivia-uninstall.exe", "installed.json" })
        {
            try { File.Delete(Path.Combine(_baseDir, f)); } catch { }
        }
        if (wipeData)
        {
            try { File.Delete(Path.Combine(_baseDir, "agent", "config.json")); } catch { }
            string data = Path.Combine(_baseDir, "agent", "data");
            try { if (Directory.Exists(data)) Directory.Delete(data, true); } catch { }
        }

        MessageBox.Show(
            (wipeData ? "Olivia 已彻底删除。\n" : "Olivia 已卸载。\n") +
            (wipeData ? "" : "数据保留在：" + _baseDir + "\n（含 API key 与记忆；重装后自动找回）"),
            "Olivia 卸载完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
    }

    /// 服务由 server.py 写的 olivia.pid 精确停止。PID 文件可能是崩溃残留：
    /// 操作系统会回收 PID 给无关进程（IDE/浏览器）——Kill 前必须验证进程身份
    /// （MainModule 指向 python.exe），否则卸载器会误杀用户别的程序。
    private static void StopServer()
    {
        string pidFile = Path.Combine(_baseDir, "agent", "olivia.pid");
        try
        {
            if (!File.Exists(pidFile))
            {
                MessageBox.Show(
                    "没找到服务进程记录。如果浏览器里还开着 Olivia，\n" +
                    "请先关掉它再卸载（或重启电脑后重试）。",
                    "Olivia 卸载", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            int pid = int.Parse(File.ReadAllText(pidFile).Trim());
            var p = Process.GetProcessById(pid);
            string exe = "";
            try { exe = p.MainModule.FileName; } catch { /* 无权限/已退出 */ }
            bool isPython = exe.Length > 0 &&
                (exe.EndsWith("python.exe", StringComparison.OrdinalIgnoreCase) ||
                 exe.EndsWith("pythonw.exe", StringComparison.OrdinalIgnoreCase) ||
                 exe.IndexOf("python", StringComparison.OrdinalIgnoreCase) >= 0);
            if (!isPython)
            {
                // PID 已被回收给无关进程：不杀，只删记录，卸载继续。
                MessageBox.Show(
                    "PID " + pid + " 已被其它程序占用（不是 Olivia 的服务进程），\n" +
                    "已跳过停止服务——请确认 Olivia 已关闭，再完成卸载。",
                    "Olivia 卸载", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
            else
            {
                p.Kill();
                p.WaitForExit(5000);
            }
        }
        catch { /* 进程已退出/无权限：继续卸载 */ }
    }

    private static void RemoveShortcuts()
    {
        string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        string appData = Environment.GetEnvironmentVariable("APPDATA") ?? "";
        string startMenu = Path.Combine(appData, "Microsoft", "Windows", "Start Menu", "Programs", "Olivia 奥莉薇娅");
        string startup = Path.Combine(appData, "Microsoft", "Windows", "Start Menu", "Programs", "Startup");

        foreach (string f in new[] { Path.Combine(desktop, "Olivia 奥莉薇娅.lnk"),
                                     Path.Combine(startup, "Olivia.lnk") })
            try { File.Delete(f); } catch { }

        try { if (Directory.Exists(startMenu)) Directory.Delete(startMenu, true); } catch { }
    }

    private static string ReadVersion()
    {
        try
        {
            string rec = Path.Combine(_baseDir, "installed.json");
            if (!File.Exists(rec)) return VersionInfo.VERSION;
            string txt = File.ReadAllText(rec);
            int i = txt.IndexOf("\"version\":\"");
            if (i < 0) return VersionInfo.VERSION;
            int j = txt.IndexOf('"', i + 11);
            return j > i ? txt.Substring(i + 11, j - i - 11) : VersionInfo.VERSION;
        }
        catch { return VersionInfo.VERSION; }
    }
}
