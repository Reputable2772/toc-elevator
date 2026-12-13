# 3-Floor Closed-Loop Multi-DFA Elevator Simulator

A minimal 3-floor (`G`, `F`, `S`) elevator simulation implemented **100% as a closed-loop composition of four Deterministic Finite Automata (DFAs)** connected by two stateless combinational dictionaries (`BIT` and `DECODER`), with zero external queues, timers, or `if/else` state logic.

## Formal Automata Architecture

Defined in [`elevator_control_fsm/fsm.py`](elevator_control_fsm/fsm.py) using $O(1)$ nested transition maps:

1. **3 Floor Button DFAs (`Btn_G`, `Btn_F`, `Btn_S`)**:
   - States: `{"idle", "requesting"}` (initial & accepting: `"idle"`).
   - Alphabet: `{"req", "000", "001", "010", "100"}`.
   - `"req"` toggles `idle <-> requesting`; receiving that floor's arrival code (`"001"`, `"010"`, or `"100"`) resets it to `"idle"`.
2. **1 Main Elevator DFA (9 States)**:
   - States: `G_idle`, `G_active`, `G_open`, `F_idle`, `F_active`, `F_open`, `S_idle`, `S_active`, `S_open`.
   - Initial state: `G_idle`; Accepting states $F$: `{"G_idle", "F_idle", "S_idle"}`.
   - Input alphabet: 3-bit mask `[S][F][G]` (`"000"`–`"111"`).
3. **Stateless Bridges**:
   - `BIT = {"idle": "0", "requesting": "1"}` $\to$ builds `elev_in = BIT[S] + BIT[F] + BIT[G]`.
   - `DECODER = {"G_open": "001", "F_open": "010", "S_open": "100"}` $\to$ emits `broadcast` to reset the matching Button DFA.

## Multi-Port Subdomain Setup

A single Python server ([`elevator_control_fsm/server.py`](elevator_control_fsm/server.py)) exposes four synchronized ports driven by a `1.2s` synchronous clock tick:

| Port | Intended Subdomain | View | Role |
|---|---|---|---|
| `8761` | `floor-g.<domain>` | Ground (`G`) Hall Panel | Toggle `Btn_G`; unlocks `G/F/S` cabin buttons when in `G_open` |
| `8762` | `floor-f.<domain>` | First (`F`) Hall Panel | Toggle `Btn_F`; unlocks `G/F/S` cabin buttons when in `F_open` |
| `8763` | `floor-s.<domain>` | Second (`S`) Hall Panel | Toggle `Btn_S`; unlocks `G/F/S` cabin buttons when in `S_open` |
| `8765` | `cabin.<domain>` | Central Control Panel | 3-floor shaft, `BIT`/`DECODER` signals, `Auto-Run/Step/Reset`, & interactive 4-DFA SVG diagram |

## Screenshots

### Central Control Panel & Interactive 4-DFA Diagram (`:8765`)
![Central Control Panel UI with Interactive 4-DFA Diagram](screenshots/central_control_panel.png)

### Floor Hall & Boarding Panel (`:8761`–`:8763`)
![First Floor (F) Hall Panel in F_open State](screenshots/hall_panel.png)

## Quick Start

### Podman Deployment

```bash
podman compose up -d --build
```

Or without compose:

```bash
podman build -t elevator-control-dfa -f Containerfile .
podman run -d --name elevator-control-dfa -p 8761-8763:8761-8763 -p 8765:8765 elevator-control-dfa
```

### Local Development & Testing (Nix Flake)

```bash
# Run automated pytest suite
nix develop --command pytest -v

# Start the multi-port server locally
nix develop --command python3 -m elevator_control_fsm.server --host 127.0.0.1 --base-port 8761
```

## Project Structure

```text
.
├── Containerfile
├── compose.yaml
├── screenshots/
│   ├── central_control_panel.png
│   └── hall_panel.png
├── flake.nix
├── flake.lock
├── pyproject.toml
├── elevator_control_fsm/
│   ├── __init__.py
│   ├── fsm.py          # 3 Button DFAs, 9-state Main DFA, BIT & DECODER
│   ├── server.py       # Multi-port HTTP server (8761-8763, 8765) & 1.2s clock loop
│   └── web/
│       ├── hall.html   # Floor hall & boarding UI (ports 8761-8763)
│       ├── index.html  # Central control panel & interactive 4-DFA diagram (port 8765)
│       ├── style.css
│       └── app.js
└── tests/
    └── test_elevator_fsm.py
```
