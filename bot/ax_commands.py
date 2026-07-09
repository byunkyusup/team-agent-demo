"""Discord 명령 파싱 + slugify. 순수, stdlib only."""
from __future__ import annotations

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
