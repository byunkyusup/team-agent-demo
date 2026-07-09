# AX 전환 멀티 에이전트 팀 — 설계 문서

- **작성일**: 2026-07-09
- **상태**: 승인됨 (브레인스토밍 완료, 구현 계획 대기)
- **기반**: `team-agent-demo` (Claude Code 네이티브 Agent Teams + tmux + Discord 브리지) 확장
- **선행 문서**: [`2026-07-09-team-agent-setup-design.md`](./2026-07-09-team-agent-setup-design.md)

## 1. 목적과 범위

"AX 전환 멀티 에이전트 팀"은 **AX 과제를 입력받아 팀을 소환해 굴리는 재사용 오케스트레이션 레이어**다.
한 부서의 페인포인트를 입력받아 → 진단하고 → AI 해법을 설계·구현해서 → 내재화까지 잇는 엔드투엔드 파이프라인을 담는다.

대상 JD 3줄을 역할로 1:1 매핑한다:
- 사내 AI 에이전트/애플리케이션 개발 → **Builder**
- AX 실행(현업 비효율·요구 발굴 → AI 솔루션 내재화) → **AX Analyst + Solution Architect + Enablement**
- 사내 혁신 리딩(최신 모델·도구 선제 도입) → **Solution Architect + AX Lead**

**성격 (브레인스토밍 확정 사항)**
- 실제로 돌아가는 에이전트 팀 (Claude Code 기반). 개념 산출물 아님.
- 재사용 프레임워크 (특정 부서 1개 고정이 아니라 어떤 AX 과제든 소환).
- production 지향 — 안정성·보안·유지보수·비용 통제가 핵심.
- 기존 `team-agent-demo`를 확장 (신규 구축 아님, 리스크 최소화).

**비범위 (YAGNI)**
- Agent SDK 기반 독립 오케스트레이터 신규 구축 (기존 네이티브 Agent Teams 재활용).
- 완전 자동 파이프라인 (게이트마다 사람 승인 필수).
- 다중 과제 병렬 실행 (한 번에 한 역할, 한 과제).

## 2. 팀 명부 & 역할 정의

기존 원칙 계승: **정의는 비용0, 소환된 팀원만 토큰 소비.**

| 역할 | 소환 단계 | 책임 | 파일 소유 영역 | 기반 |
|---|---|---|---|---|
| **AX Lead** (메인) | 상시 | 과제 접수 → 단계 라우팅 → 승인 게이트 → 산출물 취합 | `reports/` (요약만) | 메인 세션 |
| **AX Analyst** | 1. 진단 | 현업 비효율·요구사항 발굴, 문제 정의서 작성 | `ax/diagnosis/` | 신설 |
| **Solution Architect** | 2. 설계 | AI 해법·아키텍처·PoC 범위·기술스택 결정 | `ax/design/` | 신설 (≈ecc architect) |
| **Builder** | 3. 구현 | 에이전트/워크플로 앱 구현 (TDD) | `src/`, `tests/` | general-purpose + tdd-guide |
| **Reviewer** | 4. 검증 | 코드·보안·품질 리뷰, 게이트 판정 | 읽기전용 → `reports/review/` | code-reviewer |
| **Enablement** | 5. 정착 | 사용문서·온보딩·핸드오버 작성 | `docs/` | doc-updater |

**설계 원칙**
- **단일 산출물 소유** — 각 역할은 자기 디렉터리에만 쓰기 (충돌 방지, 기존 규칙 계승).
- **단계 게이트** — 각 단계 산출물이 다음 단계의 입력. 승인 전엔 다음 역할 미소환.
- **온디맨드** — 진단만 필요한 과제면 Analyst만 소환 후 종료 가능. 전 단계 항상 도는 게 아님.

## 3. 과제 흐름 & 오케스트레이션

