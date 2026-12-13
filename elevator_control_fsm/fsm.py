"""3-Floor Closed-Loop Multi-DFA Elevator System.

Composition of four Deterministic Finite Automata (DFAs):
    1. Three 2-state Floor Button DFAs (Btn_G, Btn_F, Btn_S)
    2. One 9-state Main Elevator DFA (G/F/S x idle/active/open)
connected by two stateless combinational lookup maps: BIT and DECODER.
"""

from __future__ import annotations

from typing import Dict, List


FLOORS = ("G", "F", "S")
FLOOR_CODES: Dict[str, str] = {"G": "001", "F": "010", "S": "100"}
ELEVATOR_INPUTS = ("000", "001", "010", "011", "100", "101", "110", "111")
BROADCASTS = ("000", "001", "010", "100")

# Stateless combinational bridges (zero memory)
BIT: Dict[str, str] = {"idle": "0", "requesting": "1"}
DECODER: Dict[str, str] = {"G_open": "001", "F_open": "010", "S_open": "100"}

# Accepting states F of the Main Elevator DFA
ACCEPTING_STATES = frozenset({"G_idle", "F_idle", "S_idle"})


def _build_button_transitions() -> Dict[str, Dict[str, Dict[str, str]]]:
    """Build 2-state toggle-latch transition tables for Btn_G, Btn_F, Btn_S."""
    tables: Dict[str, Dict[str, Dict[str, str]]] = {}
    for floor, reset_code in FLOOR_CODES.items():
        idle_row: Dict[str, str] = {"req": "requesting"}
        req_row: Dict[str, str] = {"req": "idle"}
        for code in BROADCASTS:
            idle_row[code] = "idle"
            req_row[code] = "idle" if code == reset_code else "requesting"
        tables[floor] = {"idle": idle_row, "requesting": req_row}
    return tables


BUTTON_TRANSITIONS: Dict[str, Dict[str, Dict[str, str]]] = _build_button_transitions()

ELEVATOR_TRANSITIONS: Dict[str, Dict[str, str]] = {
    "G_idle": {
        "000": "G_idle", "001": "G_open", "010": "G_active", "011": "G_open",
        "100": "G_active", "101": "G_open", "110": "G_active", "111": "G_open",
    },
    "G_active": {
        "000": "G_idle", "001": "G_open", "010": "F_active", "011": "G_open",
        "100": "F_active", "101": "G_open", "110": "F_active", "111": "G_open",
    },
    "G_open": {
        "000": "G_idle", "001": "G_open", "010": "F_active", "011": "G_open",
        "100": "F_active", "101": "G_open", "110": "F_active", "111": "G_open",
    },
    "F_idle": {
        "000": "F_idle", "001": "F_active", "010": "F_open", "011": "F_open",
        "100": "F_active", "101": "F_active", "110": "F_open", "111": "F_open",
    },
    "F_active": {
        "000": "F_idle", "001": "G_active", "010": "F_open", "011": "F_open",
        "100": "S_active", "101": "S_active", "110": "F_open", "111": "F_open",
    },
    "F_open": {
        "000": "F_idle", "001": "G_active", "010": "F_open", "011": "F_open",
        "100": "S_active", "101": "S_active", "110": "F_open", "111": "F_open",
    },
    "S_idle": {
        "000": "S_idle", "001": "S_active", "010": "S_active", "011": "S_active",
        "100": "S_open", "101": "S_open", "110": "S_open", "111": "S_open",
    },
    "S_active": {
        "000": "S_idle", "001": "F_active", "010": "F_active", "011": "F_active",
        "100": "S_open", "101": "S_open", "110": "S_open", "111": "S_open",
    },
    "S_open": {
        "000": "S_idle", "001": "F_active", "010": "F_active", "011": "F_active",
        "100": "S_open", "101": "S_open", "110": "S_open", "111": "S_open",
    },
}


class ElevatorSystem:
    """Closed-loop composition of 3 Button DFAs and 1 Main Elevator DFA."""

    def __init__(self) -> None:
        self.elev_state: str = "G_idle"
        self.buttons: Dict[str, str] = {f: "idle" for f in FLOORS}
        self.last_input: str = "000"
        self.last_broadcast: str = "000"
        self.history: List[Dict[str, object]] = []

    def press(self, floor: str) -> str:
        """Send 'req' to one Floor Button DFA (toggles idle <-> requesting)."""
        if floor not in FLOORS:
            raise ValueError(f"Unknown floor '{floor}'. Expected one of {FLOORS}.")
        self.buttons[floor] = BUTTON_TRANSITIONS[floor][self.buttons[floor]]["req"]
        return self.buttons[floor]

    def tick(self) -> Dict[str, object]:
        """Execute one synchronous closed-loop clock cycle across all 4 DFAs."""
        elev_in = BIT[self.buttons["S"]] + BIT[self.buttons["F"]] + BIT[self.buttons["G"]]
        prev_elev = self.elev_state
        next_elev = ELEVATOR_TRANSITIONS[prev_elev][elev_in]
        broadcast = DECODER.get(next_elev, "000")

        for f in FLOORS:
            self.buttons[f] = BUTTON_TRANSITIONS[f][self.buttons[f]][broadcast]

        self.elev_state = next_elev
        self.last_input = elev_in
        self.last_broadcast = broadcast

        step = {
            "step_index": len(self.history) + 1,
            "from_state": prev_elev,
            "input_symbol": elev_in,
            "to_state": next_elev,
            "broadcast": broadcast,
        }
        self.history.append(step)
        return step

    def reset(self) -> None:
        """Reset all 4 DFAs back to initial states."""
        self.elev_state = "G_idle"
        self.buttons = {f: "idle" for f in FLOORS}
        self.last_input = "000"
        self.last_broadcast = "000"
        self.history.clear()

    def current_delta_rows(self) -> List[Dict[str, str]]:
        """Return all 8 transitions from the current Elevator DFA state."""
        return [
            {"state": self.elev_state, "input": code, "next_state": ELEVATOR_TRANSITIONS[self.elev_state][code]}
            for code in ELEVATOR_INPUTS
        ]

    def snapshot(self, panel_floor: str | None = None, auto_run: bool = True) -> Dict[str, object]:
        """Serialize current state of all 4 DFAs for the HTTP API."""
        floor, phase = self.elev_state.split("_", 1)
        last_step = self.history[-1] if self.history else None
        return {
            "panel_floor": panel_floor,
            "elev_state": self.elev_state,
            "floor": floor,
            "phase": phase,
            "accepting": self.elev_state in ACCEPTING_STATES,
            "buttons": dict(self.buttons),
            "last_input": self.last_input,
            "last_broadcast": self.last_broadcast,
            "auto_run": auto_run,
            "step_count": len(self.history),
            "last_transition": last_step,
            "current_delta": self.current_delta_rows(),
            "history": self.history[-25:],
        }
