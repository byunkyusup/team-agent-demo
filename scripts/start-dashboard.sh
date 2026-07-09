#!/usr/bin/env bash
# AX 대시보드 웹서버를 tmux 전용 윈도우에서 기동해 터미널 종료와 무관하게 유지.
# 노트북 닫아도 유지하려면 caffeinate 사용(전원 연결 시): caffeinate -s bash scripts/start-dashboard.sh
set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="${TMUX_SESSION:-team-agent}"
WINDOW="ax-dashboard"

# bot/.env 로드 (DASH_TOKEN, DASH_PORT 등)
if [ -f "$REPO_DIR/bot/.env" ]; then
  set -a; . "$REPO_DIR/bot/.env"; set +a
fi

if ! tmux has-session -t "$SESSION" 2>/dev/null; then
  echo "tmux 세션 '$SESSION' 없음. 먼저 scripts/start-team-session.sh 실행." >&2
  exit 1
fi

if tmux list-windows -t "$SESSION" -F '#{window_name}' | grep -qx "$WINDOW"; then
  echo "대시보드 윈도우 이미 존재: tmux select-window -t $SESSION:$WINDOW"
  exit 0
fi

tmux new-window -t "$SESSION" -n "$WINDOW" -c "$REPO_DIR"
tmux send-keys -t "$SESSION:$WINDOW" "python -m dashboard.server" Enter
echo "대시보드 기동: http://127.0.0.1:${DASH_PORT:-8787}  (tmux $SESSION:$WINDOW)"
