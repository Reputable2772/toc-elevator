// --- 1. SVG Diagram Layout & Builder (Main 9-State DFA + 3 Button DFAs) ---
const mode = document.body.dataset.mode;
let myFloor = null;
const SVG_NS = "http://www.w3.org/2000/svg";
let diagramBuilt = false;

const ROW_Y = { S: 68, F: 170, G: 272 };
const MAIN_X = { idle: 120, active: 320, open: 520 };
const BTN_X = { idle: 718, requesting: 895 };

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  return el;
}

function addEdgeLabel(group, x, y, text) {
  const w = Math.max(22, text.length * 5.6 + 6);
  group.appendChild(svgEl("rect", { class: "lbl-bg", x: x - w / 2, y: y - 7, width: w, height: 11, rx: 3 }));
  const label = svgEl("text", { x, y: y + 1, "text-anchor": "middle" });
  label.textContent = text;
  group.appendChild(label);
}

function buildMainSpecs() {
  const nodes = {};
  for (const f of ["S", "F", "G"]) {
    for (const ph of ["idle", "active", "open"]) {
      nodes[`${f}_${ph}`] = { x: MAIN_X[ph], y: ROW_Y[f], phase: ph, accepting: ph === "idle" };
    }
  }

  const edges = [];
  for (const f of ["S", "F", "G"]) {
    const y = ROW_Y[f];
    const toAct = f === "G" ? "01x,001" : f === "F" ? "100,x01" : "1x0,010";
    const toOpen = f === "G" ? "1xx" : f === "F" ? "x1x" : "xx1";

    edges.push({ from: `${f}_idle`, to: `${f}_active`, label: toAct, d: `M 170 ${y - 4} L 268 ${y - 4}`, lx: 219, ly: y - 12 });
    edges.push({ from: `${f}_active`, to: `${f}_idle`, label: "000", d: `M 268 ${y + 7} Q 219 ${y + 24} 170 ${y + 7}`, lx: 219, ly: y + 22 });
    edges.push({ from: `${f}_idle`, to: `${f}_open`, label: toOpen, d: `M 148 ${y - 16} Q 320 ${y - 50} 492 ${y - 16}`, lx: 320, ly: y - 37 });
    edges.push({ from: `${f}_open`, to: `${f}_idle`, label: "000", d: `M 492 ${y + 16} Q 320 ${y + 50} 148 ${y + 16}`, lx: 320, ly: y + 39 });
    edges.push({ from: `${f}_active`, to: `${f}_open`, label: toOpen, d: `M 370 ${y} L 468 ${y}`, lx: 419, ly: y - 9 });
    edges.push({ from: `${f}_open`, to: `${f}_open`, label: toOpen, d: `M 506 ${y - 15} C 496 ${y - 38}, 544 ${y - 38}, 534 ${y - 15}`, lx: 520, ly: y - 35 });
  }

  edges.push({ from: "G_active", to: "F_active", label: "01x,001", d: "M 308 257 L 308 185", lx: 279, ly: 221 });
  edges.push({ from: "F_active", to: "G_active", label: "100", d: "M 332 185 L 332 257", lx: 350, ly: 221 });
  edges.push({ from: "F_active", to: "S_active", label: "x01", d: "M 308 155 L 308 83", lx: 290, ly: 119 });
  edges.push({ from: "S_active", to: "F_active", label: "1x0,010", d: "M 332 83 L 332 155", lx: 358, ly: 119 });

  edges.push({ from: "G_open", to: "F_active", label: "01x,001", d: "M 494 257 Q 422 246 364 185", lx: 440, ly: 239 });
  edges.push({ from: "F_open", to: "G_active", label: "100", d: "M 494 185 Q 422 196 364 257", lx: 440, ly: 201 });
  edges.push({ from: "F_open", to: "S_active", label: "x01", d: "M 494 155 Q 422 144 364 83", lx: 440, ly: 137 });
  edges.push({ from: "S_open", to: "F_active", label: "1x0,010", d: "M 494 83 Q 422 94 364 155", lx: 440, ly: 99 });

  return { nodes, edges };
}

