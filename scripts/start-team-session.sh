#!/usr/bin/env bash
set -euo pipefail
SESSION="${TMUX_SESSION:-team-agent}"
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if tmux has-session -t "$SESSION" 2>/dev/null; then
  echo "세션 '$SESSION' 이미 존재. 연결: tmux attach -t $SESSION"
  exit 0
fi

tmux new-session -d -s "$SESSION" -c "$DEMO_DIR"
tmux set-option -t "$SESSION" history-limit 10000
tmux send-keys -t "$SESSION" "claude" Enter
echo "세션 '$SESSION' 시작 (dir: $DEMO_DIR). 연결: tmux attach -t $SESSION"
