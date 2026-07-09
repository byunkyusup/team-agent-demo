# AX 전환 멀티 에이전트 팀 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기존 `team-agent-demo`에 AX 파이프라인(진단→설계→구현→검증→정착)과 게이트마다 사람이 승인하는 오케스트레이션을 얹어, 어떤 AX 과제든 소환해 굴리는 재사용 프레임워크를 만든다.

**Architecture:** 순수 로직(상태 머신·태스크 파일 IO·명령 파서)을 stdlib-only Python 모듈 3개로 분리해 pytest로 결정적 테스트한다. Discord 봇은 이 순수 모듈을 조립만 하고, tmux·capture-pane·화이트리스트 보안은 기존 것을 계승한다. 신설 2역할(AX Analyst / Solution Architect)은 Claude Code 서브에이전트 정의 파일로 추가한다.

**Tech Stack:** Python 3(stdlib + 기존 discord.py/python-dotenv), pytest, tmux, Claude Code 네이티브 Agent Teams, Discord.

## Global Constraints

- **실행 모델**: 모든 서브에이전트(실행자·리뷰어·최종리뷰어)는 **Sonnet**으로 디스패치한다.
- 순수 로직 모듈(`ax_state.py`, `ax_tasks.py`, `ax_commands.py`)은 **stdlib만** 사용. discord/PyYAML 등 신규 의존성 금지 (프로젝트 stdlib-우선 원칙).
- **불변성**: 상태 전이 함수는 기존 객체를 변경하지 않고 새 객체를 반환한다 (`@dataclass(frozen=True)`).
- **게이트마다 정지**: 진단·설계·구현·검증·정착 각 단계 완료 후 `status="awaiting_gate"`가 되며, 사람의 `!ok` 없이는 다음 단계로 전이하지 않는다. 자동 진행 절대 없음.
- **재시도 상한**: 검증(review) 반려 시 구현(build) 재소환 최대 2회(`MAX_RETRIES = 2`). 초과 시 `stopped`로 중단 + 사람 에스컬레이션.
- **조용한 실패 금지**: 잘못된 전이는 `ValueError`로 즉시 실패(fail fast).
- 사용자 대상 설명·요약은 한국어.
- 게이트 승인 명령(`!ok`/`!stop`/`!skip`)은 화이트리스트 사용자만 실행 가능.
- 커밋 메시지 타입: feat/fix/docs/test/refactor/chore.

---

## File Structure

- `bot/ax_state.py` (신설) — 파이프라인 상태 머신. `TaskState` + 전이 함수. 순수, stdlib only.
- `bot/ax_tasks.py` (신설) — `ax/tasks/<slug>.md` 프론트매터 읽기/쓰기, 산출물 경로 규칙. 순수, stdlib only.
- `bot/ax_commands.py` (신설) — Discord 명령 파싱(`!ax/!ok/!stop/!skip/!ax resume/!peek`) + slugify. 순수, stdlib only.
- `bot/discord_team_bot.py` (수정) — 위 3모듈을 조립해 새 명령을 처리. tmux 주입·폴링은 기존 계승.
- `agents/ax-analyst.md` (신설) — 진단 역할 서브에이전트 정의.
- `agents/solution-architect.md` (신설) — 설계 역할 서브에이전트 정의.
- `CLAUDE.md` (수정) — AX 파이프라인·단계 게이트·산출물 영역 규칙 추가.
- `ax/tasks/`, `ax/diagnosis/`, `ax/design/` (신설, `.gitkeep`) — 과제 큐·단계 산출물.
- `tests/test_ax_state.py`, `tests/test_ax_tasks.py`, `tests/test_ax_commands.py` (신설) — 단위 테스트.
- `docs/SMOKE.md` (신설) — 통합 스모크 테스트 체크리스트(사람 1회 수행).

---

## Task 1: 파이프라인 상태 머신 (`bot/ax_state.py`)

**Files:**
- Create: `bot/ax_state.py`
- Test: `tests/test_ax_state.py`

