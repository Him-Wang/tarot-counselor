#!/usr/bin/env bash
# deploy-demo.sh — 在 Linux 服务器上以只读演示模式启动 Olivia（只绑回环）
# 用法：bash deploy/deploy-demo.sh
# 之后用 deploy/Caddyfile 配 HTTPS 反代。
set -euo pipefail

cd "$(dirname "$0")/.."
PORT="${OLIVIA_DEMO_PORT:-8765}"

# 演示模式必须环境变量开启；确保不会误启动普通模式
export OLIVIA_DEMO=1
export AGENT_HOST=127.0.0.1
export AGENT_PORT="$PORT"
export PYTHONUNBUFFERED=1

# 用隔离的数据目录，即便有意外写入也不碰真实用户数据
DEMO_DATA="$(mktemp -d /tmp/olivia-demo-XXXXXX)"
export OLIVIA_DATA_DIR="$DEMO_DATA"
export OLIVIA_MEMORY_DB="$DEMO_DATA/memory.db"
export OLIVIA_ARCHIVE_DIR="$DEMO_DATA/archive"
export OLIVIA_SCHEDULER_DB="$DEMO_DATA/scheduler.db"
export OLIVIA_WATCHERS_DB="$DEMO_DATA/watchers.db"
export OLIVIA_KB_DB="$DEMO_DATA/kb.db"
export OLIVIA_GOALS_DB="$DEMO_DATA/goals.db"
export OLIVIA_PENDING_FILE="$DEMO_DATA/pending_state.json"
export OLIVIA_EXTRAS_FILE="$DEMO_DATA/extras.jsonl"

python3 --version >/dev/null || { echo "需要 Python 3.9+"; exit 1; }
echo "[olivia-demo] 只读演示模式启动：127.0.0.1:$PORT (隔离数据目录 $DEMO_DATA)"
exec python3 agent/server.py
