"""Multi-port HTTP server exposing 3 floor hall panels (8761-8763) and central panel (8765)."""

from __future__ import annotations

import argparse
import json
import mimetypes
import signal
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .fsm import ACCEPTING_STATES, FLOORS, ElevatorSystem


WEB_DIR = Path(__file__).resolve().parent / "web"


class ElevatorAppState:
    """Shared thread-safe 4-DFA system accessed across all 4 listening ports."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.system = ElevatorSystem()
        self.auto_run: bool = True


def make_handler(app_state: ElevatorAppState, panel_floor: Optional[str] = None):
    """Create an HTTP handler for a floor hall panel ('G'/'F'/'S') or central panel (None)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length == 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/api/state":
                with app_state.lock:
                    self._send_json(app_state.system.snapshot(panel_floor=panel_floor, auto_run=app_state.auto_run))
                return

            if path in ("/", ""):
                rel = "hall.html" if panel_floor is not None else "index.html"
            else:
                rel = path.lstrip("/")

            candidate = (WEB_DIR / rel).resolve()
            if not str(candidate).startswith(str(WEB_DIR.resolve())) or not candidate.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return

            mime, _ = mimetypes.guess_type(str(candidate))
            content = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                body = self._read_json()
            except json.JSONDecodeError:
                self._send_json({"error": "Invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
                return

            if path == "/api/press":
                floor = body.get("floor")
                if not isinstance(floor, str) or floor not in FLOORS:
                    self._send_json({"error": f"floor must be one of {FLOORS}"}, status=HTTPStatus.BAD_REQUEST)
                    return

                with app_state.lock:
                    if panel_floor is not None:
                        boarding = app_state.system.elev_state == f"{panel_floor}_open"
                        if floor != panel_floor and not boarding:
                            self._send_json(
                                {"error": f"Wait until doors open at Floor {panel_floor} to select Floor {floor}."},
                                status=HTTPStatus.FORBIDDEN,
                            )
                            return
                    app_state.system.press(floor)
                    snap = app_state.system.snapshot(panel_floor=panel_floor, auto_run=app_state.auto_run)
                self._send_json(snap)
                return

            if path == "/api/tick":
                with app_state.lock:
                    app_state.system.tick()
                    snap = app_state.system.snapshot(panel_floor=panel_floor, auto_run=app_state.auto_run)
                self._send_json(snap)
                return

            if path == "/api/auto":
                with app_state.lock:
                    enabled = body.get("auto_run")
                    app_state.auto_run = enabled if isinstance(enabled, bool) else (not app_state.auto_run)
                    snap = app_state.system.snapshot(panel_floor=panel_floor, auto_run=app_state.auto_run)
                self._send_json(snap)
                return

            if path == "/api/reset":
                with app_state.lock:
                    app_state.system.reset()
                    snap = app_state.system.snapshot(panel_floor=panel_floor, auto_run=app_state.auto_run)
                self._send_json(snap)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

    return Handler


def start_background_ticker(
    app_state: ElevatorAppState,
    stop_event: threading.Event,
    interval: float = 1.2,
) -> threading.Thread:
    """Advance the synchronous 4-DFA clock loop while active or requesting."""

    def _loop() -> None:
        while not stop_event.wait(interval):
            with app_state.lock:
                active = (
                    any(v == "requesting" for v in app_state.system.buttons.values())
                    or app_state.system.elev_state not in ACCEPTING_STATES
                )
                if app_state.auto_run and active:
                    app_state.system.tick()

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return t


def run_multiport_server(host: str = "0.0.0.0", base_port: int = 8761, tick_interval: float = 1.2) -> None:
    """Start 3 floor hall servers (8761-8763) plus central control panel (8765)."""
    app_state = ElevatorAppState()
    stop_event = threading.Event()
    start_background_ticker(app_state, stop_event, interval=tick_interval)

    servers: List[ThreadingHTTPServer] = []
    port_roles: List[tuple[int, Optional[str], str]] = [
        (base_port + 0, "G", "Ground Floor (G) Hall Panel"),
        (base_port + 1, "F", "First Floor (F) Hall Panel"),
        (base_port + 2, "S", "Second Floor (S) Hall Panel"),
        (base_port + 4, None, "Central Control Panel & DFA Diagram"),
    ]

    for port, floor, label in port_roles:
        srv = ThreadingHTTPServer((host, port), make_handler(app_state, panel_floor=floor))
        servers.append(srv)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        print(f"Listening on http://{host}:{port} -> {label}")

    def _shutdown(signum, frame) -> None:  # noqa: ARG001
        stop_event.set()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        stop_event.wait()
    finally:
        for srv in servers:
            srv.shutdown()
            srv.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-port 3-Floor 4-DFA Elevator Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--base-port", type=int, default=8761)
    parser.add_argument("--tick-interval", type=float, default=1.2)
    args = parser.parse_args()
    run_multiport_server(host=args.host, base_port=args.base_port, tick_interval=args.tick_interval)


if __name__ == "__main__":
    main()
