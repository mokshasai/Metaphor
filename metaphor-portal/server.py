"""Metaphor — Unified Portal Server."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json
import mimetypes
import os
import threading
import webbrowser

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8700"))
PUBLIC_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")

CONSUMERSIM_URL = os.environ.get("CONSUMERSIM_URL", "http://127.0.0.1:8502")
REACTION_LAB_URL = os.environ.get("REACTION_LAB_URL", "http://127.0.0.1:8775")
REACTION_LAB_DEMO_URL = os.environ.get("REACTION_LAB_DEMO_URL", "https://reaction-lab-demo.onrender.com/")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status: int, data: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        p = urlsplit(self.path)

        if p.path == "/":
            return self.reply(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")

        if p.path == "/api/config":
            payload = {
                "brand": "Metaphor",
                "products": {
                    "consumersim": {"url": CONSUMERSIM_URL},
                    "reaction_lab": {"url": REACTION_LAB_URL, "demo_url": REACTION_LAB_DEMO_URL},
                },
            }
            return self.reply(200, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

        if p.path.startswith("/assets/"):
            rel = p.path.removeprefix("/assets/")
            if ".." in rel or rel.startswith("/"):
                return self.reply(403, b"Forbidden", "text/plain")
            asset = ROOT / "assets" / rel
            if not asset.is_file():
                return self.reply(404, b"Not found", "text/plain")
            ctype, _ = mimetypes.guess_type(str(asset))
            return self.reply(200, asset.read_bytes(), f"{ctype or 'application/octet-stream'}; charset=utf-8")

        return self.reply(404, b"Not found", "text/plain")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0" if PUBLIC_HOST else "127.0.0.1", PORT), Handler)
    print(f"Metaphor Portal listening on http://127.0.0.1:{PORT}", flush=True)
    if not PUBLIC_HOST:
        threading.Timer(0.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
