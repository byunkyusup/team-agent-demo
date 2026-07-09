from bot import ax_commands as c


def test_parse_ax_task():
    cmd = c.parse_command("!ax 반복 문의 자동 분류")
    assert cmd.name == "ax"
    assert cmd.arg == "반복 문의 자동 분류"


def test_parse_ax_resume():
    cmd = c.parse_command("!ax resume repeat-inquiry-triage")
    assert cmd.name == "resume"
    assert cmd.arg == "repeat-inquiry-triage"


def test_parse_bare_gate_commands():
    assert c.parse_command("!ok").name == "ok"
    assert c.parse_command("!stop").name == "stop"
    assert c.parse_command("!skip").name == "skip"
    assert c.parse_command("!peek").name == "peek"


def test_parse_unknown_returns_none():
    assert c.parse_command("hello world") is None
    assert c.parse_command("!frobnicate") is None


def test_slugify_ascii():
    assert c.slugify("Repeat Inquiry Triage") == "repeat-inquiry-triage"


def test_slugify_keeps_korean_and_trims_length():
    out = c.slugify("반복 문의 자동 분류")
    assert out == "반복-문의-자동-분류"
    assert len(c.slugify("a" * 100)) == 40


def test_gate_commands_set():
    assert c.GATE_COMMANDS == frozenset({"ok", "stop", "skip"})
