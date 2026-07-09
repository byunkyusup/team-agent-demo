# bot/ax_state.py
"""AX 파이프라인 상태 머신. 순수 함수, stdlib only, 불변."""
from dataclasses import dataclass, replace

STAGES = ["intake", "diagnosis", "design", "build", "review", "enablement", "done"]
GATED_AFTER = {"diagnosis", "design", "build", "review", "enablement"}
MAX_RETRIES = 2


@dataclass(frozen=True)
class TaskState:
    slug: str
    stage: str
    status: str  # "running" | "awaiting_gate" | "stopped" | "done"
    retries: int = 0


def _next_stage(stage: str) -> str:
    return STAGES[STAGES.index(stage) + 1]


def start(slug: str) -> TaskState:
    return TaskState(slug=slug, stage="diagnosis", status="running", retries=0)


def complete_stage(state: TaskState) -> TaskState:
    if state.status != "running":
        raise ValueError(f"complete_stage requires running, got {state.status}")
    if state.stage in GATED_AFTER:
        return replace(state, status="awaiting_gate")
    return replace(state, status="running")


def _advance(state: TaskState) -> TaskState:
    nxt = _next_stage(state.stage)
    if nxt == "done":
        return replace(state, stage="done", status="done")
    return replace(state, stage=nxt, status="running")


def approve(state: TaskState) -> TaskState:
    if state.status != "awaiting_gate":
        raise ValueError(f"approve requires awaiting_gate, got {state.status}")
    return _advance(state)


def skip(state: TaskState) -> TaskState:
    if state.status not in ("running", "awaiting_gate"):
        raise ValueError(f"skip invalid from {state.status}")
    return _advance(state)


def reject(state: TaskState) -> TaskState:
    if state.stage != "review":
        raise ValueError(f"reject only valid at review, got {state.stage}")
    if state.retries >= MAX_RETRIES:
        return replace(state, status="stopped")
    return replace(state, stage="build", status="running", retries=state.retries + 1)


def stop(state: TaskState) -> TaskState:
    return replace(state, status="stopped")
