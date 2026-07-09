# AX 팀 Discord 봇 컨테이너.
# 봇은 tmux(claude 세션이 도는)와 send-keys/capture-pane로 통신하므로
# 이미지에 tmux를 포함한다. tmux 서버 자체는 호스트(또는 같은 컨테이너)에서 돈다.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends tmux \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 의존성만 먼저 설치해 레이어 캐시 활용
COPY bot/requirements.txt /app/bot/requirements.txt
RUN pip install --no-cache-dir -r bot/requirements.txt

# 코드 복사 (compose에서 볼륨 마운트하면 이 위로 덮임 — 빌드 단독 실행 대비)
COPY . /app

# 리포 루트에서 `bot` 패키지로 import 되어야 하므로 -m 사용
CMD ["python", "-m", "bot.discord_team_bot"]
