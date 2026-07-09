# Docker로 AX 팀 봇 운영

## 무엇이 컨테이너화되나 (그리고 무엇이 아닌가)

- ✅ **Discord 봇 + 의존성**(discord.py, tmux CLI) → 컨테이너.
- ❌ **tmux 서버 + Claude Code 세션(에이전트 본체)** → 호스트. 인증된 대화형 세션이라
  컨테이너 안에 헤드리스로 넣는 것은 별도의 큰 작업(범위 밖).

봇은 tmux `send-keys`/`capture-pane`로 호스트 세션을 조작하므로, 컨테이너가 **호스트의
tmux 소켓**에 닿아야 한다.

## 플랫폼별 현실

| 호스트 | 컨테이너 봇 → 호스트 tmux | 권장 |
|--------|---------------------------|------|
| **Linux** | ✅ 소켓 볼륨 마운트로 동작 | Docker 사용(상시 호스트) |
| **macOS/Windows (Docker Desktop)** | ❌ 유닉스 소켓이 VM 경계를 못 넘음 | 봇은 **호스트에서 직접 실행** |

즉 이 노트북(macOS)에서는 `python -m bot.discord_team_bot`로 호스트 실행이 맞고,
Docker는 **상시 켜진 Linux 미니PC/클라우드 VM에 배포**할 때 진가를 발휘한다.
(노트북을 닫아도 안 꺼지게 하려면 결국 에이전트까지 그 상시 호스트로 옮겨야 한다.)

## Linux 호스트 실행

```bash
# bot/.env 준비: DISCORD_TOKEN, DISCORD_CHANNEL_ID, DISCORD_USER_IDS, TMUX_SESSION
# 호스트에서 tmux 세션이 이미 떠 있어야 함:  bash scripts/start-team-session.sh

HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up -d --build
docker compose logs -f ax-bot      # 로그
docker compose down                # 중지
```

`restart: unless-stopped` 정책이라 호스트 재부팅/크래시 후에도 자동 재기동한다.

## 왜 tmux를 이미지에도 넣나

봇이 `tmux` CLI를 subprocess로 호출하기 때문. tmux **서버**는 호스트에서 돌고,
컨테이너의 tmux CLI가 마운트된 소켓(`/tmp/tmux-<uid>/default`)으로 그 서버에 접속한다.
