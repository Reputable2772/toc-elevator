const mode = document.body.dataset.mode;
let myFloor = null;
const SVG_NS = "http://www.w3.org/2000/svg";
let diagramBuilt = false;

const FLOOR_Y = { 4: 80, 3: 190, 2: 300, 1: 410 };
const NODE_W = 132;
const NODE_H = 36;

function buildNodeLayout() {
  const nodes = {};
  for (let f = 1; f <= 4; f++) {
    const y = FLOOR_Y[f];
    nodes[`F${f}_IDLE`] = { x: 340, y, phase: "IDLE", accepting: true };
    nodes[`F${f}_DOOR_OPEN`] = { x: 785, y, phase: "DOOR_OPEN", accepting: false };
    nodes[`F${f}_HALT`] = { x: 1005, y, phase: "HALT", accepting: false };
    if (f < 4) nodes[`F${f}_MOVING_UP`] = { x: 115, y: y - 55, phase: "MOVING_UP", accepting: false };
    if (f > 1) nodes[`F${f}_MOVING_DOWN`] = { x: 565, y: y + 55, phase: "MOVING_DOWN", accepting: false };
  }
  return nodes;
}

function buildEdgeSpecs() {
  const edges = [];
  for (let f = 1; f <= 4; f++) {
    const y = FLOOR_Y[f];
    if (f < 4) {
      edges.push({
        from: `F${f}_IDLE`, to: `F${f}_MOVING_UP`, input: "STEP_UP", label: "STEP_UP",
        d: `M 274 ${y - 6} L 181 ${y - 49}`, lx: 206, ly: y - 34,
      });
      edges.push({
        from: `F${f}_MOVING_UP`, to: `F${f + 1}_IDLE`, input: "ARRIVE", label: "ARRIVE",
        d: `M 181 ${y - 61} L 274 ${FLOOR_Y[f + 1] + 6}`, lx: 206, ly: y - 78,
      });
    }
    if (f > 1) {
      edges.push({
        from: `F${f}_IDLE`, to: `F${f}_MOVING_DOWN`, input: "STEP_DOWN", label: "STEP_DOWN",
        d: `M 406 ${y + 6} L 499 ${y + 49}`, lx: 468, ly: y + 24,
      });
      edges.push({
        from: `F${f}_MOVING_DOWN`, to: `F${f - 1}_IDLE`, input: "ARRIVE", label: "ARRIVE",
        d: `M 499 ${y + 61} L 406 ${FLOOR_Y[f - 1] - 6}`, lx: 472, ly: y + 86,
      });
    }
    edges.push({
      from: `F${f}_IDLE`, to: `F${f}_DOOR_OPEN`, input: "OPEN_DOOR", label: "OPEN_DOOR",
      d: `M 406 ${y - 6} Q 565 ${y - 30} 719 ${y - 6}`, lx: 565, ly: y - 22,
    });
    edges.push({
      from: `F${f}_DOOR_OPEN`, to: `F${f}_IDLE`, input: "CLOSE_DOOR", label: "CLOSE_DOOR",
      d: `M 719 ${y + 6} Q 565 ${y + 30} 406 ${y + 6}`, lx: 565, ly: y + 27,
    });
    edges.push({
      from: `F${f}_DOOR_OPEN`, to: `F${f}_DOOR_OPEN`, input: "OBSTRUCT", label: "OBSTRUCT",
      d: `M 768 ${y - 18} C 756 ${y - 48}, 814 ${y - 48}, 802 ${y - 18}`, lx: 785, ly: y - 44,
    });
    edges.push({
      from: `F${f}_DOOR_OPEN`, to: `F${f}_HALT`, input: "EMERG_STOP", label: "EMERG_STOP",
      d: `M 851 ${y} L 939 ${y}`, lx: 895, ly: y - 8,
    });
    edges.push({
      from: `F${f}_IDLE`, to: `F${f}_HALT`, input: "EMERG_STOP", label: "EMERG_STOP",
      d: `M 372 ${y - 22} Q 688 ${y - 74} 988 ${y - 18}`, lx: 688, ly: y - 54,
    });
    edges.push({
      from: `F${f}_HALT`, to: `F${f}_IDLE`, input: "RESET", label: "RESET",
      d: `M 956 ${y - 16} Q 688 ${y - 52} 396 ${y - 19}`, lx: 688, ly: y - 34,
    });
  }
  return edges;
}

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  return el;
}

