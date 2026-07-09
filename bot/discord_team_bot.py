"""Discord <-> tmux(Claude Code 팀 세션) 양방향 브리지.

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
