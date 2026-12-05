// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Copyright (c) 2026 Him-Wang
// Olivia-setup.exe —— 单文件一键安装器（解压即装、识别升级、保留数据、带日志、装完即用）。
// 纯 .NET Framework 4，用 csc.exe 编译；不依赖任何 .bat / .ps1 / pip / 7z。
//
// 流程：检测 Python≥3.8 → 选目录 → 解压内嵌 payload → 写启动器/卸载器/installed.json
//      → 建快捷方式 → 询问开机自启 → 后台起服务（日志落盘）→ 等端口就绪 → 开浏览器
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

internal class Setup
{
    private static string _target;
    private static string _python;      // 用于跑服务的 python.exe（控制台版，便于捕获日志）
    private static string _version = "?";
    private static bool _hadOldInstall;

    [STAThread]
    private static void Main()
    {
        try { Run(); }
        catch (Exception ex)
        {
            MessageBox.Show("安装失败：" + ex.Message, "Olivia 安装", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private static void Run()
    {
        // 1) 检测 Python 3.8+（版本不够/没装都给明确指引）
        _python = FindPython();
        if (_python == null)
        {
            DialogResult r = MessageBox.Show(
                "未检测到 Python 3.8 或更高版本。\n" +
                "请先从 https://www.python.org/downloads/ 安装 Python 3，\n" +
                "安装时务必勾选 “Add Python to PATH”，装好后重新双击本安装器。\n\n" +
                "点击“确定”打开下载页，或“取消”退出。",
                "Olivia 安装", MessageBoxButtons.OKCancel, MessageBoxIcon.Warning);
            if (r == DialogResult.OK)
                Process.Start(new ProcessStartInfo("https://www.python.org/downloads/") { UseShellExecute = true });
            return;
        }

        // 2) 读内嵌清单（版本/build 时间）
        _version = ReadManifest() ?? "unknown";

        // 3) 选择安装目录（默认 %LOCALAPPDATA%\Olivia）
        string defaultDir = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Olivia");
        using (var dlg = new FolderBrowserDialog())
        {
            dlg.Description = "选择 Olivia 的安装目录（直接“确定”用默认位置）";
            dlg.SelectedPath = defaultDir;
            dlg.ShowNewFolderButton = true;
            if (dlg.ShowDialog() != DialogResult.OK) return;
            _target = dlg.SelectedPath;
        }

        // 4) 识别旧版安装：升级时保留用户的 API key 与记忆（数据从不在 payload 里）
        _hadOldInstall = File.Exists(Path.Combine(_target, "installed.json"));

        // 5) 解压内嵌 payload（agent / knowledge / prompts / skills）
        string temp = Path.Combine(Path.GetTempPath(), "olivia-payload-" + Guid.NewGuid().ToString("N"));
        try
        {
            string zipPath = Path.Combine(temp, "payload.zip");
            Directory.CreateDirectory(temp);
            File.WriteAllBytes(zipPath, ReadEmbeddedBytes("payload.zip"));
            ZipFile.ExtractToDirectory(zipPath, temp);

            Directory.CreateDirectory(_target);
            foreach (string d in new[] { "agent", "knowledge", "prompts", "skills" })
            {
                string src = Path.Combine(temp, d);
                if (Directory.Exists(src)) CopyDir(src, Path.Combine(_target, d));
            }
            foreach (string f in new[] { "README.md", "LICENSE", "LICENSE-CONTENT", "COMMERCIAL.md" })
            {
                string src = Path.Combine(temp, f);
                if (File.Exists(src)) File.Copy(src, Path.Combine(_target, f), true);
            }
            CleanJunk(_target);

            // 6) 释放启动器与卸载器
            File.WriteAllBytes(Path.Combine(_target, "Olivia.exe"), ReadEmbeddedBytes("launcher.exe"));
            File.WriteAllBytes(Path.Combine(_target, "Olivia-uninstall.exe"), ReadEmbeddedBytes("uninstaller.exe"));
            // 安装记录：卸载器/启动器据此认版本、认目录
            File.WriteAllText(Path.Combine(_target, "installed.json"),
                "{\"version\":\"" + _version + "\",\"installed_at\":\"" +
                DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "\",\"target\":\"" + _target + "\"}");
        }
        finally
        {
            try { Directory.Delete(temp, true); } catch { }
        }

        // 7) 快捷方式（桌面 + 开始菜单 App 文件夹，含卸载器）
        CreateShortcuts();

        // 7b) 询问固定到任务栏
        bool pinTaskbar = MessageBox.Show(
            "是否将 Olivia 固定到任务栏？\n（是 = 在任务栏显示快捷方式，方便随时打开）",
            "Olivia 安装", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes;
        if (pinTaskbar) PinToTaskbar();

        // 8) 询问开机自启
        bool autostart = MessageBox.Show(
            "是否设置开机自动启动 Olivia？\n（是 = 每次登录 Windows 后自动在后台运行服务）",
            "Olivia 安装", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes;
        if (autostart) CreateAutostart();

        // 9) 立即启动服务（带日志），等端口就绪后开浏览器
        if (!StartServer())
        {
            string log = Path.Combine(_target, "agent", "olivia.log");
            string tail = TailFile(log, 15);
            MessageBox.Show(
                "服务没能启动，浏览器未打开。\n\n" +
                "常见原因：端口 8765 被别的程序占用；Python 环境不完整。\n" +
                "日志（可发给开发者）：\n" + tail + "\n\n完整日志：" + log,
                "Olivia 启动失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        Process.Start(new ProcessStartInfo("http://127.0.0.1:8765") { UseShellExecute = true });

        MessageBox.Show(
            "安装完成！Olivia " + _version + "\n\n" +
            "服务已启动，浏览器已打开 http://127.0.0.1:8765\n" +
            "以后双击桌面「Olivia 奥莉薇娅」即可使用。\n\n" +
            (_hadOldInstall ? "检测到旧版本已安装，你的 API key 与记忆已保留。\n" : "") +
            "首次使用：点右上角「设置」填入你自己的 API key（DeepSeek 等）。\n" +
            "日志位置：" + Path.Combine(_target, "agent", "olivia.log"),
            "Olivia 安装完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
    }

    // ---------- 内嵌资源 ----------

    private static string ReadManifest()
    {
        try
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream s = asm.GetManifestResourceStream("payload.zip"))
            using (var zip = new ZipArchive(new MemoryStream(ReadAll(s)), ZipArchiveMode.Read))
            {
                var e = zip.GetEntry("manifest.json");
                if (e == null) return null;
                using (var r = new StreamReader(e.Open())) return r.ReadToEnd();
            }
        }
        catch { return null; }
    }

    private static byte[] ReadEmbeddedBytes(string name)
    {
        Assembly asm = Assembly.GetExecutingAssembly();
        using (Stream s = asm.GetManifestResourceStream(name))
        {
            if (s == null) throw new FileNotFoundException("缺少内嵌资源: " + name);
            return ReadAll(s);
        }
    }

    private static byte[] ReadAll(Stream s)
    {
        using (var m = new MemoryStream())
        {
            s.CopyTo(m);
            return m.ToArray();
        }
    }

    // ---------- 文件操作 ----------

    private static void CopyDir(string src, string dst)
    {
        Directory.CreateDirectory(dst);
        foreach (string f in Directory.GetFiles(src)) File.Copy(f, Path.Combine(dst, Path.GetFileName(f)), true);
        foreach (string d in Directory.GetDirectories(src)) CopyDir(d, Path.Combine(dst, Path.GetFileName(d)));
    }

    /// 只清构建残渣；用户数据（config.json / data/）从不在 payload 里，绝不碰。
    private static void CleanJunk(string target)
    {
        foreach (string d in Directory.GetDirectories(target, "__pycache__", SearchOption.AllDirectories))
            try { Directory.Delete(d, true); } catch { }
    }

    private static string TailFile(string path, int lines)
    {
        try
        {
            if (!File.Exists(path)) return "（还没有日志文件）";
            var all = File.ReadAllLines(path);
            var tail = new List<string>();
            for (int i = Math.Max(0, all.Length - lines); i < all.Length; i++) tail.Add(all[i]);
            return string.Join("\n", tail);
        }
        catch { return "（日志读不出来）"; }
    }

    // ---------- 快捷方式 ----------

    private static void MakeShortcut(string linkPath, string targetPath, string workDir, string desc)
    {
        Type t = Type.GetTypeFromProgID("WScript.Shell");
        object shell = Activator.CreateInstance(t);
        object sc = t.InvokeMember("CreateShortcut",
            System.Reflection.BindingFlags.InvokeMethod, null, shell, new object[] { linkPath });
        Type st = sc.GetType();
        st.InvokeMember("TargetPath", System.Reflection.BindingFlags.SetProperty, null, sc, new object[] { targetPath });
        st.InvokeMember("WorkingDirectory", System.Reflection.BindingFlags.SetProperty, null, sc, new object[] { workDir });
        st.InvokeMember("Description", System.Reflection.BindingFlags.SetProperty, null, sc, new object[] { desc });
        st.InvokeMember("Save", System.Reflection.BindingFlags.InvokeMethod, null, sc, null);
    }

    private static void CreateShortcuts()
    {
        string launcher = Path.Combine(_target, "Olivia.exe");
        string uninstaller = Path.Combine(_target, "Olivia-uninstall.exe");
        string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        string startMenu = Path.Combine(Environment.GetEnvironmentVariable("APPDATA") ?? "",
            "Microsoft", "Windows", "Start Menu", "Programs", "Olivia 奥莉薇娅");
        try
        {
            if (!Directory.Exists(startMenu)) Directory.CreateDirectory(startMenu);
            MakeShortcut(Path.Combine(desktop, "Olivia 奥莉薇娅.lnk"), launcher, _target,
                "Olivia 塔罗咨询师 · 本地 Agent " + _version);
            MakeShortcut(Path.Combine(startMenu, "Olivia 奥莉薇娅.lnk"), launcher, _target,
                "Olivia 塔罗咨询师 · 本地 Agent " + _version);
            MakeShortcut(Path.Combine(startMenu, "卸载 Olivia.lnk"), uninstaller, _target,
                "卸载 Olivia（保留数据）");
        }
        catch { /* 快捷方式失败不阻断安装 */ }
    }

    private static void CreateAutostart()
    {
        string startup = Path.Combine(Environment.GetEnvironmentVariable("APPDATA") ?? "",
            "Microsoft", "Windows", "Start Menu", "Programs", "Startup");
        if (!Directory.Exists(startup)) return;
        MakeShortcut(Path.Combine(startup, "Olivia.lnk"), Path.Combine(_target, "Olivia.exe"),
            _target, "Olivia Agent 开机自启");
    }

    /// 固定到任务栏：用 Shell.Application COM 对象调用 taskbarpin 动词。
    private static void PinToTaskbar()
    {
        try
        {
            // 先确保桌面快捷方式已建好（taskbarpin 作用于 .lnk 文件）
            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            string linkPath = Path.Combine(desktop, "Olivia 奥莉薇娅.lnk");

            // 用 PowerShell 调 Shell.Application 的 InvokeVerb("taskbarpin")
            var psi = new ProcessStartInfo("powershell",
                "-NoProfile -ExecutionPolicy Bypass -Command " +
                "\"$sh = New-Object -ComObject Shell.Application; " +
                "$folder = $sh.Namespace('" + desktop.Replace("'", "''") + "'); " +
                "$item = $folder.ParseName('Olivia 奥莉薇娅.lnk'); " +
                "if ($item) { $item.InvokeVerb('taskbarpin') }\"")
            {
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };
            var p = Process.Start(psi);
            p.WaitForExit(5000);
        }
        catch { /* 固定失败不阻断安装 */ }
    }

    // ---------- 服务 ----------

    private static Process _server;

    /// 后台起服务并等端口就绪；返回 false 表示没起来。
    private static bool StartServer()
    {
        string agentDir = Path.Combine(_target, "agent");
        string server = Path.Combine(agentDir, "server.py");
        if (!File.Exists(server)) return false;
        if (IsPortOpen()) return true; // 已经在跑（重复安装场景）

        string logPath = Path.Combine(agentDir, "olivia.log");
        var psi = new ProcessStartInfo(_python, "\"" + server + "\"")
        {
            WorkingDirectory = agentDir,
            UseShellExecute = false,
            CreateNoWindow = true,          // python.exe 但不起控制台窗口
            RedirectStandardOutput = true,  // 日志落盘，出问题有据可查
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8
        };
        _server = Process.Start(psi);
        LogLine(logPath, "Olivia " + _version + " 启动（PID " + _server.Id + "）");
        _server.OutputDataReceived += (s, e) => { if (e.Data != null) LogLine(logPath, e.Data); };
        _server.ErrorDataReceived += (s, e) => { if (e.Data != null) LogLine(logPath, "[err] " + e.Data); };
        _server.BeginOutputReadLine();
        _server.BeginErrorReadLine();
        return WaitPort(20);
    }

    private static void LogLine(string logPath, string line)
    {
        try
        {
            lock (typeof(Setup))
            {
                File.AppendAllText(logPath,
                    DateTime.Now.ToString("HH:mm:ss") + " " + line + "\r\n", Encoding.UTF8);
            }
        }
        catch { }
    }

    private static bool WaitPort(int seconds)
    {
        for (int i = 0; i < seconds * 2; i++)
        {
            if (_server != null && _server.HasExited) return false; // 进程自己退了
            if (IsPortOpen()) return true;
            System.Threading.Thread.Sleep(500);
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
        var dirs = new List<string>(Directory.GetDirectories(pyRoot, "Python3*"));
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
