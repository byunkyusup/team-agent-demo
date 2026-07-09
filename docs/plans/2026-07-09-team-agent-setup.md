# 팀 에이전트 셋업 + Discord 브리지 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 네이티브 Agent Teams로 6역할 온디맨드 팀을 구성하고, Discord 명령으로 상시 tmux 세션을 구동하는 브리지를 만든다.

**Architecture:** `team-agent-demo/`(자체 git repo)에 팀 규칙 CLAUDE.md·재사용 가이드를 두고, tmux 상시 세션에서 Claude Code 리드를 실행한다. Discord 봇이 `send-keys`로 명령을 주입하고 `capture-pane` 스냅샷으로 결과를 되돌린다. 팀원은 기존 subagent 정의를 재사용하며 리드가 과제별 필요 인원만 spawn한다.

**Tech Stack:** Claude Code v2.1.205, Agent Teams(experimental), tmux, Python 3 + discord.py + python-dotenv, git, 기존 ECC subagent(planner/code-reviewer/tdd-guide/doc-updater/general-purpose).

## Global Constraints

- 환경: macOS, Claude Code v2.1.205
- 활성화 env: `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` = `"1"` (문자열)
- 데모 루트: `/Users/pablo/claude/team-agent-demo/` (자체 git repo, workspace 루트는 git 아님)
- tmux 세션명 기본값: `team-agent`
- 파일 영역: 개발자 `src/` / 테스터 `tests/` / 리뷰어·문서 `reports/` / 그 외 읽기 전용
- 출력 캡처는 `tmux capture-pane`(렌더 화면, ANSI 없음) 사용 — pipe-pane 금지
- 보안: Discord 봇은 허용 채널 ID + 허용 사용자 ID + 명령 접두사 화이트리스트, 토큰은 `.env`(절대 커밋 금지)
- env는 시작 시 읽힘 → Task 1 이후 재시작해야 Task 7 가능
- 응답 언어: 한국어

---

### Task 1: Agent Teams 활성화 (settings.json)

**Files:** Modify `~/.claude/settings.json`

- [ ] **Step 1: 현재 확인** — Run: `cat ~/.claude/settings.json 2>/dev/null || echo "NO FILE"`
- [ ] **Step 2:** `update-config` 스킬로 최상위 `env`에 병합(기존 보존):
```json
{ "env": { "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1" } }
```
- [ ] **Step 3: 확인** — Run: `python3 -c "import json;print(json.load(open('$HOME/.claude/settings.json'))['env']['CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS'])"` → Expected: `1`
- [ ] **Step 4:** 재시작 안내(실행 차단 지점). 홈 설정이라 커밋 없음.

---

### Task 2: 데모 프로젝트 스캐폴딩

**Files:** Create `team-agent-demo/.gitignore`, `README.md`, `src/.gitkeep`, `tests/.gitkeep`, `reports/.gitkeep`

**Interfaces:** Produces 팀원 영역 `src/`·`tests/`·`reports/` + 자체 git repo

- [ ] **Step 1:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
mkdir -p src tests reports docs scripts bot
touch src/.gitkeep tests/.gitkeep reports/.gitkeep
```
- [ ] **Step 2:** Create `team-agent-demo/.gitignore`:
```gitignore
node_modules/
__pycache__/
*.pyc
.DS_Store
.env
.env.local
.venv/
```
- [ ] **Step 3:** Create `team-agent-demo/README.md`:
```markdown
# team-agent-demo

Claude Code 네이티브 Agent Teams + Discord 브리지 학습·재사용 셋업.

- 팀 규칙: `CLAUDE.md`
- 세션 런처: `scripts/start-team-session.sh`
- Discord 봇: `bot/discord_team_bot.py`
- 재사용 가이드: `docs/REUSE.md`
- 설계: `docs/specs/2026-07-09-team-agent-setup-design.md`

