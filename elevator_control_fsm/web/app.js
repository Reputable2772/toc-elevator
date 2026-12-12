const mode = document.body.dataset.mode;
let myFloor = null;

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