**Interfaces:**
- Consumes: (없음 — 최하위 순수 모듈)
- Produces:
  - `STAGES: list[str] = ["intake","diagnosis","design","build","review","enablement","done"]`
  - `MAX_RETRIES: int = 2`
  - `@dataclass(frozen=True) class TaskState: slug:str; stage:str; status:str; retries:int=0` (status ∈ `"running"|"awaiting_gate"|"stopped"|"done"`)
  - `start(slug: str) -> TaskState` — 진단 단계 running으로 시작
  - `complete_stage(state: TaskState) -> TaskState` — 현재 역할 완료 → `awaiting_gate`
  - `approve(state: TaskState) -> TaskState` — `!ok`: awaiting_gate → 다음 단계 running (enablement 다음은 done)
  - `skip(state: TaskState) -> TaskState` — 현재 단계 건너뛰고 다음 단계 running
  - `reject(state: TaskState) -> TaskState` — review에서 반려: retries<2면 build running(+1), 아니면 stopped
  - `stop(state: TaskState) -> TaskState` — 어느 상태에서든 stopped

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_state.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.ax_state'` (또는 import 에러)

- [ ] **Step 3: Write minimal implementation**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_state.py -v`
Expected: PASS (11 passed)

- [ ] **Step 5: Commit**

```bash
cd /Users/pablo/claude/team-agent-demo
git add bot/ax_state.py tests/test_ax_state.py
git commit -m "feat: AX 파이프라인 상태 머신 (stage 전이·게이트·재시도)"
```

---

## Task 2: 태스크 파일 IO & 산출물 경로 (`bot/ax_tasks.py`)

**Files:**
- Create: `bot/ax_tasks.py`
- Test: `tests/test_ax_tasks.py`

**Interfaces:**
- Consumes: `bot.ax_state.TaskState`
- Produces:
  - `render_task_file(state: TaskState, title: str) -> str` — 프론트매터+본문 문자열 생성
  - `parse_task_file(text: str) -> tuple[TaskState, str]` — (state, title) 복원
  - `write_state(path: str, state: TaskState, title: str) -> None`
  - `read_state(path: str) -> tuple[TaskState, str]`
  - `artifact_path(stage: str, slug: str) -> str | None` — 단계별 기대 산출물 경로 (진단=`ax/diagnosis/<slug>.md`, 설계=`ax/design/<slug>.md`, 검증=`reports/review/<slug>.md`, 그 외 None)

프론트매터 형식(단순 `key: value`, PyYAML 미사용):
```
---
slug: repeat-inquiry-triage
stage: diagnosis
status: running
retries: 0
---
# 과제: 반복 문의 자동 분류·답변 초안
```

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_ax_tasks.py
import pytest
from bot import ax_state as s
from bot import ax_tasks as t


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_tasks.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.ax_tasks'`

- [ ] **Step 3: Write minimal implementation**

```python
# bot/ax_tasks.py
"""ax/tasks/<slug>.md 프론트매터 IO + 단계별 산출물 경로. stdlib only."""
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_tasks.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
cd /Users/pablo/claude/team-agent-demo
git add bot/ax_tasks.py tests/test_ax_tasks.py
git commit -m "feat: AX 태스크 파일 프론트매터 IO + 산출물 경로"
```

---

## Task 3: 명령 파서 & slugify (`bot/ax_commands.py`)

**Files:**
- Create: `bot/ax_commands.py`
- Test: `tests/test_ax_commands.py`

**Interfaces:**
- Consumes: (없음)
- Produces:
  - `@dataclass(frozen=True) class Command: name:str; arg:str=""` (name ∈ `"ax"|"resume"|"ok"|"stop"|"skip"|"peek"`)
  - `slugify(text: str) -> str` — 소문자화, 영숫자/한글 유지, 공백→하이픈, 길이 40 제한
  - `parse_command(content: str) -> Command | None` — 매칭 없으면 None
  - `GATE_COMMANDS: frozenset = frozenset({"ok","stop","skip"})` — 화이트리스트 사용자 전용

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_ax_commands.py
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_commands.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.ax_commands'`

- [ ] **Step 3: Write minimal implementation**

```python
# bot/ax_commands.py
"""Discord 명령 파싱 + slugify. 순수, stdlib only."""
import re
from dataclasses import dataclass

GATE_COMMANDS = frozenset({"ok", "stop", "skip"})
_MAX_SLUG = 40


@dataclass(frozen=True)
class Command:
    name: str
    arg: str = ""


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w가-힣\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text[:_MAX_SLUG].rstrip("-")


def parse_command(content: str) -> Command | None:
    content = content.strip()
    if not content.startswith("!"):
        return None
    if content.startswith("!ax resume "):
        return Command("resume", content[len("!ax resume "):].strip())
    if content.startswith("!ax "):
        return Command("ax", content[len("!ax "):].strip())
    bare = content[1:].strip()
    if bare in ("ok", "stop", "skip", "peek"):
        return Command(bare)
    return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_commands.py -v`
