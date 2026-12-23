# deploy-demo.ps1 — Windows 上以只读演示模式启动 Olivia（只绑回环）
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File deploy\deploy-demo.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$env:OLIVIA_DEMO = "1"
$env:AGENT_HOST = "127.0.0.1"
$env:AGENT_PORT = if ($env:OLIVIA_DEMO_PORT) { $env:OLIVIA_DEMO_PORT } else { "8765" }
$env:PYTHONUNBUFFERED = "1"

# 隔离数据目录（演示模式本身不落盘，这里做纵深防御）
$DemoData = Join-Path $env:TEMP ("olivia-demo-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force -Path $DemoData | Out-Null
$env:OLIVIA_DATA_DIR = $DemoData
$env:OLIVIA_MEMORY_DB = Join-Path $DemoData "memory.db"
$env:OLIVIA_ARCHIVE_DIR = Join-Path $DemoData "archive"
$env:OLIVIA_SCHEDULER_DB = Join-Path $DemoData "scheduler.db"
$env:OLIVIA_WATCHERS_DB = Join-Path $DemoData "watchers.db"
$env:OLIVIA_KB_DB = Join-Path $DemoData "kb.db"
$env:OLIVIA_GOALS_DB = Join-Path $DemoData "goals.db"
$env:OLIVIA_PENDING_FILE = Join-Path $DemoData "pending_state.json"
$env:OLIVIA_EXTRAS_FILE = Join-Path $DemoData "extras.jsonl"

Write-Host "[olivia-demo] 只读演示模式启动：127.0.0.1:$env:AGENT_PORT (隔离目录 $DemoData)"
python agent\server.py