```
[입력] Discord !ax <과제>  또는  ax/tasks/<slug>.md
        │
        ▼
   AX Lead 접수 → slug 생성, ax/tasks/<slug>.md 기록 (stage: intake)
        │
   ┌────┴──── 단계 파이프라인 (각 단계 후 게이트) ────┐
   ▼
 [1 진단]  Analyst → ax/diagnosis/<slug>.md
        │ ⛔ 게이트 (!ok / !stop / !skip)
   ▼
 [2 설계]  Architect → ax/design/<slug>.md
        │ ⛔ 게이트
   ▼
 [3 구현]  Builder → src/ + tests/ (TDD)
   ▼
 [4 검증]  Reviewer → reports/review/<slug>.md (통과/반려)
        │ ⛔ 반려 시 3단계 재소환 (최대 2회)
   ▼
 [5 정착]  Enablement → docs/<slug>/
        │
   ▼
 [완료]  Lead → reports/<slug>-summary.md + Discord 회신
```

**핵심**
- **입력 2경로** — 즉석은 Discord `!ax`, 정식 과제는 `ax/tasks/<slug>.md` 파일 큐잉.
- **상태 추적** — `ax/tasks/<slug>.md` 프론트매터 `stage:` 필드에 현재 단계 기록 (재개·감사 가능).
- **게이트마다 정지 (확정)** — 각 단계 산출물을 사람이 `!ok` 하기 전엔 다음 역할을 절대 소환하지 않음. 자동 진행 없음.
- **명령** — `!ax <과제>` 투입 / `!ok` 다음 단계 / `!stop` 중단 / `!skip` 특정 단계 건너뛰기 / `!ax resume <slug>` 재개 / `!peek` 현황.
- **출력 캡처** — `capture-pane` 유휴폴링 방식 계승 (TUI 재그림 회피).

## 4. 디렉터리 구조

기존 구조 보존, `ax/`·`agents/` 2개만 신설, Discord 봇에 명령 추가.

```
team-agent-demo/
├── CLAUDE.md              # 기존 팀규칙 + AX 파이프라인·게이트 규칙 추가
├── agents/                # 신설 2역할 정의 (비용0)
│   ├── ax-analyst.md
│   └── solution-architect.md
├── ax/
│   ├── tasks/<slug>.md    # 과제 큐 + stage 상태
│   ├── diagnosis/<slug>.md
│   └── design/<slug>.md
├── src/  tests/  docs/    # Builder/Enablement 산출물 (기존)
├── reports/               # Reviewer·Lead 요약 (기존)
├── bot/discord_team_bot.py # !ax / !ok / !stop / !skip / !ax resume 명령 추가
├── scripts/start-team-session.sh  # 기존 tmux 런처 재사용
└── docs/                  # specs/ plans/
```

## 5. 에러 처리 · 비용 통제 · 중단 기준

**비용 통제**
- 온디맨드 소환 — 게이트 승인 시에만 다음 역할 소환.
- 단계별 1회 원칙 — 한 번에 한 역할만 활성. Lead는 소환 후 유휴 폴링(capture-pane), 병렬 소환 금지.
- 재시도 상한 — Reviewer 반려 시 Builder 재소환 **최대 2회**. 초과 시 자동 중단 + 사람 에스컬레이션.

**에러 처리**
- 산출물 검증 — 각 역할 완료 시 자기 디렉터리에 산출물 파일이 실제 생성됐는지 Lead가 확인. 없으면 실패 처리 + 사람 알림 (재소환 아님).
- 타임아웃 — capture-pane 유휴폴링이 10분 무응답이면 Lead가 `!stop` 유발 + 알림.
- 게이트 무응답 — 사람이 `!ok/!stop` 안 하면 파이프라인은 대기 (자동 진행 절대 없음). 상태는 `stage:`에 보존, 나중에 `!ax resume`로 재개.

**중단/실패 기준 (명시적)**
- 재시도 2회 초과 / 산출물 미생성 / 타임아웃 / 사람 `!stop` → 파이프라인 정지, 상태 기록, Discord 알림. **조용한 실패(silent failure) 금지.**

**보안 (기존 계승 + 추가)**
- Discord 채널·사용자 화이트리스트, 토큰은 `bot/.env` (gitignore).
- 게이트 승인 명령(`!ok` 등)은 **화이트리스트 사용자만** 실행 가능 (승인 권한 통제).