Expected: PASS (7 passed)

- [ ] **Step 5: Commit**

```bash
cd /Users/pablo/claude/team-agent-demo
git add bot/ax_commands.py tests/test_ax_commands.py
git commit -m "feat: AX Discord 명령 파서 + slugify"
```

---

## Task 4: Discord 봇 배선 (`bot/discord_team_bot.py`)

기존 봇에 새 명령을 배선한다. tmux 주입·유휴폴링·`!peek`·화이트리스트는 계승하고, 순수 모듈로 상태를 관리한다. 새 순수 결정 함수 `next_prompt_for(state)`만 단위 테스트하고, Discord 런타임 배선은 스모크 테스트(Task 6)로 검증한다.

**Files:**
- Modify: `bot/discord_team_bot.py`
- Test: `tests/test_ax_prompt.py`

**Interfaces:**
- Consumes: `bot.ax_state`, `bot.ax_tasks`, `bot.ax_commands`
- Produces (봇 내부, 테스트 대상):
  - `next_prompt_for(state: TaskState) -> str` — 현재 stage에 맞는 역할 소환 지시문 생성 (tmux로 주입할 텍스트)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_ax_prompt.py
from bot import ax_state as s
from bot import discord_team_bot as bot


def test_prompt_names_the_stage_role_and_slug():
    st = s.TaskState("repeat-inquiry-triage", stage="diagnosis", status="running")
    prompt = bot.next_prompt_for(st)
    assert "repeat-inquiry-triage" in prompt
    assert "진단" in prompt or "ax-analyst" in prompt.lower()


def test_prompt_for_design_mentions_architect():
    st = s.TaskState("x", stage="design", status="running")
    prompt = bot.next_prompt_for(st)
    assert "설계" in prompt or "architect" in prompt.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_prompt.py -v`
Expected: FAIL — `AttributeError: module 'bot.discord_team_bot' has no attribute 'next_prompt_for'`
(discord/dotenv import 시 환경변수 없어 실패하면 Step 3에서 import 가드로 해결)

- [ ] **Step 3: Modify the bot**

`bot/discord_team_bot.py` 상단 import 아래에 순수 헬퍼와 새 모듈 import를 추가하고, `on_message`에 명령 분기를 배선한다. 모듈 최상위에서 환경변수를 읽던 부분은 테스트 import가 가능하도록 함수 안으로 감싼다.

먼저 파일 맨 위 `load_dotenv()` 직후의 3개 환경변수 읽기 블록을 아래로 교체:

```python
# (기존) TOKEN/ALLOWED_CHANNEL_ID/ALLOWED_USER_IDS 직접 읽기 →
def load_config():
    return {
        "token": os.environ["DISCORD_TOKEN"],
        "channel": int(os.environ["DISCORD_CHANNEL_ID"]),
        "users": {
            int(x) for x in os.environ.get("DISCORD_USER_IDS", "").split(",") if x.strip()
        },
        "session": os.environ.get("TMUX_SESSION", "team-agent"),
    }
```

`authorized()`가 쓰던 전역 상수는 `client.run` 직전에 채운다(파일 하단 `if __name__` 참조). import 시점 부작용 제거가 목적이다.

새 import와 순수 헬퍼 추가(파일 상단, `chunks` 함수 아래):

```python
from bot import ax_state, ax_tasks, ax_commands  # noqa: E402

TASKS_DIR = "ax/tasks"

_STAGE_ROLE = {
    "diagnosis": ("ax-analyst", "진단: 현업 비효율·요구사항을 발굴해 문제정의서를 작성"),
    "design": ("solution-architect", "설계: AI 해법·아키텍처·PoC 범위를 결정"),
    "build": ("general-purpose", "구현: 설계에 따라 src/ + tests/ 를 TDD로 작성"),
    "review": ("code-reviewer", "검증: 코드·보안·품질을 리뷰하고 pass/fail 판정"),
    "enablement": ("doc-updater", "정착: docs/ 에 사용법·온보딩·핸드오버 작성"),
}


def next_prompt_for(state):
    role, desc = _STAGE_ROLE[state.stage]
    artifact = ax_tasks.artifact_path(state.stage, state.slug)
    target = f" 산출물은 `{artifact}` 에 저장." if artifact else ""
    return (
        f"[{role}] 소환. 과제 slug=`{state.slug}`, 단계={state.stage}. "
        f"{desc}.{target} 완료 시 리드에게 완료 보고."
    )
