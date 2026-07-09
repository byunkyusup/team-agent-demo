import pytest

from bot import ax_state as s
from dashboard import state_view as v


def test_build_payload_core_fields():
    text = "---\nslug: x\nstage: design\nstatus: running\nretries: 1\n---\n# 과제: 제목\n"
    p = v.build_state_payload(text, "transcript line")
    assert p["slug"] == "x"
    assert p["stage"] == "design"
    assert p["status"] == "running"
    assert p["retries"] == 1
    assert p["title"] == "제목"
    assert p["transcript"] == "transcript line"


def test_build_payload_stage_marks():
    text = "---\nslug: x\nstage: design\nstatus: running\nretries: 0\n---\n# 과제: 제목\n"
    p = v.build_state_payload(text, "")
    marks = {st["name"]: st["mark"] for st in p["stages"]}
    assert marks["diagnosis"] == "done"
    assert marks["design"] == "current"
    assert marks["build"] == "pending"


def test_validate_gate_accepts_known():
    assert v.validate_gate("ok") == "ok"
    assert v.validate_gate("stop") == "stop"
    assert v.validate_gate("skip") == "skip"


def test_validate_gate_rejects_unknown():
    with pytest.raises(ValueError):
        v.validate_gate("frob")


def test_authorize_matches_nonempty_token():
    assert v.authorize("secret", "secret") is True
    assert v.authorize("nope", "secret") is False
    assert v.authorize("", "") is False  # 빈 토큰은 절대 승인하지 않음


def test_apply_gate_ok_approves():
    st = s.TaskState("x", stage="diagnosis", status="awaiting_gate")
    out = v.apply_gate(st, "ok")
    assert out.stage == "design"
    assert out.status == "running"


def test_apply_gate_stop():
    st = s.TaskState("x", stage="design", status="awaiting_gate")
    assert v.apply_gate(st, "stop").status == "stopped"


def test_apply_gate_skip_advances():
    st = s.TaskState("x", stage="diagnosis", status="awaiting_gate")
    out = v.apply_gate(st, "skip")
    assert out.stage == "design"
    assert out.status == "running"
