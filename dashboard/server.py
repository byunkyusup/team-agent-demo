"""AX 파이프라인 관찰 + 게이트 웹 대시보드. stdlib http.server only.

- GET  /                  : index.html
- GET  /api/state?slug=.. : 파이프라인 상태 + tmux 라이브 트랜스크립트(JSON)
- POST /api/gate          : {slug, action(ok|stop|skip), token} → 게이트 적용 + 다음 역할 소환

보안: 127.0.0.1 바인딩 + DASH_TOKEN. 게이트 POST는 토큰 없으면 거부.
"""
from __future__ import annotations

import json
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from bot import ax_roles, ax_tasks
from dashboard import state_view

HOST = "127.0.0.1"
PORT = int(os.environ.get("DASH_PORT", "8787"))
TOKEN = os.environ.get("DASH_TOKEN", "")
TMUX_SESSION = os.environ.get("TMUX_SESSION", "team-agent")
TASKS_DIR = "ax/tasks"
HERE = os.path.dirname(os.path.abspath(__file__))
TRANSCRIPT_LINES = 200


def tmux_capture() -> str:
    try:
        r = subprocess.run(
            ["tmux", "capture-pane", "-p", "-t", TMUX_SESSION, "-S", f"-{TRANSCRIPT_LINES}"],
            capture_output=True, text=True, check=True,
        )
        return r.stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "(tmux 세션에 연결할 수 없음)"


def tmux_send(text: str) -> None:
    subprocess.run(["tmux", "send-keys", "-t", TMUX_SESSION, text, "Enter"], check=True)


def _task_path(slug: str) -> str:
    return f"{TASKS_DIR}/{slug}.md"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: dict) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/state":
            slug = parse_qs(parsed.query).get("slug", [""])[0]
            path = _task_path(slug)
            if not slug or not os.path.exists(path):
                self._json(404, {"error": "unknown slug"})
                return
            with open(path, encoding="utf-8") as f:
                task_text = f.read()
            self._json(200, state_view.build_state_payload(task_text, tmux_capture()))
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/gate":
            self._json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "bad json"})
            return
        if not state_view.authorize(data.get("token", ""), TOKEN):
            self._json(403, {"error": "forbidden"})
            return
        try:
            action = state_view.validate_gate(data.get("action", ""))
        except ValueError:
            self._json(400, {"error": "bad action"})
            return

        slug = data.get("slug", "")
        path = _task_path(slug)
        if not slug or not os.path.exists(path):
            self._json(404, {"error": "unknown slug"})
            return
        state, title = ax_tasks.read_state(path)
        try:
            state = state_view.apply_gate(state, action)
        except ValueError as e:
            self._json(409, {"error": str(e)})
            return
        ax_tasks.write_state(path, state, title)
        if state.status == "running":
            tmux_send(ax_roles.next_prompt_for(state))
        self._json(200, {"ok": True, "action": action,
                         "stage": state.stage, "status": state.status})

    def log_message(self, *args) -> None:  # 조용한 로그
        pass


def main() -> None:
    print(f"AX 대시보드: http://{HOST}:{PORT}  (session={TMUX_SESSION})")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