```

`on_message` 안, 기존 `!peek`/`!team` 분기 위에 AX 명령 분기를 추가(전체 교체):

```python
    cmd = ax_commands.parse_command(content)
    if cmd is None:
        return

    if cmd.name in ax_commands.GATE_COMMANDS and CONFIG["users"] and message.author.id not in CONFIG["users"]:
        await message.channel.send("⛔ 게이트 승인 권한이 없습니다.")
        return

    if cmd.name == "peek":
        snap = await loop.run_in_executor(None, tmux_capture)
        tail = "\n".join(snap.splitlines()[-TAIL_LINES:]) or "(empty)"
        await message.channel.send(f"```\n{tail[:DISCORD_LIMIT]}\n```")
        return

    if cmd.name == "ax":
        slug = ax_commands.slugify(cmd.arg)
        state = ax_state.start(slug)
        ax_tasks.write_state(f"{TASKS_DIR}/{slug}.md", state, cmd.arg)
        await _drive(message, loop, state, cmd.arg)
        return

    if cmd.name == "resume":
        state, title = ax_tasks.read_state(f"{TASKS_DIR}/{cmd.arg}.md")
        await message.channel.send(f"▶ 재개: {cmd.arg} (stage={state.stage}, status={state.status})")
        return

    if cmd.name in ("ok", "skip", "stop"):
        await message.channel.send(f"게이트 `{cmd.name}` 접수. `!ax resume <slug>`로 다음 단계 진행하세요.")
        return
```

파이프라인 구동 헬퍼(파일 하단, `on_message` 밖):

```python
async def _drive(message, loop, state, title):
    """현재 running 단계의 역할을 tmux에 주입하고, 유휴까지 폴링 후 게이트에서 정지."""
    prompt = next_prompt_for(state)
    await message.channel.send(f"⏳ [{state.stage}] 소환\n{prompt[:200]}")
    await loop.run_in_executor(None, tmux_send, prompt)

    deadline = time.monotonic() + MAX_WAIT
    last, stable = None, 0
    while time.monotonic() < deadline:
        await asyncio.sleep(POLL_INTERVAL)
        snap = await loop.run_in_executor(None, tmux_capture)
        if snap == last:
            stable += 1
            if stable >= IDLE_CYCLES:
                break
        else:
            stable, last = 0, snap

    artifact = ax_tasks.artifact_path(state.stage, state.slug)
    if artifact and not os.path.exists(artifact):
        await message.channel.send(f"⚠ 산출물 `{artifact}` 미생성 — 실패 처리. 확인 필요.")
        return

    state = ax_state.complete_stage(state)
    ax_tasks.write_state(f"{TASKS_DIR}/{state.slug}.md", state, title)
    if state.status == "awaiting_gate":
        await message.channel.send(f"⛔ [{state.stage}] 완료. `!ok`(다음)/`!stop`(중단)/`!skip`(건너뛰기) 대기 중.")
```

`if __name__ == "__main__":` 블록을 아래로 교체(전역 CONFIG 채우기):

```python
if __name__ == "__main__":
    CONFIG = load_config()
    TMUX_SESSION = CONFIG["session"]
    client.run(CONFIG["token"])