function buildDfaDiagram() {
  const svg = document.getElementById("dfa-svg");
  if (!svg || diagramBuilt) return;
  svg.setAttribute("viewBox", "0 0 1120 490");

  const edgesLayer = document.getElementById("dfa-edges");
  const nodesLayer = document.getElementById("dfa-nodes");
  const nodes = buildNodeLayout();
  const edges = buildEdgeSpecs();

  // Start arrow into q0 = F1_IDLE
  edgesLayer.appendChild(svgEl("path", {
    d: `M 232 ${FLOOR_Y[1]} L 268 ${FLOOR_Y[1]}`,
    stroke: "#38bdf8", "stroke-width": 2, fill: "none", "marker-end": "url(#arrow-active)",
  }));
  const q0Txt = svgEl("text", { x: 240, y: FLOOR_Y[1] - 10, fill: "#38bdf8", "font-size": 10.5, "font-family": "ui-monospace, monospace" });
  q0Txt.textContent = "q0";
  edgesLayer.appendChild(q0Txt);

  for (const edge of edges) {
    const g = svgEl("g", {
      class: "dfa-edge",
      "data-from": edge.from,
      "data-to": edge.to,
      "data-input": edge.input,
    });
    g.appendChild(svgEl("path", { d: edge.d, "marker-end": "url(#arrow)" }));
    const label = svgEl("text", { x: edge.lx, y: edge.ly, "text-anchor": "middle" });
    label.textContent = edge.label;
    g.appendChild(label);

    const fire = async () => {
      if (!g.classList.contains("outgoing")) return;
      const res = await apiPost("/api/command", { symbol: edge.input });
      if (res.ok) render(res.data);
    };
    g.addEventListener("click", fire);
    g.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fire();
      }
    });
    edgesLayer.appendChild(g);
  }

  for (const [name, info] of Object.entries(nodes)) {
    const g = svgEl("g", { class: `dfa-node phase-${info.phase}`, "data-state": name });
    g.appendChild(svgEl("rect", {
      class: "node-pulse",
      x: info.x - NODE_W / 2 - 4, y: info.y - NODE_H / 2 - 4,
      width: NODE_W + 8, height: NODE_H + 8, rx: 22,
    }));
    if (info.accepting) {
      g.appendChild(svgEl("rect", {
        class: "node-ring",
        x: info.x - NODE_W / 2 - 4, y: info.y - NODE_H / 2 - 4,
        width: NODE_W + 8, height: NODE_H + 8, rx: 22,
      }));
    }
    g.appendChild(svgEl("rect", {
      class: "node-box",
      x: info.x - NODE_W / 2, y: info.y - NODE_H / 2,
      width: NODE_W, height: NODE_H, rx: 18,
    }));
    const txt = svgEl("text", { x: info.x, y: info.y });
    txt.textContent = name;
    g.appendChild(txt);
    nodesLayer.appendChild(g);
  }

  diagramBuilt = true;
}

