# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""
build.py — 构建三个原生 exe（纯 csc.exe，零第三方依赖）：
  Olivia.exe           —— 安装后的启动器：后台起服务 + 打开浏览器（带日志落盘）
  Olivia-uninstall.exe—— 卸载器：停服务、删快捷方式、可选保留数据
  Olivia-setup.exe    —— 单文件一键安装器：内嵌 payload.zip 与上面两个 exe，解压即装

用法： python installer/build.py
产物： installer/dist/Olivia.exe、installer/dist/Olivia-uninstall.exe、installer/dist/Olivia-setup.exe
版本： 从仓库根 pyproject.toml 读取（唯一事实源），同步写进 VersionInfo.cs 与 payload 清单。
"""
import datetime
import json
import os
import re
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DIST = os.path.join(HERE, "dist")
FX = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319"
CSC = os.path.join(FX, "csc.exe")


def read_version():
    """pyproject.toml 里的 version = "x.y.z" 是唯一事实源。"""
    txt = open(os.path.join(REPO, "pyproject.toml"), encoding="utf-8").read()
    m = re.search(r'^version\s*=\s*"([^"]+)"', txt, re.M)
    if not m:
        raise RuntimeError("pyproject.toml 里找不到 version")
    return m.group(1)


def version_code(v):
    parts = (v.split(".") + ["0", "0", "0"])[:3]
    try:
        return str(int(parts[0]) * 10000 + int(parts[1]) * 100 + int(parts[2]))
    except ValueError:
        return "1"


def write_version_cs(path, version):
    with open(path, "w", encoding="utf-8") as f:
        f.write("// 自动生成，勿手改。版本来自 pyproject.toml。\n")
        f.write("internal static class VersionInfo\n{\n")
        f.write('    public const string VERSION = "%s";\n' % version)
        f.write('    public const string VERSION_CODE = "%s";\n' % version_code(version))
        f.write("}\n")


def run(cmd):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace")
    print(out.strip())
    if r.returncode != 0:
        raise RuntimeError("compile failed (exit %d)" % r.returncode)


def build_exe(name, cs_files, resources=()):
    out = os.path.join(DIST, name)
    cmd = [CSC, "/nologo", "/target:winexe", "/optimize+",
           "/out:" + out,
           "/r:" + os.path.join(FX, "System.dll"),
           "/r:" + os.path.join(FX, "System.Core.dll"),
           "/r:" + os.path.join(FX, "System.IO.Compression.dll"),
           "/r:" + os.path.join(FX, "System.IO.Compression.FileSystem.dll"),
           "/r:" + os.path.join(FX, "System.Windows.Forms.dll")]
    for r in resources:
        cmd.append("/resource:" + r)
    cmd.extend(cs_files)
    run(cmd)
    return out


def make_payload(version):
    path = os.path.join(DIST, "payload.zip")
    if os.path.exists(path):
        os.remove(path)

    def skip(rel):
        low = rel.replace("\\", "/").lower()
        parts = low.split("/")
        if "__pycache__" in parts or ".git" in parts:
            return True
        if low.endswith((".pyc", ".db", ".db-wal", ".db-shm", ".pid", ".log", ".json")):
            return True
        if "agent/config.json" in low or "/data/" in low:
            return True
        return False

    n = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        # 构建清单：安装器据此显示版本、识别升级
        manifest = {
            "name": "Olivia",
            "version": version,
            "built_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "python": ">=3.8",
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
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
    print("payload: %d files, %.1f MB" % (n, os.path.getsize(path) / 1048576.0))

    # 完整性自检：安装器要跑的核心文件必须在包里
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        for must in ("manifest.json", "agent/server.py", "agent/index.html"):
            if must not in names:
                raise RuntimeError("payload 缺少关键文件: %s" % must)
    return path


def main():
    if not os.path.exists(CSC):
        print("[错误] 找不到 csc.exe：%s" % CSC)
        return 1
    version = read_version()
    print("Olivia %s —— 开始构建" % version)
    if os.path.isdir(DIST):
        for fn in os.listdir(DIST):
            p = os.path.join(DIST, fn)
            if os.path.isfile(p):
                os.remove(p)
    else:
        os.makedirs(DIST)
    gen = os.path.join(DIST, "VersionInfo.cs")
    write_version_cs(gen, version)

    launcher = build_exe("Olivia.exe", [os.path.join(HERE, "Launcher.cs"), gen])
    uninstaller = build_exe("Olivia-uninstall.exe",
                            [os.path.join(HERE, "Uninstall.cs"), gen])
    payload = make_payload(version)
    setup = build_exe("Olivia-setup.exe",
                      [os.path.join(HERE, "Setup.cs"), gen],
                      resources=[payload + ",payload.zip",
                                 launcher + ",launcher.exe",
                                 uninstaller + ",uninstaller.exe"])
    print("构建完成：")
    print("  " + launcher)
    print("  " + uninstaller)
    print("  " + setup)
    print("  " + payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
