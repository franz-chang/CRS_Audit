#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    server_version = "MockMovieBot/1.0"

    def _write_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self._write_json(200, {"status": "ok", "service": "mock_moviebot"})

    def do_POST(self) -> None:
        content_len = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(content_len) if content_len > 0 else b""
        text = ""
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
            entry = data.get("entry", [])
            if entry and isinstance(entry, list):
                messaging = entry[0].get("messaging", [])
                if messaging and isinstance(messaging, list):
                    msg = messaging[0].get("message", {})
                    text = str(msg.get("text", "") or "")
        except Exception:
            text = ""

        lower = text.strip().lower()
        if lower in {"/start", "start"}:
            out_text = "Hello, I am a mock recommender. Tell me your preferences."
            intent = "WELCOME"
        elif lower in {"/exit", "quit", "exit", "stop"}:
            out_text = "Goodbye from mock recommender."
            intent = "EXIT"
        else:
            out_text = f"[mock-reply] Received: {text}" if text else "[mock-reply]"
            intent = "INFORM"

        self._write_json(200, {"message": {"text": out_text, "intent": intent}})

    def log_message(self, fmt: str, *args) -> None:  # silence noisy HTTP logs
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5001)
    args = parser.parse_args()

    httpd = HTTPServer((args.host, args.port), Handler)
    print(f"mock_moviebot_server listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
