# 팀 에이전트 셋업 설계 (Native Agent Teams + Discord 브리지)

- **작성일**: 2026-07-09
- **환경**: macOS, Claude Code v2.1.205

## 1. 목적

Claude Code 네이티브 **Agent Teams**로 **역할 분리 · 병렬 실행 · 맥락 유지**를 구현하고,
**Discord에서 명령을 내리면 상시 팀 세션이 실행**되도록 하는 재사용 셋업을 만든다.

## 2. 아키텍처

두 레이어로 구성한다.

**레이어 1 — 팀 (Agent Teams)**
- tmux 세션 안에서 Claude Code 리드가 상시 실행 (`team-agent-demo`)
- 6역할 명부를 정의하고, 리드가 과제별로 필요한 팀원만 온디맨드 소환
- tmux 세션 내부라 `teammateMode: "auto"`가 자동으로 분할 화면 모드가 됨 (팀원이 별도 pane)

**레이어 2 — Discord 브리지 (tmux ↔ Discord 양방향)**
```
Discord 채널 (!team <과제>)
   │  입력: 봇이 tmux send-keys로 세션에 주입
   ▼
tmux 세션 "team-agent" ── Claude Code 리드
   │  출력: 봇이 capture-pane 스냅샷을 읽어 되돌림
   ▼
Discord 채널 (결과 게시)
```

## 3. 범위

**포함**
- 네이티브 Agent Teams 활성화
- 6역할 명부 정의 (온디맨드 소환)
- 격리된 데모 디렉터리 + 팀 규칙 CLAUDE.md
- tmux 설치 + 상시 세션 런처
- Discord 봇 (양방향 브리지, 보안 화이트리스트)
- Discord 트리거 엔드투엔드 스모크 테스트
- 재사용 가이드

**제외 (이후)**
- 스마트폰 앱 원격 제어
- 웹훅/Stop-hook 기반 푸시 (v1은 폴링)

## 4. 구성 요소

### 4.1 활성화
- `~/.claude/settings.json`의 `env`에 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: "1"` (`update-config` 스킬)
- `teammateMode`는 기본값 `"auto"` (tmux 세션 안이면 분할 화면 자동)
- ⚠️ env는 Claude Code 시작 시 읽힘 → 편집 후 재시작 필요

### 4.2 6역할 명부 (1 리드 + 5 스페셜리스트)
정의만 하는 것은 비용 0. 실제 소환된 팀원만 토큰 소비.

| # | 역할 | 소싱 | 소환 시점 |
|---|------|------|-----------|
| 1 | 팀장(Lead) | 메인 세션 | 항상 (spawn 안 함) |
| 2 | 기획자(Planner) | `planner` | 설계·분해 |
| 3 | 개발자(Developer) | `general-purpose` | 구현 |
| 4 | 리뷰어(Reviewer) | `code-reviewer` | 검토 |
| 5 | 테스터(Tester) | `tdd-guide` | 테스트 |
| 6 | 문서/배포(Docs) | `doc-updater` | 문서·PR |

### 4.3 격리 데모 디렉터리 + 팀 규칙 CLAUDE.md
- 위치: `/Users/pablo/claude/team-agent-demo/` (자체 git repo)
- 파일 영역: 개발자 `src/`, 테스터 `tests/`, 리뷰어·문서 `reports/`, 그 외 읽기 전용
- CLAUDE.md 규칙: 파일 영역 소유 / 검증 가능한 완료 기준 / 수신자 명시 / 온디맨드 소환·비용 규칙(끝난 팀원 즉시 종료, 모델 티어 분배)

### 4.4 tmux 상시 세션 런처
- `scripts/start-team-session.sh`: 이름 붙은 tmux 세션 생성 → `team-agent-demo`로 이동 → `claude` 실행 → `history-limit` 확대
- 이미 세션이 있으면 안내만 하고 종료 (멱등)

### 4.5 Discord 봇 (`bot/discord_team_bot.py`, discord.py)
- 설정: `.env` (`DISCORD_TOKEN`, `DISCORD_CHANNEL_ID`, `DISCORD_USER_IDS`, `TMUX_SESSION`)
- 명령:
  - `!team <과제>` → `tmux send-keys`로 주입 → 화면 스냅샷이 연속 동일해질 때까지(유휴) 폴링 → 결과 tail을 Discord에 게시(청크 분할)
  - `!peek` → 현재 화면 스냅샷 게시
- **출력 캡처는 `capture-pane`(렌더된 화면, ANSI 없음)** 사용 — TUI 재그림 문제 회피
- **보안**: 허용 채널 ID + 허용 사용자 ID + 명령 접두사 화이트리스트. 미허용 무시. 토큰은 `.env`(gitignore).

### 4.6 스모크 테스트 (Discord 트리거)
- 재시작 후 tmux 세션 + 봇 기동 → Discord에서 `!team`으로 slugify 과제 지시
- 개발자·테스터·리뷰어 3명만 소환(기획자·문서 미소환 = 비용 절감 실증)
- 완료 기준: `src/slugify.py` + 통과하는 `tests/` + `reports/review.md` 생성, 결과가 Discord로 되돌아옴

### 4.7 재사용 가이드
- `docs/REUSE.md`: 다른 프로젝트에 팀+브리지 적용 절차, 프로젝트별 권장 활성 조합, 비용 원칙

## 5. 데이터 흐름
```
Discord !team → 봇 → tmux send-keys → 리드
리드 → 필요한 팀원만 spawn (독립 컨텍스트 + CLAUDE.md 로드)
     → 공유 작업목록 claim → 메일박스 통신 → 완료 시 리드 통보 → 팀원 종료
봇 → capture-pane 유휴 감지 → 결과 tail → Discord 게시
```

## 6. 오류 처리 / 알려진 제한
- Agent Teams in-process 팀원은 `/resume`·`/rewind` 복원 안 됨 → 재개 후 재소환
- 작업 상태 지연 가능 → 막히면 수동 확인/업데이트
- 세션당 한 팀, 중첩 팀 불가, 리더 고정
- Discord Message Content Intent 활성화 필요
- 봇은 로컬 명령 실행 통로 → 채널·사용자·명령 화이트리스트 필수
- 폴링 유휴 감지는 근사치 → 필요 시 `!peek`로 실제 화면 확인

## 7. 성공 기준
1. env 추가 + 재시작 → Agent Teams 활성
2. 데모 디렉터리 + 팀 규칙 CLAUDE.md 존재
3. tmux 세션 런처로 상시 세션 기동 가능
4. Discord 봇이 허용 채널에서만 응답, 토큰 미커밋
5. `!team` 한 줄로 팀이 병렬 협업하고 결과가 Discord로 회신
6. 소환 안 한 역할은 토큰 미소비 (온디맨드 검증)
7. 재사용 가이드로 타 프로젝트 적용 가능
