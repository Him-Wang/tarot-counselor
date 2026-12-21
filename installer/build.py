# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""
build.py — 构建三个原生 exe（纯 csc.exe，零第三方依赖）：
  Olivia.exe        —— 安装后的启动器：后台起服务 + 打开浏览器
  Olivia-Uninstall.exe —— 卸载器（停服务 / 删快捷方式 / 可选清数据）
  Olivia-setup.exe  —— 单文件安装器：内嵌 payload.zip 与 Olivia.exe，解压即装

用法： python installer/build.py
产物： installer/dist/Olivia.exe、installer/dist/Olivia-Uninstall.exe、installer/dist/Olivia-setup.exe
"""
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DIST = os.path.join(HERE, "dist")
FX = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319"
CSC = os.path.join(FX, "csc.exe")


def run(cmd):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace")
    print(out.strip())
    if r.returncode != 0:
        raise RuntimeError("compile failed (exit %d)" % r.returncode)


def build_launcher():
    out = os.path.join(DIST, "Olivia.exe")
    run([CSC, "/nologo", "/target:winexe", "/optimize+",
         "/out:" + out,
         "/r:" + os.path.join(FX, "System.dll"),
         "/r:" + os.path.join(FX, "System.Windows.Forms.dll"),
         os.path.join(HERE, "VersionInfo.cs"),
         os.path.join(HERE, "Launcher.cs")])
    return out


def _read_version():
    """从 pyproject.toml 读版本号（唯一事实源），读不到回退 1.0.0。"""
    try:
        with open(os.path.join(REPO, "pyproject.toml"), "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith("version"):
                    return s.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "1.0.0"


def make_payload():
    path = os.path.join(DIST, "payload.zip")
    if os.path.exists(path):
        os.remove(path)

    def skip(rel):
        low = rel.replace("\\", "/").lower()
        parts = low.split("/")
        if "__pycache__" in parts:
            return True
        if low.endswith((".pyc", ".db", ".db-wal", ".db-shm", ".pid", ".json")):
            return True
        if "agent/config.json" in low or "/data/" in low:
            return True
        if ".git" in parts:
            return True
        return False

    # 优先只打包 git 跟踪的文件：构建机上可能躺着乱码文件名（UTF-8 被 GBK
    # 误解又存回 UTF-8 的产物），os.walk 会把它们一起打进 payload，导致
    # 装好的知识库里出现重复条目、构建不可复现。有 git 就用 ls-files。
    tracked = None
    try:
        r = subprocess.run(
            ["git", "-C", REPO, "ls-files", "-z", "--", "agent", "knowledge", "prompts", "skills"],
            stdout=subprocess.PIPE)
        if r.returncode == 0:
            names = [n.decode("utf-8", "surrogateescape")
                     for n in r.stdout.split(b"\0") if n]
            if names:
                tracked = names
    except Exception:
        tracked = None

    n = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        if tracked is not None:
            for arc in tracked:
                full = os.path.join(REPO, arc.replace("/", os.sep))
                if not os.path.isfile(full):
                    continue
                if skip(arc):
                    continue
                zf.write(full, arc.replace(os.sep, "/"))
                n += 1
        else:
            for d in ("agent", "knowledge", "prompts", "skills"):
                base = os.path.join(REPO, d)
                if not os.path.isdir(base):
                    continue
                for root, _dirs, files in os.walk(base):
                    for fn in files:
                        full = os.path.join(root, fn)
                        arc = os.path.join(d, os.path.relpath(full, base)).replace("\\", "/")
                        if skip(arc):
                            continue
                        zf.write(full, arc)
                        n += 1
        for name in ("README.md", "LICENSE", "LICENSE-CONTENT", "COMMERCIAL.md"):
            p = os.path.join(REPO, name)
            if os.path.exists(p):
                zf.write(p, name)
                n += 1
        # manifest.json：Setup.cs 安装时读它显示版本；此前 build 从不生成，
        # 安装器版本永远是 unknown。版本取自 pyproject.toml（唯一事实源）。
        import json as _json
        manifest = {
            "version": _read_version(),
            "built_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "python": ">=3.9",
        }
        zf.writestr("manifest.json", _json.dumps(manifest, ensure_ascii=False, indent=2))
        n += 1
    print("payload: %d files, %.1f MB" % (n, os.path.getsize(path) / 1048576.0))
    return path


def build_uninstall():
    out = os.path.join(DIST, "Olivia-Uninstall.exe")
    run([CSC, "/nologo", "/target:winexe", "/optimize+",
         "/out:" + out,
         "/r:" + os.path.join(FX, "System.dll"),
         "/r:" + os.path.join(FX, "System.Core.dll"),
         "/r:" + os.path.join(FX, "System.Windows.Forms.dll"),
         os.path.join(HERE, "VersionInfo.cs"),
         os.path.join(HERE, "Uninstall.cs")])
    return out


def build_setup(payload, launcher):
    out = os.path.join(DIST, "Olivia-setup.exe")
    run([CSC, "/nologo", "/target:winexe", "/optimize+",
         "/out:" + out,
         "/resource:" + payload + ",payload.zip",
         "/resource:" + launcher + ",launcher.exe",
         "/r:" + os.path.join(FX, "System.dll"),
         "/r:" + os.path.join(FX, "System.Core.dll"),
         "/r:" + os.path.join(FX, "System.IO.Compression.dll"),
         "/r:" + os.path.join(FX, "System.IO.Compression.FileSystem.dll"),
         "/r:" + os.path.join(FX, "System.Windows.Forms.dll"),
         os.path.join(HERE, "Setup.cs")])
    return out


def main():
    if not os.path.exists(CSC):
        print("[错误] 找不到 csc.exe：%s" % CSC)
        return 1
    os.makedirs(DIST, exist_ok=True)
    launcher = build_launcher()
    payload = make_payload()
    uninstall = build_uninstall()
    setup = build_setup(payload, launcher)
    print("构建完成：")
    print("  " + launcher)
    print("  " + uninstall)
    print("  " + setup)
    return 0


if __name__ == "__main__":
    sys.exit(main())
