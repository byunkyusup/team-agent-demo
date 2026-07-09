"""대시보드 상태 페이로드 + 게이트 검증/적용. 순수, stdlib only."""
from __future__ import annotations

from bot import ax_state, ax_tasks
from bot.ax_state import TaskState

_GATE = {"ok": ax_state.approve, "skip": ax_state.skip, "stop": ax_state.stop}


def build_state_payload(task_text: str, transcript: str) -> dict:
    """task 파일 텍스트 + tmux 트랜스크립트 → 대시보드 렌더용 dict."""
    state, title = ax_tasks.parse_task_file(task_text)
    cur = ax_state.STAGES.index(state.stage)
    stages = []
    for i, name in enumerate(ax_state.STAGES):
        mark = "done" if i < cur else "current" if i == cur else "pending"
        stages.append({"name": name, "mark": mark})
    return {
        "slug": state.slug,
        "title": title,
        "stage": state.stage,
        "status": state.status,
        "retries": state.retries,
        "stages": stages,
        "transcript": transcript,
    }


def validate_gate(action: str) -> str:
    if action not in _GATE:
        raise ValueError(f"bad action: {action}")
    return action


def authorize(provided: str, expected: str) -> bool:
    """빈 토큰은 절대 승인하지 않는다 (미설정 서버 무단조작 방지)."""
    return bool(expected) and provided == expected


def apply_gate(state: TaskState, action: str) -> TaskState:
    return _GATE[validate_gate(action)](state)