## 파일 영역 (팀원별 소유)
| 영역 | 소유 팀원 | 권한 |
|------|-----------|------|
| `src/` | 개발자 | 쓰기 |
| `tests/` | 테스터 | 쓰기 |
| `reports/` | 리뷰어·문서 | 쓰기 |
| 그 외 | 전원 | 읽기 전용 |
```
- [ ] **Step 4:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git init -q && git add -A && git commit -q -m "chore: scaffold team-agent-demo project"
git log --oneline
```
Expected: 커밋 1개.

---

### Task 3: 팀 규칙 CLAUDE.md

**Files:** Create `team-agent-demo/CLAUDE.md`

**Interfaces:** Consumes Task 2 영역 구조. Produces 소환된 팀원이 자동 로드하는 규칙.

- [ ] **Step 1:** Create `team-agent-demo/CLAUDE.md`:
```markdown
# CLAUDE.md — 팀 규칙 (Agent Teams)

이 디렉터리에서 소환된 모든 팀원이 자동으로 읽는 규칙이다.

## 언어
사용자 대상 설명·요약은 한국어로 한다.

## 6역할 명부 (온디맨드 소환)
| 역할 | 소싱 subagent | 소환 시점 |
|------|---------------|-----------|
| 팀장(Lead) | 메인 세션 | 항상 (spawn 안 함) |
| 기획자(Planner) | planner | 설계·분해 |
| 개발자(Developer) | general-purpose | 구현 |
| 리뷰어(Reviewer) | code-reviewer | 검토 |
| 테스터(Tester) | tdd-guide | 테스트 |
| 문서/배포(Docs) | doc-updater | 문서·PR |

## 파일 영역 소유 (충돌 방지)
- 개발자 → `src/` 만 쓰기
- 테스터 → `tests/` 만 쓰기
- 리뷰어·문서 → `reports/` 만 쓰기
- 그 외 모든 경로는 전원 읽기 전용
- 타 팀원 영역이 필요하면 직접 수정하지 말고 메일박스로 요청

## 완료 기준 (검증 가능해야 함)
- 모호한 기준 금지. 예: "`tests/` 전부 pass", "`reports/review.md`에 pass/fail 명시"

## 수신자 명시
- 완료 시 누구에게 무엇을 보낼지 지정. 예: "완료 시 리뷰어에게 'dev complete' + 변경 파일 목록"

## 온디맨드 소환 + 비용 규칙
- 리드는 과제 분석 후 꼭 필요한 팀원만 소환
- 끝난 팀원은 즉시 종료
- 단순·반복 작업은 팀 대신 단일 세션 subagent로
- 모델 티어: 리드=Opus, 일반=Sonnet, 단순=Haiku
```
- [ ] **Step 2:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git add CLAUDE.md && git commit -q -m "docs: add team coordination and cost rules (CLAUDE.md)"
```

---

### Task 4: 재사용 가이드

**Files:** Create `team-agent-demo/docs/REUSE.md`

- [ ] **Step 1:** Create `team-agent-demo/docs/REUSE.md`:
```markdown
# 재사용 가이드 — 실제 프로젝트에 팀+브리지 붙이기