function updateDfaDiagram(snap) {
  if (!diagramBuilt) buildDfaDiagram();
  const last = snap.last_transition;

  document.querySelectorAll("#dfa-nodes .dfa-node").forEach((node) => {
    node.classList.toggle("active-node", node.dataset.state === snap.state);
  });

  document.querySelectorAll("#dfa-edges .dfa-edge").forEach((edge) => {
    const isOutgoing = edge.dataset.from === snap.state;
    const isActive = Boolean(
      last &&
      edge.dataset.from === last.from_state &&
      edge.dataset.to === last.to_state &&
      edge.dataset.input === last.input_symbol
    );
    edge.classList.toggle("outgoing", isOutgoing);
    edge.classList.toggle("active-edge", isActive);
    if (isOutgoing) edge.setAttribute("tabindex", "0");
    else edge.removeAttribute("tabindex");

    const path = edge.querySelector("path");
    path.setAttribute(
      "marker-end",
      isActive ? "url(#arrow-active)" : isOutgoing ? "url(#arrow-out)" : "url(#arrow)"
    );
  });

  const badge = document.getElementById("diagram-last-edge");
  if (badge) {
    badge.textContent = last
      ? `δ(${last.from_state}, ${last.input_symbol}) = ${last.to_state}`
      : `q₀ = ${snap.state}`;
    badge.className = phaseBadgeClass(snap.phase);
  }
}

async function apiGet(path) {
  const res = await fetch(path);
  return res.json();
}

async function apiPost(path, payload = {}) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return { ok: res.ok, data: await res.json() };
}

function phaseBadgeClass(phase) {
  if (phase === "DOOR_OPEN") return "badge badge-door";
  if (phase === "MOVING_UP" || phase === "MOVING_DOWN") return "badge badge-moving";
  if (phase === "HALT") return "badge badge-halt";
  return "badge badge-idle";
}

function dirGlyph(phase) {
  if (phase === "MOVING_UP") return "▲";
  if (phase === "MOVING_DOWN") return "▼";
  if (phase === "HALT") return "■";
  return "●";
}

function renderHall(snap) {
  myFloor = snap.panel_floor;
  document.title = `Floor ${myFloor} Hall Panel — Elevator DFA`;
  document.getElementById("hall-title").textContent = `Floor ${myFloor} Hall Panel`;

  const badge = document.getElementById("badge-phase");
  badge.textContent = snap.state;
  badge.className = phaseBadgeClass(snap.phase);

  document.getElementById("hall-cabin-floor").textContent = `F${snap.floor}`;
  document.getElementById("hall-dir").textContent = dirGlyph(snap.phase);

  const doorsOpenHere = snap.state === `F${myFloor}_DOOR_OPEN`;
  document.getElementById("hall-door").textContent =
    snap.phase === "HALT"
      ? "HALTED"
      : snap.phase === "DOOR_OPEN"
      ? `OPEN (F${snap.floor}, ${snap.door_dwell_remaining + 1}s)`
      : "CLOSED";

  const callBtn = document.getElementById("btn-hall-call");
  const pendingSet = new Set(snap.pending_requests);
  callBtn.classList.toggle("pending", pendingSet.has(myFloor));
  callBtn.textContent = pendingSet.has(myFloor) ? `Elevator Requested for Floor ${myFloor}` : `Call Elevator to Floor ${myFloor}`;

  const boardingBox = document.getElementById("boarding-box");
  boardingBox.classList.toggle("locked", !doorsOpenHere);
  boardingBox.querySelectorAll("button").forEach((b) => {
    const isEmergency = b.dataset.cmd === "EMERG_STOP";
    b.disabled = !doorsOpenHere && !isEmergency;
  });

  document.querySelectorAll("[data-call]").forEach((btn) => {
    btn.classList.toggle("pending", pendingSet.has(Number(btn.dataset.call)));
  });

  const msg = document.getElementById("hall-msg");
  if (snap.phase === "HALT") {
    msg.textContent = `Emergency halt active at Floor ${snap.floor}. Reset from central panel.`;
  } else if (doorsOpenHere) {
    msg.textContent = `Doors are open on Floor ${myFloor}. Select your destination floor inside.`;
  } else {
    msg.textContent = `Cabin is currently at Floor ${snap.floor} (${snap.phase}).`;
  }
}

