@echo off
cd /d "C:\Users\wbhh\Documents\deepseek-harness\default-workspace\tarot-counselor"
start "Olivia Tarot Server" /MIN "C:\Users\wbhh\AppData\Local\Programs\Python\Python39\python.exe" olivia_cli.py
ping 127.0.0.1 -n 5 >nul
start "" "http://127.0.0.1:8765"