function buildDfaDiagram() {
  const svg = document.getElementById("dfa-svg");
  if (!svg || diagramBuilt) return;

  const edgesLayer = document.getElementById("dfa-edges");
  const nodesLayer = document.getElementById("dfa-nodes");
  const { nodes, edges } = buildMainSpecs();

  edgesLayer.appendChild(svgEl("line", { x1: 595, y1: 14, x2: 595, y2: 324, stroke: "#334155", "stroke-dasharray": "5 4" }));
  const mainTitle = svgEl("text", { x: 315, y: 15, fill: "#94a3b8", "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" });
  mainTitle.textContent = "Main Elevator DFA (9 States)";
  edgesLayer.appendChild(mainTitle);

  const btnTitle = svgEl("text", { x: 785, y: 15, fill: "#94a3b8", "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" });
  btnTitle.textContent = "Floor Request Bits (Click to flip 0 / 1)";
  edgesLayer.appendChild(btnTitle);

  edgesLayer.appendChild(svgEl("path", {
    d: `M 28 ${ROW_Y.G} L 64 ${ROW_Y.G}`,
    stroke: "#38bdf8", "stroke-width": 2, fill: "none", "marker-end": "url(#arrow-active)",
  }));
  const q0Txt = svgEl("text", { x: 38, y: ROW_Y.G - 9, fill: "#38bdf8", "font-size": 10, "font-family": "ui-monospace, monospace" });
  q0Txt.textContent = "q0";
  edgesLayer.appendChild(q0Txt);

  for (const edge of edges) {
    const g = svgEl("g", { class: "dfa-edge", "data-from": edge.from, "data-to": edge.to });
    g.appendChild(svgEl("path", { d: edge.d, "marker-end": "url(#arrow)" }));
    addEdgeLabel(g, edge.lx, edge.ly, edge.label);
    edgesLayer.appendChild(g);
  }

  for (const [name, info] of Object.entries(nodes)) {
    const g = svgEl("g", { class: `dfa-node phase-${info.phase}`, "data-state": name });
    g.appendChild(svgEl("rect", { class: "node-pulse", x: info.x - 54, y: info.y - 19, width: 108, height: 38, rx: 19 }));
    if (info.accepting) {
      g.appendChild(svgEl("rect", { class: "node-ring", x: info.x - 54, y: info.y - 19, width: 108, height: 38, rx: 19 }));
    }
    g.appendChild(svgEl("rect", { class: "node-box", x: info.x - 50, y: info.y - 15, width: 100, height: 30, rx: 15 }));
    const txt = svgEl("text", { x: info.x, y: info.y });
    txt.textContent = name;
    g.appendChild(txt);
    nodesLayer.appendChild(g);
  }

  for (const f of ["S", "F", "G"]) {
    const y = ROW_Y[f];
    const grp = svgEl("g", { class: "btn-dfa-group", "data-btn-floor": f, tabindex: "0", role: "button", "aria-label": `Toggle Button DFA ${f}` });
    grp.addEventListener("click", async () => {
      const res = await apiPost("/api/press", { floor: f });
      if (res.ok) render(res.data);
    });
    grp.addEventListener("keydown", async (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        const res = await apiPost("/api/press", { floor: f });
        if (res.ok) render(res.data);
      }
    });

    const lbl = svgEl("text", { x: 618, y, fill: "#94a3b8", "font-size": 10, "font-family": "ui-monospace, monospace", "dominant-baseline": "central" });
    lbl.textContent = `${f} [${f === "G" ? 0 : f === "F" ? 1 : 2}]`;
    grp.appendChild(lbl);

    const e1 = svgEl("g", { class: "dfa-edge outgoing" });
    e1.appendChild(svgEl("path", { d: `M 760 ${y - 7} Q 806 ${y - 24} 851 ${y - 7}`, "marker-end": "url(#arrow-out)" }));
    addEdgeLabel(e1, 806, y - 21, "flip");
    grp.appendChild(e1);

    const e2 = svgEl("g", { class: "dfa-edge outgoing" });
    e2.appendChild(svgEl("path", { d: `M 851 ${y + 7} Q 806 ${y + 24} 760 ${y + 7}`, "marker-end": "url(#arrow-out)" }));
    addEdgeLabel(e2, 806, y + 23, "flip/open→0");
    grp.appendChild(e2);

    for (const [st, x] of [["0", BTN_X.idle], ["1", BTN_X.requesting]]) {
      const n = svgEl("g", { class: `dfa-node phase-${st}`, "data-btn-node": `${f}:${st}` });
      n.appendChild(svgEl("rect", { class: "node-pulse", x: x - 45, y: y - 17, width: 90, height: 34, rx: 17 }));
      if (st === "0") n.appendChild(svgEl("rect", { class: "node-ring", x: x - 45, y: y - 17, width: 90, height: 34, rx: 17 }));
      n.appendChild(svgEl("rect", { class: "node-box", x: x - 42, y: y - 14, width: 84, height: 28, rx: 14 }));
      const txt = svgEl("text", { x, y });
      txt.textContent = st === "0" ? "0 (off)" : "1 (req)";
      n.appendChild(txt);
      grp.appendChild(n);
    }

    nodesLayer.appendChild(grp);
  }

  diagramBuilt = true;
}

