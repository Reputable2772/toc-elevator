# Elevator Control System Using a Deterministic Finite Automaton (DFA)

A minimal 4-floor elevator simulator powered by a pure **5-tuple Deterministic Finite Automaton (DFA)**, paired with a SCAN/LOOK scheduler, a multi-port web interface for subdomain deployment, and Podman containerization.

## Formal TOC Model

The controller is defined formally as $M = (Q, \Sigma, \delta, q_0, F)$ in [`elevator_control_fsm/fsm.py`](elevator_control_fsm/fsm.py):

- **$Q$ (18 states)**:
  - `F1_IDLE` .. `F4_IDLE` (doors closed, stationary)
  - `F1_DOOR_OPEN` .. `F4_DOOR_OPEN` (doors open at floor)
  - `F1_MOVING_UP` .. `F3_MOVING_UP` (ascending between floors)
  - `F2_MOVING_DOWN` .. `F4_MOVING_DOWN` (descending between floors)
  - `F1_HALT` .. `F4_HALT` (emergency stop lock)
- **$\Sigma$ (8 input symbols)**: `STEP_UP`, `STEP_DOWN`, `ARRIVE`, `OPEN_DOOR`, `CLOSE_DOOR`, `OBSTRUCT`, `EMERG_STOP`, `RESET`
- **$\delta : Q \times \Sigma \to Q$**: Total 144-entry transition table enforcing door interlocks, motion interlocks, floor boundaries, and emergency halts via deterministic rules.
- **$q_0$**: `F1_IDLE`
- **$F$ (accepting states)**: `{F1_IDLE, F2_IDLE, F3_IDLE, F4_IDLE}`

## Multi-Port Subdomain Architecture

A single Python server ([`elevator_control_fsm/server.py`](elevator_control_fsm/server.py)) shares one thread-safe DFA + SCAN scheduler ([`elevator_control_fsm/controller.py`](elevator_control_fsm/controller.py)) and a 1.0s background ticker across five ports:

| Port | Intended Subdomain | View | Behavior |
|---|---|---|---|
| `8761` | `floor1.<domain>` | Floor 1 Hall Panel | Call F1; unlocks cabin buttons `1–4`, `CLOSE_DOOR`, `OBSTRUCT` when in `F1_DOOR_OPEN` |
| `8762` | `floor2.<domain>` | Floor 2 Hall Panel | Call F2; unlocks cabin buttons when in `F2_DOOR_OPEN` |
| `8763` | `floor3.<domain>` | Floor 3 Hall Panel | Call F3; unlocks cabin buttons when in `F3_DOOR_OPEN` |
| `8764` | `floor4.<domain>` | Floor 4 Hall Panel | Call F4; unlocks cabin buttons when in `F4_DOOR_OPEN` |
| `8765` | `cabin.<domain>` | Central Shaft & DFA Inspector | Full 4-floor shaft, `Auto-Run / Pause`, `Step Tick`, direct $\Sigma$ inputs, live $\delta(q, \sigma)$ table & trace |

## Quick Start

### Podman (Recommended for Deployment)

```bash
podman compose up -d --build
```

Or without compose:

```bash
podman build -t elevator-control-dfa -f Containerfile .
podman run -d --name elevator-control-dfa -p 8761-8765:8761-8765 elevator-control-dfa
```

### Local Development & Testing (Nix Flake)

```bash
# Run automated test suite
nix develop --command pytest -v

# Start the 5-port server locally
nix develop --command python3 -m elevator_control_fsm.server --host 127.0.0.1 --base-port 8761
```

## Project Structure

```text
.
├── Containerfile
├── compose.yaml
├── flake.nix
├── flake.lock
├── pyproject.toml
├── elevator_control_fsm/
│   ├── __init__.py
│   ├── fsm.py          # Pure 18-state DFA M = (Q, Sigma, delta, q0, F)
│   ├── controller.py   # SCAN scheduler & dwell timer
│   ├── server.py       # Multi-port HTTP server (8761-8765) & 1.0s ticker
│   └── web/
│       ├── hall.html   # Floor hall & boarding UI (ports 8761-8764)
│       ├── index.html  # Central shaft & DFA inspector (port 8765)
│       ├── style.css
│       └── app.js
└── tests/
    └── test_elevator_fsm.py
```
