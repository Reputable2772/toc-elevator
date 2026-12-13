"""Unit and multi-port integration tests for the 3-floor closed-loop 4-DFA system."""

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from elevator_control_fsm.fsm import (
    ACCEPTING_STATES,
    BUTTON_TRANSITIONS,
    ELEVATOR_INPUTS,
    ELEVATOR_TRANSITIONS,
    FLOORS,
    ElevatorSystem,
)
from elevator_control_fsm.server import ElevatorAppState, make_handler


def test_transition_tables_complete():
    assert len(ELEVATOR_TRANSITIONS) == 9
    for state, row in ELEVATOR_TRANSITIONS.items():
        assert set(row.keys()) == set(ELEVATOR_INPUTS)
        for nxt in row.values():
            assert nxt in ELEVATOR_TRANSITIONS

    assert set(BUTTON_TRANSITIONS.keys()) == set(FLOORS)
    for floor in FLOORS:
        assert set(BUTTON_TRANSITIONS[floor].keys()) == {"idle", "requesting"}
        for st in ("idle", "requesting"):
            assert set(BUTTON_TRANSITIONS[floor][st].keys()) == {"req", "000", "001", "010", "100"}


def test_upward_and_downward_trips():
    sys = ElevatorSystem()
    assert sys.elev_state == "G_idle"

    # Upward: G_idle -> G_active -> F_active -> S_active -> S_open -> S_idle
    sys.press("S")
    assert sys.buttons["S"] == "requesting"

    visited = [sys.tick()["to_state"] for _ in range(5)]
    assert visited == ["G_active", "F_active", "S_active", "S_open", "S_idle"]
    assert sys.buttons["S"] == "idle"
    assert sys.elev_state in ACCEPTING_STATES

    # Downward: S_idle -> S_active -> F_active -> G_active -> G_open -> G_idle
    sys.press("G")
    visited_down = [sys.tick()["to_state"] for _ in range(5)]
    assert visited_down == ["S_active", "F_active", "G_active", "G_open", "G_idle"]
    assert sys.buttons["G"] == "idle"


def test_simultaneous_requests_upward_tiebreak():
    sys = ElevatorSystem()
    sys.elev_state = "F_active"
    sys.press("S")
    sys.press("G")

    # Input "101" at F_active goes UP to S_active -> S_open (clears S), then returns DOWN to G_open
    seq = [sys.tick()["to_state"] for _ in range(7)]
    assert seq == ["S_active", "S_open", "F_active", "G_active", "G_open", "G_idle", "G_idle"]
    assert sys.buttons == {"G": "idle", "F": "idle", "S": "idle"}


def test_toggle_cancel_and_immediate_idle_halt():
    sys = ElevatorSystem()
    sys.press("S")
    assert sys.tick()["to_state"] == "G_active"

    # Pressing S again toggles Btn_S back to idle -> input "000" halts immediately at G_idle
    assert sys.press("S") == "idle"
    step = sys.tick()
    assert step["input_symbol"] == "000"
    assert step["to_state"] == "G_idle"


def _post_json(url: str, payload: dict):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_multiport_hall_and_central_endpoints():
    app_state = ElevatorAppState()
    app_state.auto_run = False

    srv_f = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app_state, panel_floor="F"))
    srv_c = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app_state, panel_floor=None))
    p_f = srv_f.server_address[1]
    p_c = srv_c.server_address[1]

    threading.Thread(target=srv_f.serve_forever, daemon=True).start()
    threading.Thread(target=srv_c.serve_forever, daemon=True).start()

    try:
        # Floor F hall panel cannot press S while doors are closed
        with pytest.raises(urllib.error.HTTPError) as exc:
            _post_json(f"http://127.0.0.1:{p_f}/api/press", {"floor": "S"})
        assert exc.value.code == 403

        # Floor F hall panel CAN toggle its own button
        status, snap = _post_json(f"http://127.0.0.1:{p_f}/api/press", {"floor": "F"})
        assert status == 200
        assert snap["buttons"]["F"] == "requesting"

        # 3 ticks from G_idle with input "010": G_active -> F_active -> F_open
        for _ in range(3):
            _, snap = _post_json(f"http://127.0.0.1:{p_c}/api/tick", {})
        assert snap["elev_state"] == "F_open"
        assert snap["buttons"]["F"] == "idle"

        # Now doors are open at Floor F, so Floor F panel can select destination S
        status2, snap2 = _post_json(f"http://127.0.0.1:{p_f}/api/press", {"floor": "S"})
        assert status2 == 200
        assert snap2["buttons"]["S"] == "requesting"

        # Central port serves the interactive 4-DFA diagram SVG
        with urllib.request.urlopen(f"http://127.0.0.1:{p_c}/") as html_resp:
            html = html_resp.read().decode("utf-8")
        assert 'id="dfa-svg"' in html
    finally:
        srv_f.shutdown()
        srv_c.shutdown()
        srv_f.server_close()
        srv_c.server_close()
