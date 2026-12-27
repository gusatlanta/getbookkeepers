#!/usr/bin/env python3
"""Serve the built GetBookkeepers site from dist/.

GET and HEAD /index.html return a 301 to /, keeping any query string.
/ still serves the homepage with 200.
"""
from __future__ import annotations

import os
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
DEFAULT_PORT = 8010


def homepage_redirect_location(raw_path: str) -> str | None:
    """Return the Location for a homepage /index.html request, else None."""
    parsed = urllib.parse.urlsplit(raw_path)
    if parsed.path != "/index.html":
        return None
    location = "/"
    if parsed.query:
        location += "?" + parsed.query
    return location


class SiteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def _redirect_homepage_index(self) -> bool:
        location = homepage_redirect_location(self.path)
        if location is None:
            return False
        self.send_response(301)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def do_GET(self) -> None:
        if self._redirect_homepage_index():
            return
        super().do_GET()

    def do_HEAD(self) -> None:
        if self._redirect_homepage_index():
            return
        super().do_HEAD()

    def log_message(self, format: str, *args) -> None:
        if os.environ.get("SERVE_QUIET") == "1":
            return
        super().log_message(format, *args)


def make_server(host: str = "0.0.0.0", port: int | None = None) -> ThreadingHTTPServer:
    if not DIST.is_dir():
        raise SystemExit(f"Missing {DIST}. Run python build.py first.")
    listen_port = DEFAULT_PORT if port is None else port
    return ThreadingHTTPServer((host, listen_port), SiteHandler)


def main() -> None:
    port = int(os.environ.get("PORT", str(DEFAULT_PORT)))
    server = make_server("0.0.0.0", port)
    print(f"Serving {DIST} on http://0.0.0.0:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
