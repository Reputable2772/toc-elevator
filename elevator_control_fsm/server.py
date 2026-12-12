"""Multi-port HTTP server exposing 4 floor hall panels (8761-8764) and central DFA view (8765)."""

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

from .controller import ElevatorController
from .fsm import MAX_FLOOR, MIN_FLOOR


WEB_DIR = Path(__file__).resolve().parent / "web"


class ElevatorAppState:
    """Shared thread-safe controller state accessed across all 5 listening ports."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.controller = ElevatorController()


def make_handler(app_state: ElevatorAppState, panel_floor: Optional[int] = None):
    """Create an HTTP handler bound to either a floor hall panel (1..4) or central panel (None)."""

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
                    self._send_json(app_state.controller.snapshot(panel_floor=panel_floor))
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

            if path == "/api/call":
                floor = body.get("floor")
                if not isinstance(floor, int):
                    self._send_json({"error": "floor must be an integer"}, status=HTTPStatus.BAD_REQUEST)
                    return

                with app_state.lock:
                    if panel_floor is not None:
                        boarding = app_state.controller.dfa.current_state == f"F{panel_floor}_DOOR_OPEN"
                        if floor != panel_floor and not boarding:
                            self._send_json(
                                {"error": f"Wait until doors open at Floor {panel_floor} to choose Floor {floor}."},
                                status=HTTPStatus.FORBIDDEN,
                            )
                            return
                    try:
                        app_state.controller.request_floor(floor)
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                        return
                    snap = app_state.controller.snapshot(panel_floor=panel_floor)
                self._send_json(snap)
                return

            if path == "/api/command":
                symbol = body.get("symbol")
                if not isinstance(symbol, str):
                    self._send_json({"error": "symbol must be a string"}, status=HTTPStatus.BAD_REQUEST)
                    return
                with app_state.lock:
                    try:
                        app_state.controller.dispatch_command(symbol)
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                        return
                    snap = app_state.controller.snapshot(panel_floor=panel_floor)
                self._send_json(snap)
                return

            if path == "/api/tick":
                with app_state.lock:
                    app_state.controller.tick()
                    snap = app_state.controller.snapshot(panel_floor=panel_floor)
                self._send_json(snap)
                return

            if path == "/api/auto":
                with app_state.lock:
                    enabled = body.get("auto_run")
                    if isinstance(enabled, bool):
                        app_state.controller.auto_run = enabled
                    else:
                        app_state.controller.auto_run = not app_state.controller.auto_run
                    snap = app_state.controller.snapshot(panel_floor=panel_floor)
                self._send_json(snap)
                return

            if path == "/api/reset":
                with app_state.lock:
                    app_state.controller.reset_system()
                    snap = app_state.controller.snapshot(panel_floor=panel_floor)
                self._send_json(snap)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

    return Handler


def start_background_ticker(
    app_state: ElevatorAppState,
    stop_event: threading.Event,
    interval: float = 1.0,
) -> threading.Thread:
    """Periodically advance the shared controller when auto_run is enabled."""

    def _loop() -> None:
        while not stop_event.wait(interval):
            with app_state.lock:
                if app_state.controller.auto_run:
                    app_state.controller.tick()

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return t


def run_multiport_server(host: str = "0.0.0.0", base_port: int = 8761, tick_interval: float = 1.0) -> None:
    """Start 4 floor hall servers (base_port..base_port+3) plus central server (base_port+4)."""
    app_state = ElevatorAppState()
    stop_event = threading.Event()
    start_background_ticker(app_state, stop_event, interval=tick_interval)

    servers: List[ThreadingHTTPServer] = []
    threads: List[threading.Thread] = []

    port_roles: List[tuple[int, Optional[int], str]] = [
        (base_port + (f - MIN_FLOOR), f, f"Floor {f} Hall Panel")
        for f in range(MIN_FLOOR, MAX_FLOOR + 1)
    ]
    central_port = base_port + (MAX_FLOOR - MIN_FLOOR + 1)
    port_roles.append((central_port, None, "Central Cabin & DFA Inspector"))

    for port, floor, label in port_roles:
        srv = ThreadingHTTPServer((host, port), make_handler(app_state, panel_floor=floor))
        servers.append(srv)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        threads.append(t)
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
    parser = argparse.ArgumentParser(description="Multi-port Elevator DFA Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--base-port", type=int, default=8761)
    parser.add_argument("--tick-interval", type=float, default=1.0)
    args = parser.parse_args()
    run_multiport_server(host=args.host, base_port=args.base_port, tick_interval=args.tick_interval)


if __name__ == "__main__":
    main()
