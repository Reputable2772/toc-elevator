"""3-Floor Elevator DFA Simulator.

Floors are indexed left-to-right from Ground to Second:
  0 -> Ground (G),  1 -> First (F),  2 -> Second (S)

Each floor holds a single bit ("0" = off, "1" = requested).
Combining the 3 bits gives the 3-bit input [G][F][S] for the 9-state Elevator DFA.
"""

FLOORS = ("G", "F", "S")
FLOOR_INDEX = {"G": 0, "F": 1, "S": 2}
ELEVATOR_TO_INDEX = {"G_open": 0, "F_open": 1, "S_open": 2}
ELEVATOR_INPUTS = ("000", "100", "010", "110", "001", "101", "011", "111")

# Accepting states (F) of the Main Elevator DFA: safe resting positions
ACCEPTING_STATES = frozenset({"G_idle", "F_idle", "S_idle"})

# Transition table for the 9-state Elevator DFA:
#   ELEVATOR_TABLE[current_state][3_bit_input_[G][F][S]] -> next_state
ELEVATOR_TABLE = {
    "G_idle": {
        "000": "G_idle", "100": "G_open", "010": "G_active", "110": "G_open",
        "001": "G_active", "101": "G_open", "011": "G_active", "111": "G_open",
    },
    "G_active": {
        "000": "G_idle", "100": "G_open", "010": "F_active", "110": "G_open",
        "001": "F_active", "101": "G_open", "011": "F_active", "111": "G_open",
    },
    "G_open": {
        "000": "G_idle", "100": "G_open", "010": "F_active", "110": "G_open",
        "001": "F_active", "101": "G_open", "011": "F_active", "111": "G_open",
    },
    "F_idle": {
        "000": "F_idle", "100": "F_active", "010": "F_open", "110": "F_open",
        "001": "F_active", "101": "F_active", "011": "F_open", "111": "F_open",
    },
    "F_active": {
        "000": "F_idle", "100": "G_active", "010": "F_open", "110": "F_open",
        "001": "S_active", "101": "S_active", "011": "F_open", "111": "F_open",
    },
    "F_open": {
        "000": "F_idle", "100": "G_active", "010": "F_open", "110": "F_open",
        "001": "S_active", "101": "S_active", "011": "F_open", "111": "F_open",
    },
    "S_idle": {
        "000": "S_idle", "100": "S_active", "010": "S_active", "110": "S_active",
        "001": "S_open", "101": "S_open", "011": "S_open", "111": "S_open",
    },
    "S_active": {
        "000": "S_idle", "100": "F_active", "010": "F_active", "110": "F_active",
        "001": "S_open", "101": "S_open", "011": "S_open", "111": "S_open",
    },
    "S_open": {
        "000": "S_idle", "100": "F_active", "010": "F_active", "110": "F_active",
        "001": "S_open", "101": "S_open", "011": "S_open", "111": "S_open",
    },
}


class ElevatorSystem:
    """9-state Elevator DFA driven by a 3-bit floor request register [G, F, S]."""

    def __init__(self) -> None:
        self.elev_state = "G_idle"       # Current Elevator DFA state
        self.bits = ["0", "0", "0"]      # Floor request bits [G, F, S] ("0" or "1")
        self.last_input = "000"          # Last [G][F][S] input sent to Elevator DFA
        self.last_cleared = "none"       # Floor cleared on last tick ("G"/"F"/"S"/"none")
        self.history = []                # Past ticks for the UI trace table

    def press(self, floor: str) -> str:
        """Flip the bit ('0' <-> '1') for the clicked floor."""
        if floor not in FLOOR_INDEX:
            raise ValueError(f"Unknown floor '{floor}'. Expected one of {FLOORS}.")
        idx = FLOOR_INDEX[floor]
        self.bits[idx] = "1" if self.bits[idx] == "0" else "0"
        return self.bits[idx]

    def tick(self) -> dict:
        """Advance the Elevator DFA by 1 step and clear the opened floor's bit."""
        # Step 1: Join the 3 floor bits into [G][F][S]
        elev_in = "".join(self.bits)

        # Step 2: Look up the next Elevator DFA state
        prev_elev = self.elev_state
        next_elev = ELEVATOR_TABLE[prev_elev][elev_in]

        # Step 3: If doors opened at a floor, flip that floor's bit back to "0"
        opened_idx = ELEVATOR_TO_INDEX.get(next_elev)
        if opened_idx is not None:
            self.bits[opened_idx] = "0"

        # Save new state and record step for the UI trace
        self.elev_state = next_elev
        self.last_input = elev_in
        self.last_cleared = FLOORS[opened_idx] if opened_idx is not None else "none"

        step = {
            "step_index": len(self.history) + 1,
            "from_state": prev_elev,
            "input_symbol": elev_in,
            "to_state": next_elev,
            "broadcast": self.last_cleared,
        }
        self.history.append(step)
        return step

    def reset(self) -> None:
        """Reset Elevator DFA to G_idle and all floor bits to '0'."""
        self.elev_state = "G_idle"
        self.bits = ["0", "0", "0"]
        self.last_input = "000"
        self.last_cleared = "none"
        self.history.clear()
