"""Multi-port HTTP server exposing 3 floor hall panels (8761-8763) and central panel (8765)."""

import argparse
import json
import mimetypes
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .fsm import ACCEPTING_STATES, ELEVATOR_INPUTS, ELEVATOR_TABLE, FLOOR_INDEX, FLOORS, ElevatorSystem


WEB_DIR = Path(__file__).resolve().parent / "web"


class ElevatorAppState:
    """Shared state and thread lock accessed safely by all 4 server ports."""

    def __init__(self):
        self.lock = threading.Lock()     # Prevents race conditions between ports and ticker
        self.system = ElevatorSystem()   # The 4-DFA elevator model
        self.auto_run = True             # Whether the 1.2s background clock is active


def build_snapshot(app_state: ElevatorAppState, panel_floor: str | None) -> dict:
    """Format current DFA states into the JSON object expected by the browser UI."""
    sys = app_state.system
    floor, phase = sys.elev_state.split("_", 1)
    return {
        "panel_floor": panel_floor,
        "elev_state": sys.elev_state,
        "floor": floor,
        "phase": phase,
        "accepting": sys.elev_state in ACCEPTING_STATES,
        "buttons": {f: sys.bits[i] for f, i in FLOOR_INDEX.items()},
        "last_input": sys.last_input,
        "last_broadcast": sys.last_cleared,
        "auto_run": app_state.auto_run,
        "step_count": len(sys.history),
        "last_transition": sys.history[-1] if sys.history else None,
        "current_delta": [
            {"state": sys.elev_state, "input": code, "next_state": ELEVATOR_TABLE[sys.elev_state][code]}
            for code in ELEVATOR_INPUTS
        ],
        "history": sys.history[-25:],
    }


def make_handler(app_state: ElevatorAppState, panel_floor: str | None = None):
    """Create an HTTP handler for a floor panel ('G'/'F'/'S') or the central panel (None)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):  # noqa: A002
            return  # Silence per-request console spam

        def send_json(self, data: dict, status: int = 200):
            body = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        def do_GET(self):  # noqa: N802
            path = urlparse(self.path).path
            if path == "/api/state":
                with app_state.lock:
                    self.send_json(build_snapshot(app_state, panel_floor))
                return

            # Serve hall.html on floor ports (8761-8763), index.html on central port (8765)
            rel = ("hall.html" if panel_floor else "index.html") if path in ("/", "") else path.lstrip("/")
            file_path = (WEB_DIR / rel).resolve()
            if not str(file_path).startswith(str(WEB_DIR.resolve())) or not file_path.is_file():
                self.send_error(404, "Not found")
                return

            mime, _ = mimetypes.guess_type(str(file_path))
            content = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_POST(self):  # noqa: N802
            path = urlparse(self.path).path
            try:
                body = self.read_json()
            except json.JSONDecodeError:
                self.send_json({"error": "Invalid JSON"}, status=400)
                return

            if path == "/api/press":
                floor = body.get("floor")
                if floor not in FLOORS:
                    self.send_json({"error": f"floor must be one of {FLOORS}"}, status=400)
                    return

                with app_state.lock:
                    # Floor panels can only pick other destinations while doors are open on that floor
                    if panel_floor and floor != panel_floor and app_state.system.elev_state != f"{panel_floor}_open":
                        self.send_json({"error": f"Wait for {panel_floor}_open to pick {floor}."}, status=403)
                        return
                    app_state.system.press(floor)
                    snap = build_snapshot(app_state, panel_floor)
                self.send_json(snap)
                return

            if path == "/api/tick":
                with app_state.lock:
                    app_state.system.tick()
                    snap = build_snapshot(app_state, panel_floor)
                self.send_json(snap)
                return

            if path == "/api/auto":
                with app_state.lock:
                    enabled = body.get("auto_run")
                    app_state.auto_run = enabled if isinstance(enabled, bool) else (not app_state.auto_run)
                    snap = build_snapshot(app_state, panel_floor)
                self.send_json(snap)
                return

            if path == "/api/reset":
                with app_state.lock:
                    app_state.system.reset()
                    snap = build_snapshot(app_state, panel_floor)
                self.send_json(snap)
                return

            self.send_error(404, "Unknown endpoint")

    return Handler


def start_background_ticker(app_state: ElevatorAppState, stop_event: threading.Event, interval: float = 1.2):
    """Run system.tick() every 1.2s whenever any button is requesting or elevator is moving/open."""

    def _loop():
        while not stop_event.wait(interval):
            with app_state.lock:
                sys = app_state.system
                needs_tick = "1" in sys.bits or sys.elev_state not in ACCEPTING_STATES
                if app_state.auto_run and needs_tick:
                    sys.tick()

    threading.Thread(target=_loop, daemon=True).start()


def run_multiport_server(host: str = "0.0.0.0", base_port: int = 8761, tick_interval: float = 1.2):
    """Start 3 floor servers (8761-8763) and 1 central server (8765) sharing one ElevatorSystem."""
    app_state = ElevatorAppState()
    stop_event = threading.Event()
    start_background_ticker(app_state, stop_event, interval=tick_interval)

    ports = [
        (base_port + 0, "G", "Ground Floor (G) Hall Panel"),
        (base_port + 1, "F", "First Floor (F) Hall Panel"),
        (base_port + 2, "S", "Second Floor (S) Hall Panel"),
        (base_port + 4, None, "Central Control Panel & DFA Diagram"),
    ]

    servers = []
    for port, floor, label in ports:
        srv = ThreadingHTTPServer((host, port), make_handler(app_state, panel_floor=floor))
        servers.append(srv)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        print(f"Listening on http://{host}:{port} -> {label}")

    signal.signal(signal.SIGTERM, lambda *_: stop_event.set())
    signal.signal(signal.SIGINT, lambda *_: stop_event.set())

    try:
        stop_event.wait()
    finally:
        for srv in servers:
            srv.shutdown()
            srv.server_close()


def main():
    parser = argparse.ArgumentParser(description="Multi-port 3-Floor 4-DFA Elevator Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--base-port", type=int, default=8761)
    parser.add_argument("--tick-interval", type=float, default=1.2)
    args = parser.parse_args()
    run_multiport_server(host=args.host, base_port=args.base_port, tick_interval=args.tick_interval)


if __name__ == "__main__":
    main()