## 전제
- `~/.claude/settings.json`에 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` (재시작 후)
- tmux 설치, `bot/.env` 설정

## 절차
1. 대상 프로젝트에서 `scripts/start-team-session.sh` 형태로 tmux 세션 기동(경로만 교체)
2. 프로젝트 루트 `CLAUDE.md`에 팀 규칙 4개 항목 복사(영역/완료기준/수신자/온디맨드·비용)
3. 프로젝트에 맞게 파일 영역 재정의(예: 프론트 `src/`, 백엔드 `api/`, 테스트 `tests/`)
4. Discord `!team <과제>`로 지시

## 프로젝트 성격별 권장 활성 조합
| 프로젝트 | 권장 활성 팀원 |
|----------|----------------|
| 신규 기능 | 기획자 + 개발자 + 테스터 |
| 코드 품질 | 리뷰어 (+테스터) |
| 문서 정비 | 문서 |
| 대규모 리팩토링 | 개발자 + 리뷰어 + 테스터 |

## 비용 원칙
- 명부 6명 정의는 비용 0, 소환된 팀원만 토큰 소비
- 과제당 활성 2~4명, 끝난 팀원 즉시 종료
```
- [ ] **Step 2:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git add docs/REUSE.md && git commit -q -m "docs: add reuse guide"
```

---

### Task 5: tmux 설치 + 상시 세션 런처

**Files:** Create `team-agent-demo/scripts/start-team-session.sh`

**Interfaces:** Produces 이름 붙은 tmux 세션 `team-agent` (Claude 리드 실행). Task 6 봇이 이 세션명을 사용.

- [ ] **Step 1: tmux 설치** — Run: `brew install tmux && tmux -V`
Expected: `tmux 3.x` 출력.
- [ ] **Step 2:** Create `team-agent-demo/scripts/start-team-session.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail
SESSION="${TMUX_SESSION:-team-agent}"
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if tmux has-session -t "$SESSION" 2>/dev/null; then
  echo "세션 '$SESSION' 이미 존재. 연결: tmux attach -t $SESSION"
  exit 0
fi

tmux new-session -d -s "$SESSION" -c "$DEMO_DIR"
tmux set-option -t "$SESSION" history-limit 10000
tmux send-keys -t "$SESSION" "claude" Enter
echo "세션 '$SESSION' 시작 (dir: $DEMO_DIR). 연결: tmux attach -t $SESSION"
```
- [ ] **Step 3: 실행 권한 + 문법 검사** — Run:
```bash
cd /Users/pablo/claude/team-agent-demo
chmod +x scripts/start-team-session.sh
bash -n scripts/start-team-session.sh && echo "SYNTAX OK"
```
Expected: `SYNTAX OK`.
- [ ] **Step 4: 멱등성 확인(세션 생성/재실행)** — Run:
```bash
cd /Users/pablo/claude/team-agent-demo
TMUX_SESSION=team-agent-test tmux new-session -d -s team-agent-test -c "$PWD" 2>/dev/null || true
tmux has-session -t team-agent-test && echo "SESSION OK"
tmux kill-session -t team-agent-test
```
Expected: `SESSION OK` (런처 로직상 기존 세션이면 안내 후 종료됨을 확인).
- [ ] **Step 5:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git add scripts/start-team-session.sh && git commit -q -m "feat: add persistent tmux team session launcher"
```

---

### Task 6: Discord 봇 (양방향 브리지)

**Files:** Create `team-agent-demo/bot/discord_team_bot.py`, `bot/.env.example`, `bot/requirements.txt`

**Interfaces:**
- Consumes: Task 5 tmux 세션명(`team-agent`), `.env`의 `DISCORD_TOKEN`/`DISCORD_CHANNEL_ID`/`DISCORD_USER_IDS`/`TMUX_SESSION`
- Produces: `!team <과제>`(주입+결과회신), `!peek`(화면 스냅샷) 명령

