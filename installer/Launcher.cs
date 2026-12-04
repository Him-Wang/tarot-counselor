// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Copyright (c) 2026 Him-Wang
// Olivia.exe —— 安装后放在程序目录，双击即可后台启动服务并打开浏览器。
// 纯 .NET Framework 4，无控制台窗口，带日志落盘；服务已在跑就只开浏览器。
using System;
using System.Diagnostics;
using System.IO;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

internal class Launcher
{
    private static string _baseDir;
    private static string _version = "?";

    [STAThread]
    private static void Main()
    {
        try { Run(); }
        catch (Exception ex)
        {
            MessageBox.Show("Olivia 启动失败：" + ex.Message, "Olivia", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private static void Run()
    {
        _baseDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        string agentDir = Path.Combine(_baseDir, "agent");
        string server = Path.Combine(agentDir, "server.py");
        _version = ReadInstalledVersion();
        if (!File.Exists(server))
        {
            MessageBox.Show("找不到 agent\\server.py，安装似乎不完整，请重新安装。", "Olivia " + _version);
            return;
        }

        if (IsPortOpen())            // 服务已经在跑（开机自启/上一次没关）
        {
            OpenBrowser();
            return;
        }

        string python = FindPython();
        if (python == null)
        {
            MessageBox.Show("未找到 Python 3.8+（python.exe）。\n请先安装 Python 3 并勾选 “Add Python to PATH”。", "Olivia " + _version);
            return;
        }

        string logPath = Path.Combine(agentDir, "olivia.log");
        var psi = new ProcessStartInfo(python, "\"" + server + "\"")
        {
            WorkingDirectory = agentDir,
            UseShellExecute = false,
            CreateNoWindow = true,          // python.exe 但不起控制台窗口
            RedirectStandardOutput = true,  // 日志落盘，出问题有据可查
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8
        };
        using (var p = Process.Start(psi))
        {
            LogLine(logPath, "Olivia " + _version + " 启动（PID " + p.Id + "）");
            p.OutputDataReceived += (s, e) => { if (e.Data != null) LogLine(logPath, e.Data); };
            p.ErrorDataReceived += (s, e) => { if (e.Data != null) LogLine(logPath, "[err] " + e.Data); };
            p.BeginOutputReadLine();
            p.BeginErrorReadLine();

            if (WaitPort(p, 20))
            {
                OpenBrowser();
                return;
            }
        }

        string tail = TailFile(logPath, 15);
        MessageBox.Show(
            "服务没能启动，浏览器未打开。\n\n" +
            "常见原因：端口 8765 被别的程序占用；Python 环境不完整。\n" +
            "日志（可发给开发者）：\n" + tail + "\n\n完整日志：" + logPath,
            "Olivia 启动失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }

    private static void OpenBrowser()
    {
        Process.Start(new ProcessStartInfo("http://127.0.0.1:8765") { UseShellExecute = true });
    }

    private static string ReadInstalledVersion()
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

    private static bool WaitPort(Process p, int seconds)
    {
        for (int i = 0; i < seconds * 2; i++)
        {
            if (p.HasExited) return false;   // 进程自己退了
            if (IsPortOpen()) return true;
            Thread.Sleep(500);
        }
        return IsPortOpen();
    }

    private static bool IsPortOpen()
    {
        try
        {
            using (var client = new TcpClient())
            {
                client.Connect("127.0.0.1", 8765);
                return true;
            }
        }
        catch { return false; }
    }

    private static void LogLine(string logPath, string line)
    {
        try
        {
            lock (typeof(Launcher))
            {
                File.AppendAllText(logPath,
                    DateTime.Now.ToString("HH:mm:ss") + " " + line + "\r\n", Encoding.UTF8);
            }
        }
        catch { }
    }

    private static string TailFile(string path, int lines)
    {
        try
        {
            if (!File.Exists(path)) return "（还没有日志文件）";
            var all = File.ReadAllLines(path);
            var tail = new System.Collections.Generic.List<string>();
            for (int i = Math.Max(0, all.Length - lines); i < all.Length; i++) tail.Add(all[i]);
            return string.Join("\n", tail);
        }
        catch { return "（日志读不出来）"; }
    }

    // ---------- Python 定位（要求 ≥3.8） ----------

    private static string FindPython()
    {
        foreach (string cand in new[] { FindOnPath("python.exe"), FindPyLauncher(), FindUserPython() })
            if (cand != null && VersionOk(cand)) return cand;
        return null;
    }

    private static string FindOnPath(string name)
    {
        foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator))
        {
            try
            {
                string c = Path.Combine(dir, name);
                if (File.Exists(c)) return c;
            }
            catch { }
        }
        return null;
    }

    private static string FindPyLauncher()
    {
        try
        {
            var psi = new ProcessStartInfo("py", "-3 -c \"import sys;print(sys.executable)\"")
            {
                RedirectStandardOutput = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            var p = Process.Start(psi);
            string exe = p.StandardOutput.ReadToEnd().Trim();
            p.WaitForExit();
            return File.Exists(exe) ? exe : null;
        }
        catch { return null; }
    }

    private static string FindUserPython()
    {
        string pyRoot = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "Programs", "Python");
        if (!Directory.Exists(pyRoot)) return null;
        var dirs = new System.Collections.Generic.List<string>(Directory.GetDirectories(pyRoot, "Python3*"));
        dirs.Sort((a, b) => string.Compare(b, a, StringComparison.OrdinalIgnoreCase));
        foreach (string d in dirs)
        {
            string c = Path.Combine(d, "python.exe");
            if (File.Exists(c)) return c;
        }
        return null;
    }

    private static bool VersionOk(string pythonExe)
    {
        try
        {
            var psi = new ProcessStartInfo(pythonExe,
                "-c \"import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)\"")
            {
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true
            };
            using (var p = Process.Start(psi))
            {
                p.WaitForExit(10000);
                return p.ExitCode == 0;
            }
        }
        catch { return false; }
    }
}
