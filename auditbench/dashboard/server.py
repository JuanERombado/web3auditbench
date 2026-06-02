"""Local stdlib dashboard server."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from auditbench.dashboard.html import render_dashboard
from auditbench.dashboard.scope import create_scope_lock, verify_scope
from auditbench.dashboard.state import finish_agent_run, rebuild_state, start_agent_run


def serve_dashboard(target_dir: Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    target_dir = Path(target_dir)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self._send(render_dashboard(target_dir))

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            data = {k: v[0] for k, v in parse_qs(raw).items()}
            msg = "OK"
            try:
                if self.path == "/lock-scope":
                    manifest = create_scope_lock(target_dir)
                    msg = f"Scope locked: {manifest['scope_hash'][:16]}"
                elif self.path == "/verify-scope":
                    result = verify_scope(target_dir)
                    msg = f"Scope verification: {result['status']}"
                elif self.path == "/rebuild-state":
                    rebuild_state(target_dir)
                    msg = "State rebuilt"
                elif self.path == "/agent-start":
                    start_agent_run(target_dir, data.get("shard", ""), data.get("agent", ""))
                    msg = "Agent marked running"
                elif self.path == "/agent-finish":
                    finish_agent_run(target_dir, data.get("shard", ""), data.get("agent", ""), data.get("output", ""))
                    msg = "Agent marked completed"
                else:
                    msg = f"Unknown action: {self.path}"
            except Exception as exc:
                msg = f"Error: {exc}"
            self._send(render_dashboard(target_dir, msg))

        def log_message(self, format, *args):  # noqa: A003
            return

        def _send(self, body: str) -> None:
            encoded = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Dashboard: http://{host}:{port}")
    server.serve_forever()

