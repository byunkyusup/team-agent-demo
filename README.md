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

## 빠른 시작

```bash
# 1) Agent Teams 활성화 (settings.json env) 후 Claude Code 재시작
# 2) 상시 세션 기동
./scripts/start-team-session.sh
# 3) 봇 설정 후 기동
cp bot/.env.example bot/.env   # 실제 값으로 편집
python3 -m venv .venv && .venv/bin/pip install -r bot/requirements.txt
.venv/bin/python bot/discord_team_bot.py
# 4) Discord 채널에서:  !team <과제>
```