// --- 2. Live Diagram State & Edge Highlighting ---
function updateDfaDiagram(snap) {
  if (!diagramBuilt) buildDfaDiagram();
  const last = snap.last_transition;

  document.querySelectorAll("#dfa-nodes .dfa-node[data-state]").forEach((node) => {
    node.classList.toggle("active-node", node.dataset.state === snap.elev_state);
  });

  for (const f of ["S", "F", "G"]) {
    for (const st of ["0", "1"]) {
      const el = document.querySelector(`[data-btn-node="${f}:${st}"]`);
      if (el) el.classList.toggle("active-node", snap.buttons[f] === st);
    }
  }

  document.querySelectorAll("#dfa-edges .dfa-edge").forEach((edge) => {
    const isOutgoing = edge.dataset.from === snap.elev_state;
    const isActive = Boolean(last && edge.dataset.from === last.from_state && edge.dataset.to === last.to_state);
    edge.classList.toggle("outgoing", isOutgoing);
    edge.classList.toggle("active-edge", isActive);
    const path = edge.querySelector("path");
    path.setAttribute("marker-end", isActive ? "url(#arrow-active)" : isOutgoing ? "url(#arrow-out)" : "url(#arrow)");
  });

  const badge = document.getElementById("diagram-last-edge");
  if (badge) {
    badge.textContent = last ? `δ(${last.from_state}, ${last.input_symbol}) = ${last.to_state}` : `q₀ = ${snap.elev_state}`;
    badge.className = phaseBadgeClass(snap.phase);
  }
}

// --- 3. API Helpers & Floor Hall Panel Renderer ---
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
  if (phase === "open") return "badge badge-open";
  if (phase === "active") return "badge badge-active";
  return "badge badge-idle";
}

function renderHall(snap) {
  myFloor = snap.panel_floor;
  const floorNames = { G: "Ground (G)", F: "First (F)", S: "Second (S)" };
  document.title = `${floorNames[myFloor]} Hall Panel — Elevator DFA`;
  document.getElementById("hall-title").textContent = `${floorNames[myFloor]} Hall Panel`;

  const badge = document.getElementById("badge-phase");
  badge.textContent = snap.elev_state;
  badge.className = phaseBadgeClass(snap.phase);

  document.getElementById("hall-cabin-floor").textContent = snap.floor;
  document.getElementById("hall-btn-state").textContent = snap.buttons[myFloor];

  const doorsOpenHere = snap.elev_state === `${myFloor}_open`;
  document.getElementById("hall-door").textContent = snap.phase === "open" ? `OPEN (${snap.floor})` : "CLOSED";

  const callBtn = document.getElementById("btn-hall-call");
  const isReq = snap.buttons[myFloor] === "1";
  callBtn.classList.toggle("pending", isReq);
  callBtn.textContent = isReq ? `Cancel Request for ${myFloor}` : `Call Elevator to ${myFloor}`;

  const boardingBox = document.getElementById("boarding-box");
  boardingBox.classList.toggle("locked", !doorsOpenHere);
  boardingBox.querySelectorAll("button").forEach((b) => {
    b.disabled = !doorsOpenHere;
  });

  document.querySelectorAll("[data-press]").forEach((btn) => {
    btn.classList.toggle("pending", snap.buttons[btn.dataset.press] === "1");
  });

  document.getElementById("hall-msg").textContent = doorsOpenHere
    ? `Doors are open at ${floorNames[myFloor]}. Select your destination floor inside.`
    : `Cabin is at ${snap.floor} (${snap.phase}). Floor bit: ${snap.buttons[myFloor]}.`;
}

