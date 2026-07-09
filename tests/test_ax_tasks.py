from bot import ax_state as s
from bot import ax_tasks as t

import pytest


def test_render_then_parse_roundtrip():
    st = s.TaskState("repeat-inquiry-triage", stage="design", status="running", retries=1)
    text = t.render_task_file(st, "반복 문의 자동 분류·답변 초안")
    got, title = t.parse_task_file(text)
    assert got == st
    assert title == "반복 문의 자동 분류·답변 초안"


def test_render_starts_with_frontmatter():
    text = t.render_task_file(s.start("x"), "제목")
    assert text.startswith("---\n")
    assert "slug: x" in text
    assert "stage: diagnosis" in text


def test_parse_rejects_missing_frontmatter():
    with pytest.raises(ValueError):
        t.parse_task_file("# 그냥 본문뿐")


def test_write_then_read_state(tmp_path):
    p = tmp_path / "x.md"
    st = s.TaskState("x", stage="review", status="awaiting_gate", retries=2)
    t.write_state(str(p), st, "제목")
    got, title = t.read_state(str(p))
    assert got == st
    assert title == "제목"


def test_artifact_path_per_stage():
    assert t.artifact_path("diagnosis", "x") == "ax/diagnosis/x.md"
    assert t.artifact_path("design", "x") == "ax/design/x.md"
    assert t.artifact_path("review", "x") == "reports/review/x.md"
    assert t.artifact_path("intake", "x") is None
