"""Pure 18-state Deterministic Finite Automaton (DFA) for a 4-floor Elevator.

Formal 5-tuple:
    M = (Q, Sigma, delta, q0, F)
where:
    Q     = 18 states encoding (floor in {1..4}, phase in {IDLE, DOOR_OPEN, MOVING_UP, MOVING_DOWN, HALT})
    Sigma = {STEP_UP, STEP_DOWN, ARRIVE, OPEN_DOOR, CLOSE_DOOR, OBSTRUCT, EMERG_STOP, RESET}
    delta : Q x Sigma -> Q  (total deterministic transition function; 18 x 8 = 144 rules)
    q0    = F1_IDLE
    F     = {F1_IDLE, F2_IDLE, F3_IDLE, F4_IDLE} (safe resting states)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List, Tuple


MIN_FLOOR = 1
MAX_FLOOR = 4


class InputSymbol(str, Enum):
    """Input alphabet Sigma of the Elevator DFA."""

    STEP_UP = "STEP_UP"
    STEP_DOWN = "STEP_DOWN"
    ARRIVE = "ARRIVE"
    OPEN_DOOR = "OPEN_DOOR"
    CLOSE_DOOR = "CLOSE_DOOR"
    OBSTRUCT = "OBSTRUCT"
    EMERG_STOP = "EMERG_STOP"
    RESET = "RESET"


@dataclass(frozen=True)
class StateInfo:
    """Metadata parsed from a formal DFA state name."""

    name: str
    floor: int
    phase: str


@dataclass(frozen=True)
class TransitionStep:
    """Single recorded transition delta(from_state, input_symbol) = to_state."""

    step_index: int
    from_state: str
    input_symbol: str
    to_state: str


def _build_states() -> Dict[str, StateInfo]:
    """Construct the 18-state set Q."""
    states: Dict[str, StateInfo] = {}
    for floor in range(MIN_FLOOR, MAX_FLOOR + 1):
        states[f"F{floor}_IDLE"] = StateInfo(f"F{floor}_IDLE", floor, "IDLE")
        states[f"F{floor}_DOOR_OPEN"] = StateInfo(f"F{floor}_DOOR_OPEN", floor, "DOOR_OPEN")
        if floor < MAX_FLOOR:
            states[f"F{floor}_MOVING_UP"] = StateInfo(f"F{floor}_MOVING_UP", floor, "MOVING_UP")
        if floor > MIN_FLOOR:
            states[f"F{floor}_MOVING_DOWN"] = StateInfo(f"F{floor}_MOVING_DOWN", floor, "MOVING_DOWN")
        states[f"F{floor}_HALT"] = StateInfo(f"F{floor}_HALT", floor, "HALT")
    return states


def _build_delta(states: Dict[str, StateInfo]) -> Dict[Tuple[str, InputSymbol], str]:
    """Construct the total deterministic transition function delta: Q x Sigma -> Q."""
    delta: Dict[Tuple[str, InputSymbol], str] = {}

    for state, info in states.items():
        f, phase = info.floor, info.phase
        # Default self-loop enforces interlocks unless explicitly allowed below.
        for sym in InputSymbol:
            delta[(state, sym)] = state

        if phase == "IDLE":
            if f < MAX_FLOOR:
                delta[(state, InputSymbol.STEP_UP)] = f"F{f}_MOVING_UP"
            if f > MIN_FLOOR:
                delta[(state, InputSymbol.STEP_DOWN)] = f"F{f}_MOVING_DOWN"
            delta[(state, InputSymbol.OPEN_DOOR)] = f"F{f}_DOOR_OPEN"
            delta[(state, InputSymbol.EMERG_STOP)] = f"F{f}_HALT"

        elif phase == "DOOR_OPEN":
            delta[(state, InputSymbol.CLOSE_DOOR)] = f"F{f}_IDLE"
            delta[(state, InputSymbol.EMERG_STOP)] = f"F{f}_HALT"

        elif phase == "MOVING_UP":
            delta[(state, InputSymbol.ARRIVE)] = f"F{f + 1}_IDLE"
            delta[(state, InputSymbol.EMERG_STOP)] = f"F{f}_HALT"

        elif phase == "MOVING_DOWN":
            delta[(state, InputSymbol.ARRIVE)] = f"F{f - 1}_IDLE"
            delta[(state, InputSymbol.EMERG_STOP)] = f"F{f}_HALT"

        elif phase == "HALT":
            delta[(state, InputSymbol.RESET)] = f"F{f}_IDLE"

    return delta


class ElevatorDFA:
    """Deterministic Finite Automaton governing 4-floor elevator state transitions."""

    INITIAL_STATE = "F1_IDLE"
    ACCEPTING_STATES = frozenset({f"F{f}_IDLE" for f in range(MIN_FLOOR, MAX_FLOOR + 1)})

    def __init__(self, initial_state: str = INITIAL_STATE) -> None:
        self.states: Dict[str, StateInfo] = _build_states()
        if initial_state not in self.states:
            raise ValueError(f"Unknown initial state: {initial_state}")
        self.delta: Dict[Tuple[str, InputSymbol], str] = _build_delta(self.states)
        self.current_state: str = initial_state
        self.history: List[TransitionStep] = []

    @property
    def state_info(self) -> StateInfo:
        return self.states[self.current_state]

    def is_accepting(self) -> bool:
        """Return True iff the current state belongs to accepting set F."""
        return self.current_state in self.ACCEPTING_STATES

    def step(self, symbol: InputSymbol | str) -> TransitionStep:
        """Apply one transition delta(current_state, symbol) -> next_state."""
        sym = InputSymbol(symbol) if not isinstance(symbol, InputSymbol) else symbol
        next_state = self.delta[(self.current_state, sym)]
        record = TransitionStep(
            step_index=len(self.history) + 1,
            from_state=self.current_state,
            input_symbol=sym.value,
            to_state=next_state,
        )
        self.current_state = next_state
        self.history.append(record)
        return record

    def accepts(self, symbols: Iterable[InputSymbol | str]) -> Tuple[bool, str]:
        """Evaluate delta*(q0, w) on an input sequence w and return (accepted, final_state)."""
        state = self.INITIAL_STATE
        for raw in symbols:
            sym = InputSymbol(raw) if not isinstance(raw, InputSymbol) else raw
            state = self.delta[(state, sym)]
        return (state in self.ACCEPTING_STATES, state)

    def reset(self, initial_state: str = INITIAL_STATE) -> None:
        """Reset DFA back to q0 and clear history."""
        if initial_state not in self.states:
            raise ValueError(f"Unknown initial state: {initial_state}")
        self.current_state = initial_state
        self.history.clear()

    def transition_rows_for(self, state: str) -> List[Dict[str, str]]:
        """Return all 8 transitions from a given state for UI display."""
        return [
            {
                "state": state,
                "input": sym.value,
                "next_state": self.delta[(state, sym)],
            }
            for sym in InputSymbol
        ]