// --- 4. Central Control Panel Renderer ---
function renderCentral(snap) {
  const badge = document.getElementById("badge-phase");
  badge.textContent = snap.elev_state;
  badge.className = phaseBadgeClass(snap.phase);

  const cabin = document.getElementById("cabin");
  cabin.className = `cabin floor-${snap.floor}`;
  if (snap.phase === "open") cabin.classList.add("door-open");

  document.getElementById("cabin-floor").textContent = snap.floor;
  document.getElementById("cabin-phase").textContent = snap.phase;

  for (const f of ["S", "F", "G"]) {
    document.getElementById(`btn-state-${f}`).textContent = snap.buttons[f];
  }

  document.getElementById("kv-input").textContent = snap.last_input;
  document.getElementById("kv-broadcast").textContent = snap.last_broadcast;
  document.getElementById("kv-accept").textContent = snap.accepting ? "YES" : "NO";
  document.getElementById("kv-steps").textContent = String(snap.step_count);

  const acceptPill = document.getElementById("accept-pill");
  acceptPill.textContent = snap.accepting ? "q ∈ F (Accepting)" : "q ∉ F (Active / Open)";
  acceptPill.className = snap.accepting ? "badge badge-accept" : "badge badge-nonaccept";

  const autoBtn = document.getElementById("btn-auto");
  autoBtn.textContent = snap.auto_run ? "Auto-Run: ON" : "Auto-Run: OFF";
  autoBtn.classList.toggle("active", snap.auto_run);

  document.querySelectorAll("[data-press]").forEach((btn) => {
    btn.classList.toggle("pending", snap.buttons[btn.dataset.press] === "1");
  });

  const last = snap.last_transition;
  const banner = document.getElementById("transition-banner");
  banner.innerHTML = last
    ? `Tick #${last.step_index}: &delta;(<code>${last.from_state}</code>, <code>${last.input_symbol}</code>) = <code>${last.to_state}</code> &bull; Cleared: <code>${last.broadcast}</code>`
    : `Ready at initial state <code>${snap.elev_state}</code>.`;

  document.getElementById("current-delta-body").innerHTML = snap.current_delta
    .map((r) => {
      const active = last && last.from_state === r.state && last.input_symbol === r.input;
      return `<tr class="${active ? "active-row" : ""}"><td>${r.state}</td><td>${r.input}</td><td>${r.next_state}</td></tr>`;
    })
    .join("");

  document.getElementById("trace-body").innerHTML = [...snap.history]
    .reverse()
    .map((s) => `<tr><td>${s.step_index}</td><td>${s.from_state}</td><td>${s.input_symbol}</td><td>${s.to_state}</td><td>${s.broadcast}</td></tr>`)
    .join("");

  updateDfaDiagram(snap);
}

// --- 5. Startup & 300ms Real-Time Sync Polling ---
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
      const res = await apiPost("/api/press", { floor: myFloor });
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

  document.querySelectorAll("[data-press]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await apiPost("/api/press", { floor: btn.dataset.press });
      if (res.ok) render(res.data);
    });
  });

  setInterval(refresh, 300);
}

init();