function renderCentral(snap) {
  const badge = document.getElementById("badge-phase");
  badge.textContent = snap.state;
  badge.className = phaseBadgeClass(snap.phase);

  const cabin = document.getElementById("cabin");
  cabin.className = `cabin floor-${snap.floor}`;
  if (snap.phase === "DOOR_OPEN") cabin.classList.add("door-open");
  if (snap.phase === "HALT") cabin.classList.add("halted");

  document.getElementById("cabin-floor").textContent = `F${snap.floor}`;
  document.getElementById("cabin-dir").textContent = dirGlyph(snap.phase);

  document.getElementById("kv-accept").textContent = snap.accepting ? "YES" : "NO";
  document.getElementById("kv-dir").textContent = snap.direction;
  document.getElementById("kv-queue").textContent = `[${snap.pending_requests.join(", ")}]`;
  document.getElementById("kv-steps").textContent = String(snap.step_count);

  const acceptPill = document.getElementById("accept-pill");
  acceptPill.textContent = snap.accepting ? "q ∈ F (Accepting)" : "q ∉ F (Active / Non-Accepting)";
  acceptPill.className = snap.accepting ? "badge badge-accept" : "badge badge-nonaccept";

  const autoBtn = document.getElementById("btn-auto");
  autoBtn.textContent = snap.auto_run ? "Auto-Run: ON" : "Auto-Run: OFF";
  autoBtn.classList.toggle("active", snap.auto_run);

  const pendingSet = new Set(snap.pending_requests);
  document.querySelectorAll("[data-call]").forEach((btn) => {
    btn.classList.toggle("pending", pendingSet.has(Number(btn.dataset.call)));
  });

  const last = snap.last_transition;
  const banner = document.getElementById("transition-banner");
  banner.innerHTML = last
    ? `Step #${last.step_index}: &delta;(<code>${last.from_state}</code>, <code>${last.input_symbol}</code>) = <code>${last.to_state}</code>`
    : `Ready at initial state <code>${snap.state}</code>.`;

  document.getElementById("current-delta-body").innerHTML = snap.current_delta
    .map((r) => {
      const active = last && last.from_state === r.state && last.input_symbol === r.input;
      return `<tr class="${active ? "active-row" : ""}"><td>${r.state}</td><td>${r.input}</td><td>${r.next_state}</td></tr>`;
    })
    .join("");

  document.getElementById("trace-body").innerHTML = [...snap.history]
    .reverse()
    .map((s) => `<tr><td>${s.step_index}</td><td>${s.from_state}</td><td>${s.input_symbol}</td><td>${s.to_state}</td></tr>`)
    .join("");

  updateDfaDiagram(snap);
}

function render(snap) {
  if (mode === "hall") renderHall(snap);
  else renderCentral(snap);
}

async function refresh() {
  const snap = await apiGet("/api/state");
  render(snap);
}

async function init() {
  await refresh();

  if (mode === "hall") {
    document.getElementById("btn-hall-call").addEventListener("click", async () => {
      const res = await apiPost("/api/call", { floor: myFloor });
      if (res.ok) render(res.data);
    });
  } else {
    document.getElementById("btn-auto").addEventListener("click", async () => {
      const res = await apiPost("/api/auto", {});
      if (res.ok) render(res.data);
    });
    document.getElementById("btn-tick").addEventListener("click", async () => {
      const res = await apiPost("/api/tick", {});
      if (res.ok) render(res.data);
    });
    document.getElementById("btn-reset-all").addEventListener("click", async () => {
      const res = await apiPost("/api/reset", {});
      if (res.ok) render(res.data);
    });
  }

  document.querySelectorAll("[data-call]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await apiPost("/api/call", { floor: Number(btn.dataset.call) });
      if (res.ok) render(res.data);
    });
  });

  document.querySelectorAll("[data-cmd]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await apiPost("/api/command", { symbol: btn.dataset.cmd });
      if (res.ok) render(res.data);
    });
  });

  setInterval(refresh, 400);
}

init();
