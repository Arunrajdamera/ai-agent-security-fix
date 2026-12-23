"""Serves the AI Agent Security Dashboard on your own computer. Standard library only, nothing to install.

Run from the repository folder:   python -m arena
"""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .desk import Desk
from .engine import PRESETS

PAGE = Path(__file__).with_name("index.html")
HOST, PORT = "127.0.0.1", 8765  # 127.0.0.1: reachable from this computer only
MAX_BODY = 100_000

DESK = Desk()  # one demo session, kept in memory


class ArenaHandler(BaseHTTPRequestHandler):
    desk = DESK

    def _send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _payload(self):
        length = min(int(self.headers.get("Content-Length", 0)), MAX_BODY)
        payload = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(payload, dict):
            raise ValueError("the request body must be a JSON object")
        return payload

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/presets":
            self._send(200, PRESETS)
        elif self.path == "/api/state":
            self._send(200, self.desk.state())
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        try:
            payload = self._payload()
            if self.path == "/api/run":
                leads = [
                    {key: str(lead.get(key, "")) for key in ("company", "email", "notes")}
                    for lead in payload.get("leads", [])
                ]
                state = self.desk.submit(
                    str(payload.get("message", "")),
                    str(payload.get("customer_id", "")) or None,
                    leads,
                )
            elif self.path == "/api/decide":
                state = self.desk.decide(int(payload.get("id", 0)), str(payload.get("decision", "")))
            elif self.path == "/api/reset":
                self.desk.reset()
                state = self.desk.state()
            else:
                self._send(404, "Not found", "text/plain")
                return
        except KeyError as problem:
            self._send(404, {"error": str(problem)})
            return
        except (ValueError, TypeError, AttributeError) as problem:
            self._send(400, {"error": str(problem)})
            return
        self._send(200, state)

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    server = ThreadingHTTPServer((HOST, PORT), ArenaHandler)
    url = f"http://{HOST}:{PORT}/"
    print(f"AI Agent Security Dashboard is running at {url}  (press Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
