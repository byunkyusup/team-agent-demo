# AX 팀 스모크 테스트 (사람 1회 수행)

전제: Claude Code 재시작으로 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` 활성, `bot/.env` 실제 토큰/채널ID 작성, `pip install -r bot/requirements.txt`.

1. `python -m pytest -v` → 모든 단위 테스트 PASS 확인.
2. `bash scripts/start-team-session.sh` → tmux 세션 `team-agent` 기동.
3. `bot/` venv에서 `python -m bot.discord_team_bot` 봇 기동 (리포 루트에서 실행해야 `bot` 패키지 import됨).
4. Discord에서 `!ax 반복 문의 자동 분류·답변 초안` 투입.
   - [ ] `⏳ [diagnosis] 소환` 메시지 확인
   - [ ] ax-analyst가 `ax/diagnosis/repeat-inquiry-triage.md` 생성 확인
   - [ ] `⛔ [diagnosis] 완료 ... 대기 중` 게이트 메시지 확인
5. `!ax resume repeat-inquiry-triage` → 다음 단계(design) 진행 확인.
   - [ ] `ax/design/repeat-inquiry-triage.md` 생성 확인
6. 게이트마다 `!ax resume`로 build→review→enablement까지 통과.
   - [ ] `src/`·`tests/`·`reports/review/`·`docs/` 산출물 생성 확인
7. 권한 없는 사용자로 `!ok` → `⛔ 게이트 승인 권한이 없습니다` 확인.
8. `!stop` 접수 후, 상태 파일을 확인 → 진행 대상 없음 처리 확인.
9. (선택) review 반려 2회 초과 → 자동 중단 + 알림 확인.

> 참고: `!ok`/`!stop`/`!skip`은 게이트 접수만 하고, 실제 다음 단계 진행은 `!ax resume <slug>`가 수행한다
> (awaiting_gate 상태에서 resume이 approve→다음 역할 소환). 웹 대시보드(다음 세션)에서는 버튼이 이 흐름을 직접 수행한다.
