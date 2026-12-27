"""Local operator console. Only disposable rehearsals are reachable here."""

import json
import signal
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from . import StudyError, require
from .coordinator import LocalStudy
from .records import unique_fields

ASSETS = Path(__file__).with_name("dashboard")
FILES = {
    "/": ("index.html", "text/html"),
    "/console.css": ("console.css", "text/css"),
    "/console.js": ("console.js", "text/javascript"),
}
ACTIONS = {
    "/api/state": set(),
    "/api/sync": set(),
    "/api/reveal": {"visit"},
    "/api/review": {"visit", "receipt", "matched", "checks"},
    "/api/mark": {"visit", "receipt", "reason"},
    "/api/withdraw": {"slot", "confirm"},
}


def action(study, path, data):
    require(type(data) is dict and data.keys() == ACTIONS[path])
    if "visit" in data:
        require(type(data["visit"]) is str)
    result = {"participant": study.url}
    if path == "/api/state":
        state = study.snapshot()
    elif path == "/api/sync":
        state = study.sync()
    elif path == "/api/reveal":
        result["code"] = study.reveal(data["visit"])
        state = study.snapshot()
    elif path == "/api/review":
        # The facilitator must compare the entire receipt for this exact visit.
        # The coordinator also checks the independent physical checklist.
        require(data["matched"] is True and data["receipt"])
        require(any(v["id"] == data["visit"] and v["receipt"] == data["receipt"]
                    for slot in study.snapshot()["slots"] for v in slot["visits"]))
        state = study.review(data["visit"], data["checks"])
    elif path == "/api/mark":
        state = study.mark(data["visit"], data["reason"], expected_receipt=data["receipt"])
    else:
        require(data["confirm"] is True)
        state = study.withdraw(data["slot"])
    return {**result, "state": state}


class OperatorServer(HTTPServer):
    """One serialized local operator. Bound request waits so idle maintenance runs."""

    timeout = 0.25

    def __init__(self, study):
        super().__init__(("127.0.0.1", 0), OperatorHandler)
        self.study = study
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"

    def handle_error(self, request, client_address):
        # Never record request data on errors or disconnected tabs.
        pass


class OperatorHandler(BaseHTTPRequestHandler):
    timeout = 2

    def log_message(self, *args):
        pass

    def respond(self, status, body, mime="application/json"):
        self.send_response_only(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; img-src data:; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_error(self, code, *args, **kwargs):
        self.respond(code, b'{"error":"unavailable"}')

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.host]:
            return self.send_error(403)
        if self.path not in FILES:
            return self.send_error(404)
        name, mime = FILES[self.path]
        try:
            body = (ASSETS / name).read_bytes()
        except OSError:
            return self.send_error(503)
        self.respond(200, body, mime)

    def do_POST(self):
        if (self.headers.get_all("Host") != [self.server.host]
                or self.headers.get_all("Origin") != [self.server.origin]
                or self.headers.get_all("Content-Type") != ["application/json"]):
            return self.send_error(403)
        if self.path not in ACTIONS:
            return self.send_error(404)
        try:
            lengths = self.headers.get_all("Content-Length", [])
            require(len(lengths) == 1 and "Transfer-Encoding" not in self.headers)
            length = int(lengths[0])
            require(0 < length <= 2048)
            raw = self.rfile.read(length)
            require(len(raw) == length)
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
            result = action(self.server.study, self.path, data)
        except (ValueError, RecursionError):
            return self.send_error(409)
        self.respond(200, json.dumps(result, separators=(",", ":")).encode())


def main():
    stopped = False

    def stop(*_):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        with LocalStudy() as study, OperatorServer(study) as server:
            print(f"Operator: {server.origin}", flush=True)
            print(f"Participant: {study.url}", flush=True)
            print("Local rehearsal only. Ctrl+C stops both pages and clears this rehearsal.", flush=True)
            deadline = time.monotonic()
            while not stopped:
                if time.monotonic() >= deadline:
                    deadline = time.monotonic() + 30
                    study.maintenance()
                server.handle_request()
    except (StudyError, OSError):
        print("Fieldbook stopped. Check the local runtime and temporary storage.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