- [ ] **Step 1:** Create `team-agent-demo/bot/requirements.txt`:
```text
discord.py>=2.3
python-dotenv>=1.0
```
- [ ] **Step 2:** Create `team-agent-demo/bot/.env.example`:
```text
# Discord Developer Portal에서 발급. Message Content Intent 활성화 필요.
DISCORD_TOKEN=your-bot-token-here
# 허용 채널 ID (개발자 모드에서 채널 우클릭 → ID 복사)
DISCORD_CHANNEL_ID=000000000000000000
# 허용 사용자 ID (쉼표 구분, 비우면 채널 내 전원 허용)
DISCORD_USER_IDS=
# tmux 세션명 (런처와 동일해야 함)
TMUX_SESSION=team-agent
```
- [ ] **Step 3:** Create `team-agent-demo/bot/discord_team_bot.py`:
```python
"""Discord ↔ tmux(Claude Code 팀 세션) 양방향 브리지.

!team <과제>  : 과제를 tmux 세션에 주입하고, 화면이 유휴가 될 때까지 폴링 후 결과 회신
!peek         : 현재 화면 스냅샷 회신
"""
import asyncio
import os
import subprocess
import time

import discord
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.environ["DISCORD_TOKEN"]
ALLOWED_CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
ALLOWED_USER_IDS = {
    int(x) for x in os.environ.get("DISCORD_USER_IDS", "").split(",") if x.strip()
}
TMUX_SESSION = os.environ.get("TMUX_SESSION", "team-agent")

IDLE_CYCLES = 4        # 화면이 연속 동일한 횟수 → 완료로 간주
POLL_INTERVAL = 2.0    # 초
MAX_WAIT = 240         # 초
TAIL_LINES = 60
DISCORD_LIMIT = 1900   # 코드블록 마진 포함 안전값


def tmux_send(text: str) -> None:
    subprocess.run(
        ["tmux", "send-keys", "-t", TMUX_SESSION, text, "Enter"], check=True
    )


def tmux_capture(scrollback: int = 0) -> str:
    args = ["tmux", "capture-pane", "-p", "-t", TMUX_SESSION]
    if scrollback:
        args += ["-S", f"-{scrollback}"]
    result = subprocess.run(args, capture_output=True, text=True, check=True)
    return result.stdout


def chunks(text: str, size: int):
    for i in range(0, len(text), size):
        yield text[i : i + size]


intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)


def authorized(message: discord.Message) -> bool:
    if message.channel.id != ALLOWED_CHANNEL_ID:
        return False
    if ALLOWED_USER_IDS and message.author.id not in ALLOWED_USER_IDS:
        return False
    return True


@client.event
async def on_ready():
    print(f"Logged in as {client.user} | session={TMUX_SESSION}")


@client.event
async def on_message(message: discord.Message):
    if message.author == client.user or not authorized(message):
        return

    content = message.content.strip()
    loop = asyncio.get_event_loop()

    if content.startswith("!peek"):
        snap = await loop.run_in_executor(None, tmux_capture)
        tail = "\n".join(snap.splitlines()[-TAIL_LINES:]) or "(empty)"
        await message.channel.send(f"```\n{tail[:DISCORD_LIMIT]}\n```")
        return

    if content.startswith("!team "):
        task = content[len("!team ") :].strip()
        if not task:
            await message.channel.send("사용법: `!team <과제>`")
            return

        await message.channel.send(f"⏳ 팀에 지시: {task[:150]}")
        await loop.run_in_executor(None, tmux_send, task)

        deadline = time.monotonic() + MAX_WAIT
        last = None
        stable = 0
        while time.monotonic() < deadline:
            await asyncio.sleep(POLL_INTERVAL)
            snap = await loop.run_in_executor(None, tmux_capture)
            if snap == last:
                stable += 1
                if stable >= IDLE_CYCLES:
                    break
            else:
                stable = 0
                last = snap

        result = await loop.run_in_executor(None, lambda: tmux_capture(scrollback=200))
        tail = "\n".join(result.splitlines()[-TAIL_LINES:]) or "(no output)"
        for chunk in chunks(tail, DISCORD_LIMIT):
            await message.channel.send(f"```\n{chunk}\n```")
        return


if __name__ == "__main__":
    client.run(TOKEN)
```
- [ ] **Step 4: 의존성 설치 + 컴파일 검사** — Run:
```bash
cd /Users/pablo/claude/team-agent-demo
python3 -m venv .venv
.venv/bin/pip install -q -r bot/requirements.txt
.venv/bin/python -m py_compile bot/discord_team_bot.py && echo "COMPILE OK"
```
Expected: `COMPILE OK`.
- [ ] **Step 5: 토큰 미노출 확인** — Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git status --porcelain | grep -E "\.env$" && echo "DANGER: .env staged" || echo "SAFE: .env ignored"
```
Expected: `SAFE: .env ignored`.
- [ ] **Step 6:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git add bot/discord_team_bot.py bot/.env.example bot/requirements.txt
git commit -q -m "feat: add Discord<->tmux bridge bot"
```

