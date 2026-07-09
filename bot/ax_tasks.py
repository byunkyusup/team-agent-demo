"""ax/tasks/<slug>.md 프론트매터 IO + 단계별 산출물 경로. stdlib only."""
from __future__ import annotations

from bot.ax_state import TaskState

_ARTIFACTS = {
    "diagnosis": "ax/diagnosis/{slug}.md",
    "design": "ax/design/{slug}.md",
    "review": "reports/review/{slug}.md",
}


def render_task_file(state: TaskState, title: str) -> str:
    return (
        "---\n"
        f"slug: {state.slug}\n"
        f"stage: {state.stage}\n"
        f"status: {state.status}\n"
        f"retries: {state.retries}\n"
        "---\n"
        f"# 과제: {title}\n"
    )


def parse_task_file(text: str) -> tuple[TaskState, str]:
    if not text.startswith("---\n"):
        raise ValueError("프론트매터 없음")
    _, fm, body = text.split("---\n", 2)
    fields = {}
    for line in fm.strip().splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    state = TaskState(
        slug=fields["slug"],
        stage=fields["stage"],
        status=fields["status"],
        retries=int(fields["retries"]),
    )
    title = body.strip()
    if title.startswith("# 과제:"):
        title = title[len("# 과제:"):].strip()
    return state, title


def write_state(path: str, state: TaskState, title: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(render_task_file(state, title))


def read_state(path: str) -> tuple[TaskState, str]:
    with open(path, encoding="utf-8") as f:
        return parse_task_file(f.read())


def artifact_path(stage: str, slug: str) -> str | None:
    template = _ARTIFACTS.get(stage)
    return template.format(slug=slug) if template else None
