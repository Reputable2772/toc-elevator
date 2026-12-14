# 3-Floor Elevator DFA Simulator

A minimal 3-floor (`G`, `F`, `S`) elevator simulation powered by a **9-state Deterministic Finite Automaton (DFA)** driven directly by 3 floor request bits (`"0"` / `"1"` per floor, indexed left-to-right `[G][F][S]`), with zero queues, timers, or extra button transition tables.

## Formal Automata Architecture

Defined in [`elevator_control_fsm/fsm.py`](elevator_control_fsm/fsm.py) using a single $O(1)$ nested transition table:

1. **3 Floor Request Bits (`G` = `0`, `F` = `1`, `S` = `2`)**:
   - Each floor holds one bit (`"0"` = off, `"1"` = requested).
   - Clicking a floor button flips its bit (`"0" ↔ "1"`).
   - Joining them left-to-right forms the 3-bit input `[G][F][S]` (`"000"`–`"111"`).
2. **9-State Elevator DFA (`ELEVATOR_TABLE`)**:
   - States: `G_idle`, `G_active`, `G_open`, `F_idle`, `F_active`, `F_open`, `S_idle`, `S_active`, `S_open`.
   - Initial state: `G_idle`; Accepting states $F$: `{"G_idle", "F_idle", "S_idle"}`.
   - When the DFA enters `G_open`, `F_open`, or `S_open`, that floor's bit (`0`, `1`, or `2`) is reset to `"0"`.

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
