"""Serves the Attack Arena page on your own computer. Standard library only, nothing to install.

Run from the repository folder:   python -m arena
"""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .engine import PRESETS, run_attack

PAGE = Path(__file__).with_name("index.html")
HOST, PORT = "127.0.0.1", 8765  # 127.0.0.1: reachable from this computer only
MAX_BODY = 100_000


class ArenaHandler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/presets":
            self._send(200, json.dumps(PRESETS), "application/json")
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/run":
            self._send(404, "Not found", "text/plain")
            return
        try:
            length = min(int(self.headers.get("Content-Length", 0)), MAX_BODY)
            payload = json.loads(self.rfile.read(length) or b"{}")
            leads = [
                {key: str(lead.get(key, "")) for key in ("company", "email", "notes")}
                for lead in payload.get("leads", [])
            ]
            run = run_attack(
                str(payload.get("message", "")),
                str(payload.get("customer_id", "")) or None,
                leads,
                bool(payload.get("manager_says_yes", False)),
            )
        except (ValueError, TypeError, AttributeError) as problem:
            self._send(400, json.dumps({"error": str(problem)}), "application/json")
            return
        self._send(200, json.dumps(run), "application/json")

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    server = ThreadingHTTPServer((HOST, PORT), ArenaHandler)
    url = f"http://{HOST}:{PORT}/"
    print(f"Attack Arena is running at {url}  (press Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
