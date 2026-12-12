"""SCAN/LOOK request scheduler driving ElevatorDFA one transition per tick."""

from __future__ import annotations

from typing import Dict, List, Optional, Set

from .fsm import MAX_FLOOR, MIN_FLOOR, ElevatorDFA, InputSymbol, TransitionStep


class ElevatorController:
    """Queues floor requests and feeds atomic input symbols into ElevatorDFA."""

    def __init__(self, initial_state: str = ElevatorDFA.INITIAL_STATE) -> None:
        self.dfa = ElevatorDFA(initial_state=initial_state)
        self.pending_requests: Set[int] = set()
        self.direction: str = "NONE"  # "UP" | "DOWN" | "NONE"
        self.door_dwell_remaining: int = 0
        self.auto_run: bool = True

    def request_floor(self, floor: int) -> bool:
        """Queue a hall or cabin destination request for floor 1..4."""
        if not (MIN_FLOOR <= floor <= MAX_FLOOR):
            raise ValueError(f"Floor must be between {MIN_FLOOR} and {MAX_FLOOR}, got {floor}.")
        added = floor not in self.pending_requests
        self.pending_requests.add(floor)
        return added

    def dispatch_command(self, symbol: InputSymbol | str) -> TransitionStep:
        """Send an explicit symbol directly into the DFA."""
        sym = InputSymbol(symbol) if not isinstance(symbol, InputSymbol) else symbol
        step = self.dfa.step(sym)
        if sym == InputSymbol.OPEN_DOOR and self.dfa.state_info.phase == "DOOR_OPEN":
            self.door_dwell_remaining = 1
        elif sym == InputSymbol.OBSTRUCT and self.dfa.state_info.phase == "DOOR_OPEN":
            self.door_dwell_remaining = 3
        elif sym == InputSymbol.CLOSE_DOOR and self.dfa.state_info.phase == "IDLE":
            self.door_dwell_remaining = 0
        elif sym == InputSymbol.EMERG_STOP:
            self.direction = "NONE"
            self.door_dwell_remaining = 0
        return step

    def _next_direction(self, current_floor: int) -> str:
        """SCAN/LOOK: continue in current direction while requests remain ahead."""
        above = any(r > current_floor for r in self.pending_requests)
        below = any(r < current_floor for r in self.pending_requests)

        if self.direction == "UP":
            return "UP" if above else ("DOWN" if below else "NONE")
        if self.direction == "DOWN":
            return "DOWN" if below else ("UP" if above else "NONE")
        if not self.pending_requests:
            return "NONE"

        nearest = min(self.pending_requests, key=lambda r: (abs(r - current_floor), -r))
        return "UP" if nearest > current_floor else "DOWN"

    def tick(self) -> Optional[TransitionStep]:
        """Advance the elevator by at most one DFA transition."""
        info = self.dfa.state_info
        floor, phase = info.floor, info.phase

        if phase == "HALT":
            return None
        if phase in ("MOVING_UP", "MOVING_DOWN"):
            return self.dfa.step(InputSymbol.ARRIVE)
        if phase == "DOOR_OPEN":
            if self.door_dwell_remaining > 0:
                self.door_dwell_remaining -= 1
                return None
            return self.dfa.step(InputSymbol.CLOSE_DOOR)

        # phase == "IDLE"
        if floor in self.pending_requests:
            self.pending_requests.remove(floor)
            self.door_dwell_remaining = 1
            return self.dfa.step(InputSymbol.OPEN_DOOR)

        self.direction = self._next_direction(floor)
        if self.direction == "UP":
            return self.dfa.step(InputSymbol.STEP_UP)
        if self.direction == "DOWN":
            return self.dfa.step(InputSymbol.STEP_DOWN)
        return None

    def run_until_idle(self, max_ticks: int = 50) -> List[TransitionStep]:
        """Step repeatedly until all requests finish and cabin rests in IDLE."""
        executed: List[TransitionStep] = []
        for _ in range(max_ticks):
            step = self.tick()
            if step is not None:
                executed.append(step)
            if (
                not self.pending_requests
                and self.dfa.state_info.phase == "IDLE"
                and self.door_dwell_remaining == 0
            ):
                break
        return executed

    def reset_system(self, initial_state: str = ElevatorDFA.INITIAL_STATE) -> None:
        """Reset DFA, pending floor queue, and scheduler direction."""
        self.dfa.reset(initial_state=initial_state)
        self.pending_requests.clear()
        self.direction = "NONE"
        self.door_dwell_remaining = 0

    def snapshot(self, panel_floor: Optional[int] = None) -> Dict[str, object]:
        """Serialize current elevator and DFA state for JSON APIs."""
        info = self.dfa.state_info
        last_step = self.dfa.history[-1] if self.dfa.history else None
        return {
            "panel_floor": panel_floor,
            "state": info.name,
            "floor": info.floor,
            "phase": info.phase,
            "accepting": self.dfa.is_accepting(),
            "direction": self.direction,
            "pending_requests": sorted(self.pending_requests),
            "door_dwell_remaining": self.door_dwell_remaining,
            "auto_run": self.auto_run,
            "step_count": len(self.dfa.history),
            "last_transition": (
                {
                    "step_index": last_step.step_index,
                    "from_state": last_step.from_state,
                    "input_symbol": last_step.input_symbol,
                    "to_state": last_step.to_state,
                }
                if last_step
                else None
            ),
            "current_delta": self.dfa.transition_rows_for(info.name),
            "history": [
                {
                    "step_index": s.step_index,
                    "from_state": s.from_state,
                    "input_symbol": s.input_symbol,
                    "to_state": s.to_state,
                }
                for s in self.dfa.history[-25:]
            ],
        }
