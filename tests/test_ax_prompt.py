from bot import ax_state as s
from bot import ax_roles


def test_prompt_names_the_stage_role_and_slug():
    st = s.TaskState("repeat-inquiry-triage", stage="diagnosis", status="running")
    prompt = ax_roles.next_prompt_for(st)
    assert "repeat-inquiry-triage" in prompt
    assert "진단" in prompt or "ax-analyst" in prompt.lower()


def test_prompt_for_design_mentions_architect():
    st = s.TaskState("x", stage="design", status="running")
    prompt = ax_roles.next_prompt_for(st)
    assert "설계" in prompt or "architect" in prompt.lower()


def test_prompt_for_build_has_no_dedicated_artifact():
    st = s.TaskState("x", stage="build", status="running")
    prompt = ax_roles.next_prompt_for(st)
    assert "general-purpose" in prompt
    assert "산출물은" not in prompt  # build 단계는 전용 산출물 경로 없음
