"""AX 단계별 역할 소환 지시문 생성. 순수, stdlib only (봇·대시보드 공유)."""
from __future__ import annotations

from bot import ax_tasks
from bot.ax_state import TaskState

_STAGE_ROLE = {
    "diagnosis": ("ax-analyst", "진단: 현업 비효율·요구사항을 발굴해 문제정의서를 작성"),
    "design": ("solution-architect", "설계: AI 해법·아키텍처·PoC 범위를 결정"),
    "build": ("general-purpose", "구현: 설계에 따라 src/ + tests/ 를 TDD로 작성"),
    "review": ("code-reviewer", "검증: 코드·보안·품질을 리뷰하고 pass/fail 판정"),
    "enablement": ("doc-updater", "정착: docs/ 에 사용법·온보딩·핸드오버 작성"),
}


def next_prompt_for(state: TaskState) -> str:
    role, desc = _STAGE_ROLE[state.stage]
    artifact = ax_tasks.artifact_path(state.stage, state.slug)
    target = f" 산출물은 `{artifact}` 에 저장." if artifact else ""
    return (
        f"[{role}] 소환. 과제 slug=`{state.slug}`, 단계={state.stage}. "
        f"{desc}.{target} 완료 시 리드에게 완료 보고."
    )
