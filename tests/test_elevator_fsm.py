"""Unit and multi-port integration tests for the pure Elevator DFA system."""

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from elevator_control_fsm.controller import ElevatorController
from elevator_control_fsm.fsm import ElevatorDFA, InputSymbol
from elevator_control_fsm.server import ElevatorAppState, make_handler


def test_dfa_completeness_and_accepting_set():
    dfa = ElevatorDFA()
    assert len(dfa.states) == 18
    assert len(dfa.delta) == 18 * len(InputSymbol)
    assert dfa.current_state == "F1_IDLE"
    assert dfa.ACCEPTING_STATES == {"F1_IDLE", "F2_IDLE", "F3_IDLE", "F4_IDLE"}


def test_dfa_language_acceptance():
    dfa = ElevatorDFA()
    accepted, final_state = dfa.accepts(["OPEN_DOOR", "CLOSE_DOOR", "STEP_UP", "ARRIVE"])
    assert accepted is True
    assert final_state == "F2_IDLE"

    rejected_mid_move, state_move = dfa.accepts(["STEP_UP"])
    assert rejected_mid_move is False
    assert state_move == "F1_MOVING_UP"

    rejected_halt, state_halt = dfa.accepts(["STEP_UP", "EMERG_STOP"])
    assert rejected_halt is False
    assert state_halt == "F1_HALT"


def test_door_motion_and_boundary_interlocks():
    dfa = ElevatorDFA()
    dfa.step(InputSymbol.OPEN_DOOR)
    assert dfa.current_state == "F1_DOOR_OPEN"

    # Cannot move while doors are open
    dfa.step(InputSymbol.STEP_UP)
    assert dfa.current_state == "F1_DOOR_OPEN"

    # Close doors and move up; cannot open doors mid-transit
    dfa.step(InputSymbol.CLOSE_DOOR)
    dfa.step(InputSymbol.STEP_UP)
    assert dfa.current_state == "F1_MOVING_UP"
    dfa.step(InputSymbol.OPEN_DOOR)
    assert dfa.current_state == "F1_MOVING_UP"

    # Boundary limits at F1 and F4
    dfa_f1 = ElevatorDFA("F1_IDLE")
    dfa_f1.step(InputSymbol.STEP_DOWN)
    assert dfa_f1.current_state == "F1_IDLE"

    dfa_f4 = ElevatorDFA("F4_IDLE")
    dfa_f4.step(InputSymbol.STEP_UP)
    assert dfa_f4.current_state == "F4_IDLE"


def test_emergency_halt_and_reset_recovery():
    dfa = ElevatorDFA("F2_MOVING_UP")
    dfa.step(InputSymbol.EMERG_STOP)
    assert dfa.current_state == "F2_HALT"
    assert dfa.is_accepting() is False

    # Other inputs remain locked in HALT
    dfa.step(InputSymbol.OPEN_DOOR)
    assert dfa.current_state == "F2_HALT"

    dfa.step(InputSymbol.RESET)
    assert dfa.current_state == "F2_IDLE"
    assert dfa.is_accepting() is True


def test_scan_scheduler_upward_and_downward():
    ctrl = ElevatorController()
    ctrl.request_floor(4)
    ctrl.request_floor(2)
    steps = ctrl.run_until_idle()
    opened = [s.to_state for s in steps if s.input_symbol == InputSymbol.OPEN_DOOR.value]
    assert opened == ["F2_DOOR_OPEN", "F4_DOOR_OPEN"]
    assert ctrl.dfa.current_state == "F4_IDLE"

    ctrl.reset_system("F4_IDLE")
    ctrl.request_floor(1)
    ctrl.request_floor(3)
    steps_down = ctrl.run_until_idle()
    opened_down = [s.to_state for s in steps_down if s.input_symbol == InputSymbol.OPEN_DOOR.value]
    assert opened_down == ["F3_DOOR_OPEN", "F1_DOOR_OPEN"]
    assert ctrl.dfa.current_state == "F1_IDLE"


def _post_json(url: str, payload: dict):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_multiport_hall_and_central_permissions():
    app_state = ElevatorAppState()
    app_state.controller.auto_run = False

    srv_f2 = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app_state, panel_floor=2))
    srv_central = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app_state, panel_floor=None))
    p_f2 = srv_f2.server_address[1]
    p_c = srv_central.server_address[1]

    t1 = threading.Thread(target=srv_f2.serve_forever, daemon=True)
    t2 = threading.Thread(target=srv_central.serve_forever, daemon=True)
    t1.start()
    t2.start()

    try:
        # Floor 2 hall panel cannot request Floor 4 before cabin doors open at Floor 2
        with pytest.raises(urllib.error.HTTPError) as exc:
            _post_json(f"http://127.0.0.1:{p_f2}/api/call", {"floor": 4})
        assert exc.value.code == 403

        # Floor 2 hall panel CAN call elevator to Floor 2
        status, snap = _post_json(f"http://127.0.0.1:{p_f2}/api/call", {"floor": 2})
        assert status == 200
        assert snap["pending_requests"] == [2]

        # Advance 3 ticks via central port: STEP_UP -> ARRIVE (F2_IDLE) -> OPEN_DOOR (F2_DOOR_OPEN)
        for _ in range(3):
            _post_json(f"http://127.0.0.1:{p_c}/api/tick", {})

        # Now doors are open at Floor 2, so Floor 2 panel can select destination Floor 4
        status2, snap2 = _post_json(f"http://127.0.0.1:{p_f2}/api/call", {"floor": 4})
        assert status2 == 200
        assert snap2["state"] == "F2_DOOR_OPEN"
        assert snap2["pending_requests"] == [4]

        # Central port serves the interactive DFA SVG diagram and returns last_transition on commands
        with urllib.request.urlopen(f"http://127.0.0.1:{p_c}/") as html_resp:
            html = html_resp.read().decode("utf-8")
        assert 'id="dfa-svg"' in html

        status3, snap3 = _post_json(f"http://127.0.0.1:{p_c}/api/command", {"symbol": "OBSTRUCT"})
        assert status3 == 200
        assert snap3["last_transition"]["from_state"] == "F2_DOOR_OPEN"
        assert snap3["last_transition"]["input_symbol"] == "OBSTRUCT"
        assert snap3["last_transition"]["to_state"] == "F2_DOOR_OPEN"
    finally:
        srv_f2.shutdown()
        srv_central.shutdown()
        srv_f2.server_close()
        srv_central.server_close()