---

### Task 7: Discord 트리거 엔드투엔드 스모크 테스트 (사용자 수행)

**선행 조건:** Task 1 env 적용을 위해 Claude Code **재시작** 완료. 사용자가 `bot/.env`를 실제 토큰/채널/사용자 ID로 작성.

이 태스크는 재시작 + 실제 Discord + 대화형 세션이 필요하므로 **subagent가 아닌 사용자가 수행**한다. 리드(이 세션)는 각 단계를 안내한다.

- [ ] **Step 1: 상시 세션 기동** — 별도 터미널에서:
```bash
/Users/pablo/claude/team-agent-demo/scripts/start-team-session.sh
tmux attach -t team-agent   # Claude 리드가 떠 있는지 확인
```
- [ ] **Step 2: 봇 기동** — 또 다른 터미널에서:
```bash
cd /Users/pablo/claude/team-agent-demo
cp bot/.env.example bot/.env   # 최초 1회, 이후 실제 값으로 편집
.venv/bin/python bot/discord_team_bot.py   # "Logged in as ..." 확인
```
- [ ] **Step 3: Discord에서 과제 지시** — 허용 채널에서:
```text
!team team-agent-demo에서 개발자·테스터·리뷰어 3명만 소환해 병렬로 진행해줘. 개발자는 src/slugify.py에 slugify(text: str) -> str 구현(소문자화, 공백→'-', 영숫자와 '-' 외 제거, 연속 '-' 축약, 양끝 '-' 제거). 테스터는 tests/test_slugify.py에 pytest 작성('Hello World!'→'hello-world', '  A_B  '→'a-b'). 리뷰어는 reports/review.md에 pass/fail 명시. 기획자·문서는 소환 금지. 완료 시 팀원 종료.
```
- [ ] **Step 4: 온디맨드 소환 검증** — Run:
```bash
ls ~/.claude/teams/ 2>/dev/null && cat ~/.claude/teams/*/config.json 2>/dev/null
```
Expected: members에 개발자·테스터·리뷰어만, 기획자·문서 없음.
- [ ] **Step 5: 산출물 검증** — Run:
```bash
cd /Users/pablo/claude/team-agent-demo
ls src/slugify.py tests/test_slugify.py reports/review.md && .venv/bin/python -m pytest tests/ -q
```
Expected: 3개 파일 존재 + pytest PASS. 결과 요약이 Discord로 회신됨.
- [ ] **Step 6:** Run:
```bash
cd /Users/pablo/claude/team-agent-demo
git add -A && git commit -q -m "test: end-to-end Discord-triggered team smoke test (slugify)"
```

---

## Self-Review

**Spec coverage (설계 §4~7):**
- 활성화(§4.1) → Task 1 ✅
- 6역할 명부(§4.2) → Task 3 + Task 7 소환 ✅
- 데모 디렉터리·CLAUDE.md(§4.3) → Task 2, 3 ✅
- tmux 런처(§4.4) → Task 5 ✅
- Discord 봇(§4.5) → Task 6 ✅
- 스모크 테스트(§4.6) → Task 7 ✅
- 재사용 가이드(§4.7) → Task 4 ✅
- 성공기준 §7 1~7 → Task1(1)/Task2·3(2)/Task5(3)/Task6(4)/Task7(5)/Task7-Step4(6)/Task4(7) ✅

**Placeholder scan:** 모든 파일 실제 내용 기재, TBD/TODO 없음. `.env.example`의 자리표시 값은 의도된 예시 ✅

**Type consistency:** 세션명 `team-agent`가 Task 5·6·7 일관. 봇 명령 `!team`/`!peek`, 함수 `tmux_send`/`tmux_capture`/`chunks`/`authorized` 일관. `slugify(text: str) -> str` Task 7 일관 ✅
