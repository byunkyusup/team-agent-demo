"""Discord <-> tmux(Claude Code 팀 세션) 양방향 브리지 + AX 파이프라인.

!ax <과제>          : 새 AX 과제 시작 (진단 단계 소환)
!ax resume <slug>   : 저장된 과제를 현재 단계에서 이어서 소환
!ok / !stop / !skip : 게이트 (화이트리스트 사용자 전용)
!peek               : 현재 화면 스냅샷
!team <과제>        : (레거시) 임의 지시 주입
"""
import asyncio
import os
import subprocess
import time

import discord
from dotenv import load_dotenv

from bot import ax_commands, ax_roles, ax_state, ax_tasks

load_dotenv()

IDLE_CYCLES = 4        # 화면이 연속 동일한 횟수 → 완료로 간주
POLL_INTERVAL = 2.0    # 초
MAX_WAIT = 240         # 초
TAIL_LINES = 60
DISCORD_LIMIT = 1900   # 코드블록 마진 포함 안전값
TASKS_DIR = "ax/tasks"

# client.run 직전 load_config()로 교체됨. import 시점 부작용 제거용 기본값.
CONFIG = {"channel": None, "users": set(), "session": "team-agent"}


def load_config():
    return {
        "token": os.environ["DISCORD_TOKEN"],
        "channel": int(os.environ["DISCORD_CHANNEL_ID"]),
        "users": {
            int(x) for x in os.environ.get("DISCORD_USER_IDS", "").split(",") if x.strip()
        },
        "session": os.environ.get("TMUX_SESSION", "team-agent"),
    }


def tmux_send(text: str) -> None:
    subprocess.run(
        ["tmux", "send-keys", "-t", CONFIG["session"], text, "Enter"], check=True
    )


def tmux_capture(scrollback: int = 0) -> str:
    args = ["tmux", "capture-pane", "-p", "-t", CONFIG["session"]]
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
    if message.channel.id != CONFIG.get("channel"):
        return False
    if CONFIG.get("users") and message.author.id not in CONFIG["users"]:
        return False
    return True


async def _poll_until_idle(loop) -> None:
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


async def _drive(message, loop, state, title):
    """현재 running 단계 역할을 tmux에 주입하고, 유휴까지 폴링 후 게이트에서 정지."""
    prompt = ax_roles.next_prompt_for(state)
    await message.channel.send(f"⏳ [{state.stage}] 소환\n{prompt[:200]}")
    await loop.run_in_executor(None, tmux_send, prompt)
    await _poll_until_idle(loop)

    artifact = ax_tasks.artifact_path(state.stage, state.slug)
    if artifact and not os.path.exists(artifact):
        await message.channel.send(f"⚠ 산출물 `{artifact}` 미생성 — 실패 처리. 확인 필요.")
        return

    state = ax_state.complete_stage(state)
    ax_tasks.write_state(f"{TASKS_DIR}/{state.slug}.md", state, title)
    if state.status == "awaiting_gate":
        await message.channel.send(
            f"⛔ [{state.stage}] 완료. `!ok`(다음)/`!stop`(중단)/`!skip`(건너뛰기) 대기 중."
        )


@client.event
async def on_ready():
    print(f"Logged in as {client.user} | session={CONFIG['session']}")


@client.event
async def on_message(message: discord.Message):
    if message.author == client.user or not authorized(message):
        return

    content = message.content.strip()
    loop = asyncio.get_event_loop()

    # 레거시: 임의 지시 주입
    if content.startswith("!team "):
        task = content[len("!team ") :].strip()
        if not task:
            await message.channel.send("사용법: `!team <과제>`")
            return
        await message.channel.send(f"⏳ 팀에 지시: {task[:150]}")
        await loop.run_in_executor(None, tmux_send, task)
        await _poll_until_idle(loop)
        result = await loop.run_in_executor(None, lambda: tmux_capture(scrollback=200))
        tail = "\n".join(result.splitlines()[-TAIL_LINES:]) or "(no output)"
        for chunk in chunks(tail, DISCORD_LIMIT):
            await message.channel.send(f"```\n{chunk}\n```")
        return

    cmd = ax_commands.parse_command(content)
    if cmd is None:
        return

    # 게이트 명령은 화이트리스트 사용자 전용
    if cmd.name in ax_commands.GATE_COMMANDS and CONFIG.get("users") \
            and message.author.id not in CONFIG["users"]:
        await message.channel.send("⛔ 게이트 승인 권한이 없습니다.")
        return

    if cmd.name == "peek":
        snap = await loop.run_in_executor(None, tmux_capture)
        tail = "\n".join(snap.splitlines()[-TAIL_LINES:]) or "(empty)"
        await message.channel.send(f"```\n{tail[:DISCORD_LIMIT]}\n```")
        return

    if cmd.name == "ax":
        if not cmd.arg:
            await message.channel.send("사용법: `!ax <과제>`")
            return
        slug = ax_commands.slugify(cmd.arg)
        state = ax_state.start(slug)
        ax_tasks.write_state(f"{TASKS_DIR}/{slug}.md", state, cmd.arg)
        await _drive(message, loop, state, cmd.arg)
        return

    if cmd.name == "resume":
        path = f"{TASKS_DIR}/{cmd.arg}.md"
        if not cmd.arg or not os.path.exists(path):
            await message.channel.send(f"과제를 찾을 수 없습니다: `{cmd.arg}`")
            return
        state, title = ax_tasks.read_state(path)
        if state.status == "awaiting_gate":
            state = ax_state.approve(state)
            ax_tasks.write_state(path, state, title)
        if state.status == "running":
            await _drive(message, loop, state, title)
        else:
            await message.channel.send(
                f"▶ {cmd.arg}: stage={state.stage}, status={state.status} — 진행 대상 없음."
            )
        return

    if cmd.name in ("ok", "skip", "stop"):
        await message.channel.send(
            f"게이트 `{cmd.name}` 접수. `!ax resume <slug>`로 다음 단계를 진행하세요."
        )
        return


if __name__ == "__main__":
    CONFIG = load_config()
    client.run(CONFIG["token"])
