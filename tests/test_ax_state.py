# tests/test_ax_state.py
import pytest
from bot import ax_state as s


def test_start_begins_at_diagnosis_running():
    st = s.start("repeat-inquiry-triage")
    assert st.slug == "repeat-inquiry-triage"
    assert st.stage == "diagnosis"
    assert st.status == "running"
    assert st.retries == 0


def test_complete_stage_moves_to_awaiting_gate():
    st = s.complete_stage(s.start("x"))
    assert st.stage == "diagnosis"
    assert st.status == "awaiting_gate"


def test_approve_advances_to_next_stage_running():
    st = s.approve(s.complete_stage(s.start("x")))
    assert st.stage == "design"
    assert st.status == "running"


def test_approve_requires_awaiting_gate():
    with pytest.raises(ValueError):
        s.approve(s.start("x"))  # still running, not gated


def test_full_happy_path_reaches_done():
    st = s.start("x")
    for _ in range(5):  # diagnosis, design, build, review, enablement
        st = s.approve(s.complete_stage(st))
    assert st.stage == "done"
    assert st.status == "done"


def test_transitions_do_not_mutate_input():
    st = s.start("x")
    _ = s.complete_stage(st)
    assert st.status == "running"  # original unchanged


def test_skip_advances_without_completion():
    st = s.skip(s.start("x"))  # skip diagnosis while running
    assert st.stage == "design"
    assert st.status == "running"


def test_reject_within_limit_returns_to_build():
    st = s.TaskState("x", stage="review", status="awaiting_gate", retries=0)
    st = s.reject(st)
    assert st.stage == "build"
    assert st.status == "running"
    assert st.retries == 1


def test_reject_over_limit_stops():
    st = s.TaskState("x", stage="review", status="awaiting_gate", retries=2)
    st = s.reject(st)
    assert st.status == "stopped"


def test_reject_only_valid_at_review():
    with pytest.raises(ValueError):
        s.reject(s.TaskState("x", stage="design", status="awaiting_gate"))


def test_stop_from_any_state():
    assert s.stop(s.start("x")).status == "stopped"