## 6. 검증 & 테스트 전략

**1. 프레임워크 단위 (결정적 테스트, pytest, 토큰·네트워크 없이 모킹)**
- Discord 봇 명령 파서 — `!ax/!ok/!stop/!skip/!ax resume` 파싱·slugify·화이트리스트 검증.
- 상태 머신 — `stage:` 전이 규칙(순차 전이, 게이트 없이 전이 불가, resume 복원)을 순수 함수로 분리해 테스트. **파이프라인 정확성의 핵심.**
- 산출물 검증 로직 — "역할 완료 시 해당 디렉터리에 파일 존재" 체크.

**2. 통합 — 스모크 테스트 (사람 1회 수행)**
- Claude Code 재시작(Agent Teams 활성) → `bot/.env` 실제 토큰 → tmux 세션 기동 → Discord `!ax "반복 문의 자동 분류·답변 초안"` 투입.
- 각 게이트에서 `!ok` 눌러 5단계 통과 확인, 각 디렉터리 산출물 생성 확인.
- `!stop` / 재시도 상한 / resume 동작 육안 확인.

**3. 레퍼런스 과제 (후보 A) 성공 기준**
- 과제 "반복 문의 자동 분류·답변 초안"(A004 자산 재활용)이 파이프라인을 통과해 `src/`에 "문의 분류 → 답변 초안" 워크플로가 구현되고 `docs/`에 사용법이 나오면 프레임워크 검증 완료.

**커버리지**
- 봇 파서·상태머신·검증로직 등 순수 로직 80% 목표(기존 규칙). tmux·Discord·Agent Teams 상호작용은 스모크 테스트로 커버(단위테스트 부적합).

## 7. 웹 대시보드 (관찰 + 게이트)

Discord로 과제를 지시하면, 브라우저에서 파이프라인 진행과 에이전트들의 협업을 **실시간으로 관찰**하고 게이트를 **버튼으로 제어**하는 로컬 웹 대시보드를 추가한다.

```
브라우저(HTML 대시보드)
   ├─ 폴링으로 상태 읽기 ← 로컬 웹서버(stdlib http.server)
   │      ├─ 파이프라인 상태: ax/tasks/<slug>.md (stage/status/retries)
   │      └─ 에이전트 라이브 활동: tmux capture-pane (Discord 봇과 동일 캡처)
   └─ 게이트 버튼(!ok/!stop/!skip) → POST → 서버가 tmux에 명령 주입
```

- **관찰** — 단계 타임라인 + 현재 역할 + tmux 세션의 에이전트 대화(팀원 간 주고받는 내용)를 주기적으로 갱신 렌더.
- **제어** — 버튼 클릭 → 서버가 tmux에 게이트 명령 주입 → 다음 단계 진행. (정적 HTML만으로는 세션 호출 불가, 로컬 서버 필수.)
- **stdlib 우선** — 서버는 `http.server`로 구현, 신규 의존성 0. Flask 등 미도입.
- **보안** — `127.0.0.1` 바인딩 + 토큰(`DASH_TOKEN`, `.env`). 게이트 POST는 토큰 없으면 거부(승인 권한 통제, Discord 화이트리스트와 동일 취지).
- **프로세스 지속성** — 서버는 tmux 전용 윈도우에서 기동해 터미널 종료와 무관하게 유지. 노트북 닫아도 유지하려면 `caffeinate`(전원 연결 시) 사용. 진짜 24/7 상시가동은 노트북이 아닌 상시 호스트(미니PC/클라우드 VM) 배포가 필요하며 이는 본 범위 밖.

## 7. 열린 항목 (구현 계획에서 확정)

- `agents/ax-analyst.md`, `agents/solution-architect.md` 프롬프트 상세.
- `ax/tasks/<slug>.md` 프론트매터 스키마(`stage`, `retries`, `created`, `owner` 등) 확정.
- 상태 머신 순수 함수의 모듈 위치·인터페이스.