```

그리고 파일 상단에 테스트 import를 위한 안전 기본값 추가(전역 상수 참조 대비):

```python
CONFIG = {"users": set()}  # client.run 직전 load_config()로 교체됨
```

`authorized()`는 `CONFIG`를 참조하도록 수정:

```python
def authorized(message):
    return message.channel.id == CONFIG.get("channel") and (
        not CONFIG.get("users") or message.author.id in CONFIG["users"]
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /Users/pablo/claude/team-agent-demo && python -m pytest tests/test_ax_prompt.py -v`
Expected: PASS (2 passed). 전체도 확인: `python -m pytest -v` → 모든 테스트 PASS.

- [ ] **Step 5: Commit**

```bash
cd /Users/pablo/claude/team-agent-demo
git add bot/discord_team_bot.py tests/test_ax_prompt.py
git commit -m "feat: Discord 봇에 AX 파이프라인 명령·게이트·산출물검증 배선"
```

---

## Task 5: 신설 역할 정의 + 팀 규칙 (`agents/`, `CLAUDE.md`)

**Files:**
- Create: `agents/ax-analyst.md`
- Create: `agents/solution-architect.md`
- Modify: `CLAUDE.md`
- Create: `ax/tasks/.gitkeep`, `ax/diagnosis/.gitkeep`, `ax/design/.gitkeep`, `reports/review/.gitkeep`

이 태스크는 문서/설정이라 단위 테스트 없음. 리뷰로 검증한다.

- [ ] **Step 1: AX Analyst 정의 작성**

```markdown
<!-- agents/ax-analyst.md -->
---
name: ax-analyst
description: AX 진단가. 현업 부서의 비효율·페인포인트를 발굴하고 요구사항을 정의해 문제정의서를 작성한다.
tools: Read, Grep, Glob, Write
---

너는 AX 전환 팀의 진단가다. 주어진 과제(slug)에 대해:

1. 현업 업무 흐름과 비효율(반복·수작업·지연·오류)을 구조화해 파악한다.
2. 핵심 페인포인트를 우선순위화하고, 기대효과(정량·정성)를 제시한다.
3. AI로 해결 가능한 지점과 제약(데이터·보안·조직)을 구분한다.

산출물: `ax/diagnosis/<slug>.md` 하나만 쓴다. 형식:
- ## 현황 / ## 페인포인트(우선순위) / ## 기대효과 / ## AI 해결가능 범위 / ## 제약·리스크
완료 시 리드에게 "진단 완료 + 파일 경로"를 보고한다. 다른 디렉터리는 읽기 전용.
```

- [ ] **Step 2: Solution Architect 정의 작성**

```markdown
<!-- agents/solution-architect.md -->
---
name: solution-architect
description: AX 설계가. 진단 결과를 입력받아 AI 해법·아키텍처·PoC 범위·기술스택을 결정한다.
tools: Read, Grep, Glob, Write
---

너는 AX 전환 팀의 솔루션 아키텍트다. `ax/diagnosis/<slug>.md`를 입력으로:

1. AI 해법 옵션 2~3개를 트레이드오프와 함께 제시하고 하나를 추천한다.
2. 아키텍처(데이터 흐름·구성요소·통합점)와 PoC 범위(YAGNI)를 확정한다.
3. 최신 모델·도구(Claude/OpenAI 등) 선택 근거와 비용·리스크를 명시한다.

산출물: `ax/design/<slug>.md` 하나만 쓴다. 형식:
- ## 해법 옵션·추천 / ## 아키텍처 / ## PoC 범위 / ## 기술스택·모델 / ## 비용·리스크
완료 시 리드에게 "설계 완료 + 파일 경로"를 보고한다. 다른 디렉터리는 읽기 전용.
```

- [ ] **Step 3: CLAUDE.md에 AX 파이프라인 규칙 추가**

`CLAUDE.md` 맨 아래에 아래 섹션을 덧붙인다:

```markdown
## AX 파이프라인 (재사용 오케스트레이션)

과제는 5단계를 순서대로 통과하며, 각 단계 완료 후 사람의 게이트 승인 전엔 다음 역할을 소환하지 않는다.

| 단계 | 역할(subagent) | 산출물 영역 |
|------|----------------|-------------|
| 1 진단 | ax-analyst | `ax/diagnosis/` |
| 2 설계 | solution-architect | `ax/design/` |
| 3 구현 | general-purpose(+tdd-guide) | `src/`, `tests/` |
| 4 검증 | code-reviewer | `reports/review/` |
| 5 정착 | doc-updater | `docs/` |

- 상태는 `ax/tasks/<slug>.md` 프론트매터 `stage/status/retries`로 관리(재개·감사).
- 게이트: 각 단계 완료 → `awaiting_gate`. `!ok`(다음)/`!stop`(중단)/`!skip`(건너뛰기).
- 재시도 상한: 검증 반려 시 구현 재소환 최대 2회. 초과 시 중단 + 사람 알림.
- 산출물 검증: 단계 완료 시 산출물 파일이 실제 생성됐는지 확인. 없으면 실패 처리(조용한 실패 금지).
```

- [ ] **Step 4: 디렉터리 스캐폴딩**

```bash
cd /Users/pablo/claude/team-agent-demo
mkdir -p ax/tasks ax/diagnosis ax/design reports/review
touch ax/tasks/.gitkeep ax/diagnosis/.gitkeep ax/design/.gitkeep reports/review/.gitkeep
```

- [ ] **Step 5: Commit**

```bash
cd /Users/pablo/claude/team-agent-demo
git add agents/ CLAUDE.md ax/ reports/review/.gitkeep
git commit -m "feat: AX 신설 역할(analyst/architect) + 파이프라인 팀규칙 + 디렉터리"
```

---

## Task 6: 레퍼런스 과제 시드 + 스모크 테스트 문서 (`docs/SMOKE.md`)

**Files:**
- Create: `docs/SMOKE.md`
- Create: `ax/tasks/repeat-inquiry-triage.md`

통합(tmux·Discord·Agent Teams)은 단위 테스트 부적합 → 사람이 1회 수행하는 체크리스트로 검증한다.

- [ ] **Step 1: 레퍼런스 과제 시드 파일 작성**

```markdown
<!-- ax/tasks/repeat-inquiry-triage.md -->
---
slug: repeat-inquiry-triage
stage: intake
status: awaiting_gate
retries: 0
---
# 과제: 반복 문의 자동 분류·답변 초안
현업의 반복 문의를 자동 분류하고 답변 초안을 생성하는 워크플로. A004 partner-desk 자산 재활용.
```

- [ ] **Step 2: 스모크 테스트 체크리스트 작성**

```markdown
<!-- docs/SMOKE.md -->
# AX 팀 스모크 테스트 (사람 1회 수행)

전제: Claude Code 재시작으로 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` 활성, `bot/.env` 실제 토큰/채널ID 작성.

1. `python -m pytest -v` → 모든 단위 테스트 PASS 확인.
2. `bash scripts/start-team-session.sh` → tmux 세션 `team-agent` 기동.
3. `bot/` venv에서 `python discord_team_bot.py` 봇 기동.
4. Discord에서 `!ax 반복 문의 자동 분류·답변 초안` 투입.
   - [ ] `⏳ [diagnosis] 소환` 메시지 확인
   - [ ] ax-analyst가 `ax/diagnosis/repeat-inquiry-triage.md` 생성 확인
   - [ ] `⛔ [diagnosis] 완료 ... 대기 중` 게이트 메시지 확인
5. `!ax resume repeat-inquiry-triage` → 다음 단계(design) 진행 확인.
   - [ ] `ax/design/repeat-inquiry-triage.md` 생성 확인
6. 게이트마다 `!ok`/`resume`로 build→review→enablement까지 통과.
   - [ ] `src/`·`tests/`·`reports/review/`·`docs/` 산출물 생성 확인
7. 권한 없는 사용자로 `!ok` → `⛔ 게이트 승인 권한이 없습니다` 확인.
8. `!stop` → 파이프라인 정지 + 상태 파일 `status: stopped` 확인.
9. (선택) review 반려 2회 초과 → 자동 중단 + 알림 확인.
```

- [ ] **Step 3: Commit**

```bash
cd /Users/pablo/claude/team-agent-demo
git add docs/SMOKE.md ax/tasks/repeat-inquiry-triage.md
git commit -m "docs: 레퍼런스 과제 시드 + 스모크 테스트 체크리스트"
```

---

## Self-Review

**Spec coverage:**
- §2 팀 명부 → Task 5(역할 정의) + Task 4(_STAGE_ROLE 매핑) ✓
- §3 과제 흐름·게이트·명령 → Task 1(상태머신) + Task 3(명령) + Task 4(배선) ✓
- §4 디렉터리 → Task 5(스캐폴딩) ✓
- §5 비용·에러·중단(재시도 상한·산출물검증·게이트무응답·조용한실패금지·보안) → Task 1(reject/MAX_RETRIES) + Task 4(산출물검증·게이트권한) ✓
- §6 검증(단위·스모크·레퍼런스) → Task 1~4(단위) + Task 6(스모크·레퍼런스) ✓
- §7 열린항목(프롬프트·프론트매터스키마·상태머신위치) → Task 5·2·1에서 확정 ✓

**Placeholder scan:** TBD/TODO 없음. 모든 코드 스텝에 실제 코드 포함. ✓

**Type consistency:** `TaskState(slug/stage/status/retries)` 전 태스크 일관. `artifact_path`/`slugify`/`parse_command`/`next_prompt_for` 시그니처 Task 간 일치. `GATE_COMMANDS`·`CONFIG` 참조 일관. ✓

**Note:** `from bot import ...` import가 동작하려면 리포 루트에서 pytest 실행 필요(`tests/`가 `bot` 패키지를 형제로 봄). `bot/__init__.py`가 없으면 Task 1 Step 2에서 import 실패할 수 있음 → 그 경우 `bot/__init__.py`(빈 파일)를 추가하고 Task 1 커밋에 포함한다.
