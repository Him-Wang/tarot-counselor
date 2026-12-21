@echo off
rem Olivia 启动脚本：双击即在脚本所在目录起服务并打开浏览器。
rem 用 %~dp0（脚本自身目录）而不是写死的绝对路径，换机器/换目录都能用；
rem Python 优先走 PATH，找不到再试常见安装位置。
cd /d "%~dp0"

set "PYEXE="
where python >nul 2>nul && set "PYEXE=python"
if not defined PYEXE if exist "%LOCALAPPDATA%\Programs\Python\Python39\python.exe" set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python39\python.exe"
if not defined PYEXE if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PYEXE if exist "C:\Python39\python.exe" set "PYEXE=C:\Python39\python.exe"
if not defined PYEXE (
    echo 未找到 Python。请先安装 Python 3 并勾选 Add Python to PATH。
    pause
    exit /b 1
)

start "Olivia Tarot Server" /MIN "%PYEXE%" olivia_cli.py
ping 127.0.0.1 -n 5 >nul
start "" "http://127.0.0.1:8765"
