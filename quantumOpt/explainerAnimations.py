def buildClassicalAnimationHtml():
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {
    --canvas: #ffffff;
    --surface: #fafafa;
    --ink: #171717;
    --body: #4d4d4d;
    --mute: #737373;
    --hairline: #e5e5e5;
    --accent: #0070f3;
    --easeOut: cubic-bezier(0.23, 1, 0.32, 1);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', system-ui, sans-serif;
    background: var(--canvas);
    color: var(--ink);
    overflow: auto;
  }
  .card {
    max-width: 820px;
    margin: 0 auto;
    border: 1px solid var(--hairline);
    border-radius: 10px;
    background: var(--surface);
    padding: 14px 16px 12px 16px;
  }
  .topBar {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--hairline);
    padding-bottom: 8px;
  }
  .figTag { font-size: 11px; color: var(--mute); font-family: ui-monospace, Menlo, monospace; }
  .figTitle { font-size: 13px; font-weight: 600; color: var(--ink); }
  svg { width: 100%; max-height: 360px; height: auto; display: block; margin: 0 auto; }
  .cellBlock { transition: transform 640ms var(--easeOut), opacity 640ms var(--easeOut); }
  .loadArrow { transition: transform 640ms var(--easeOut); }
  .needle { transform-origin: 650px 158px; transition: transform 680ms var(--easeOut); }
  .bottomBar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid var(--hairline);
    gap: 10px;
    flex-wrap: wrap;
  }
  .controls { display: flex; gap: 6px; align-items: center; }
  button {
    font-family: 'Inter', system-ui, sans-serif;
    font-size: 12px;
    font-weight: 500;
    padding: 5px 11px;
    border-radius: 6px;
    border: 1px solid #d4d4d8;
    background: #ffffff;
    color: var(--ink);
    cursor: pointer;
    transition: background 150ms ease, border-color 150ms ease;
  }
  button:hover { border-color: #171717; background: #f4f4f5; }
  button.primary { background: var(--ink); color: #ffffff; border-color: var(--ink); }
  button.primary:hover { background: #333333; }
  button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .readout { font-size: 11.5px; color: var(--body); display: flex; gap: 14px; }
  .readout b { color: var(--ink); }
  @media (prefers-reduced-motion: reduce) {
    .cellBlock, .loadArrow, .needle { transition: none; }
  }
</style>
</head>
<body>
<div class="card">
  <div class="topBar">
    <span class="figTag">Fig 1</span>
    <span class="figTitle">Example: Cantilever Beam (Anchored Left Wall, Free Overhanging Tip)</span>
  </div>

  <svg viewBox="0 0 760 350" role="img" aria-label="Classical FEM and SIMP cantilever beam optimization">
    <!-- In SVG Live Stage Plaque -->
    <rect x="16" y="10" width="728" height="46" rx="6" fill="#ffffff" stroke="#e5e5e5" stroke-width="1"/>
    <rect x="24" y="19" width="110" height="28" rx="4" fill="#171717"/>
    <text id="svgStageBadge" x="79" y="37" text-anchor="middle" font-size="11" font-weight="600" fill="#ffffff">STAGE 1 / 5</text>
    <text id="svgStageTitle" x="148" y="29" font-size="11.5" font-weight="600" fill="#171717">Uniform Solid Initialization</text>
    <text id="svgStageDesc" x="148" y="45" font-size="10.5" fill="#52525b">Every element starts at full density (rho = 1.0) before load is applied.</text>

    <!-- Heavy Anchored Left Wall (clearly shows cantilever support) -->
    <g id="fixedWall">
      <rect x="52" y="88" width="44" height="218" fill="#d4d4d8" stroke="#52525b" stroke-width="1.4"/>
      <!-- Diagonal concrete hatching -->
      <line x1="52" y1="108" x2="72" y2="88" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="132" x2="96" y2="88" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="156" x2="96" y2="112" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="180" x2="96" y2="136" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="204" x2="96" y2="160" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="228" x2="96" y2="184" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="252" x2="96" y2="208" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="276" x2="96" y2="232" stroke="#71717a" stroke-width="1"/>
      <line x1="52" y1="300" x2="96" y2="256" stroke="#71717a" stroke-width="1"/>
      <line x1="72" y1="306" x2="96" y2="282" stroke="#71717a" stroke-width="1"/>
      <!-- Anchor bolts -->
      <circle cx="84" cy="144" r="4" fill="#3f3f46"/>
      <circle cx="84" cy="194" r="4" fill="#3f3f46"/>
      <circle cx="84" cy="244" r="4" fill="#3f3f46"/>
      <text x="74" y="324" text-anchor="middle" font-size="9.5" fill="#52525b">FIXED WALL</text>
    </g>

    <!-- Open space reference floor line far below cantilever -->
    <line x1="96" y1="306" x2="540" y2="306" stroke="#e4e4e7" stroke-width="1" stroke-dasharray="4 4"/>
    <text x="315" y="324" text-anchor="middle" font-size="9.5" fill="#a1a1aa">OPEN AIR (FREE OVERHANGING SPAN)</text>

    <!-- Cantilever Beam Grid (6 cols x 3 rows protruding horizontally from wall) -->
    <g id="beamGrid"></g>

    <!-- Downward Force Arrow at Free Right Tip -->
    <g id="loadGroup" class="loadArrow">
      <line x1="484" y1="86" x2="484" y2="132" stroke="#dc2626" stroke-width="3.5"/>
      <polygon points="475,128 493,128 484,143" fill="#dc2626"/>
      <text x="484" y="78" text-anchor="middle" font-size="10.5" font-weight="600" fill="#dc2626">LOAD F</text>
    </g>

    <!-- Compliance Dial Gauge on Right -->
    <g id="gauge">
      <rect x="590" y="96" width="120" height="172" rx="8" fill="#ffffff" stroke="#e5e5e5" stroke-width="1"/>
      <circle cx="650" cy="158" r="38" fill="#fafafa" stroke="#71717a" stroke-width="1.6"/>
      <line x1="650" y1="124" x2="650" y2="131" stroke="#171717" stroke-width="1.4"/>
      <line x1="616" y1="158" x2="623" y2="158" stroke="#71717a" stroke-width="1.2"/>
      <line x1="684" y1="158" x2="677" y2="158" stroke="#71717a" stroke-width="1.2"/>
      <g id="gaugeNeedle" class="needle">
        <line x1="650" y1="158" x2="650" y2="128" stroke="#0070f3" stroke-width="2.4" stroke-linecap="round"/>
        <circle cx="650" cy="158" r="4" fill="#171717"/>
      </g>
      <text x="650" y="216" text-anchor="middle" font-size="9.5" fill="#52525b">COMPLIANCE</text>
      <text id="svgCompVal" x="650" y="234" text-anchor="middle" font-size="13" font-weight="600" fill="#171717">1.00</text>
      <text id="svgRemVal" x="650" y="254" text-anchor="middle" font-size="9.5" fill="#0070f3">0% REMOVED</text>
    </g>
  </svg>

  <div class="bottomBar">
    <div class="controls">
      <button id="playBtn" class="primary">Pause</button>
      <button id="prevBtn">Prev</button>
      <button id="nextBtn">Next</button>
      <button id="resetBtn">Reset</button>
    </div>
    <div class="readout">
      <span>Iter <b id="rIter">0</b></span>
      <span>Density <b id="rMode">Uniform</b></span>
      <span>Risk <b id="rRisk">Local Minima</b></span>
    </div>
  </div>
</div>

<script>
// 6 columns x 3 rows forming a clear horizontal cantilever attached to x=96
const cells = [
  // top chord (high tension near wall, tapers toward tip)
  {c:0,r:0,keep:1},{c:1,r:0,keep:1},{c:2,r:0,keep:1},{c:3,r:0,keep:1},{c:4,r:0,keep:1},{c:5,r:0,keep:1},
  // middle web (diagonal bracing, voids in low stress pockets)
  {c:0,r:1,keep:0},{c:1,r:1,keep:1},{c:2,r:1,keep:0},{c:3,r:1,keep:1},{c:4,r:1,keep:0},{c:5,r:1,keep:1},
  // bottom chord (high compression near wall, tapers at free lower corner)
  {c:0,r:2,keep:1},{c:1,r:2,keep:1},{c:2,r:2,keep:1},{c:3,r:2,keep:1},{c:4,r:2,keep:0},{c:5,r:2,keep:0}
];

const gridEl = document.getElementById("beamGrid");
cells.forEach((cell, i) => {
  const x = 98 + cell.c * 64;
  const y = 146 + cell.r * 36;
  const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
  g.setAttribute("class", "cellBlock");
  g.setAttribute("id", "cBlock_" + i);

  // 3D beveled block (front face + subtle top bevel)
  const top = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
  top.setAttribute("points", `${x},${y} ${x+62},${y} ${x+68},${y-6} ${x+6},${y-6}`);
  top.setAttribute("class", "topFace");
  top.setAttribute("stroke", "#52525b");
  top.setAttribute("stroke-width", "0.8");

  const front = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  front.setAttribute("x", x);
  front.setAttribute("y", y);
  front.setAttribute("width", 62);
  front.setAttribute("height", 34);
  front.setAttribute("class", "frontFace");
  front.setAttribute("stroke", "#3f3f46");
  front.setAttribute("stroke-width", "0.9");

  g.appendChild(top);
  g.appendChild(front);
  gridEl.appendChild(g);
});

const stages = [
  {
    badge: "STAGE 1 / 5", title: "Uniform Solid Cantilever Initialization",
    desc: "All 18 mesh cells start at full density (rho = 1.0) attached to the fixed left wall.",
    iter: 0, mode: "Uniform", comp: "1.00", rem: "0% REMOVED", loadY: 0, needle: 45,
    style: () => ({op: 1.0, dy: 0, front: "#e4e4e7", top: "#f4f4f5"})
  },
  {
    badge: "STAGE 2 / 5", title: "Finite Element Stress Solve (K U = F)",
    desc: "Downward tip load F creates high bending strain along top/bottom chords and diagonal web (blue).",
    iter: 4, mode: "FEM Stress", comp: "0.85", rem: "0% REMOVED", loadY: 6, needle: 22,
    style: (c) => c.keep
      ? {op: 1.0, dy: 0, front: "#2563eb", top: "#60a5fa"}
      : {op: 0.72, dy: 0, front: "#d4d4d8", top: "#e4e4e7"}
  },
  {
    badge: "STAGE 3 / 5", title: "SIMP Continuous Density Gradient Update",
    desc: "Penalization (p = 3) thins low stress pockets into intermediate gray densities (0 < rho < 1).",
    iter: 18, mode: "Continuous", comp: "0.64", rem: "28% REMOVED", loadY: 6, needle: -6,
    style: (c) => c.keep
      ? {op: 1.0, dy: 0, front: "#1d4ed8", top: "#3b82f6"}
      : {op: 0.34, dy: -6, front: "#e4e4e7", top: "#f4f4f5"}
  },
  {
    badge: "STAGE 4 / 5", title: "Sensitivity Filter and Volume Bisection",
    desc: "Mesh filter smooths checkerboard artifacts while Optimality Criteria enforces the 50% volume limit.",
    iter: 36, mode: "Filtered OC", comp: "0.53", rem: "39% REMOVED", loadY: 6, needle: -28,
    style: (c) => c.keep
      ? {op: 1.0, dy: 0, front: "#0070f3", top: "#60a5fa"}
      : {op: 0.14, dy: -12, front: "#f4f4f5", top: "#fafafa"}
  },
  {
    badge: "STAGE 5 / 5", title: "Final Binary Cantilever Truss",
    desc: "Densities threshold to solid or void. Sequential local gradients risk getting stuck in local minima.",
    iter: 50, mode: "Thresholded", comp: "0.49", rem: "39% REMOVED", loadY: 6, needle: -40,
    style: (c) => c.keep
      ? {op: 1.0, dy: 0, front: "#0070f3", top: "#60a5fa"}
      : {op: 0.0, dy: -16, front: "#ffffff", top: "#ffffff"}
  }
];

let curr = 0, playing = true, timer = null;

function render(idx) {
  curr = (idx + stages.length) % stages.length;
  const s = stages[curr];
  document.getElementById("svgStageBadge").textContent = s.badge;
  document.getElementById("svgStageTitle").textContent = s.title;
  document.getElementById("svgStageDesc").textContent = s.desc;
  document.getElementById("svgCompVal").textContent = s.comp;
  document.getElementById("svgRemVal").textContent = s.rem;
  document.getElementById("rIter").textContent = s.iter;
  document.getElementById("rMode").textContent = s.mode;
  document.getElementById("loadGroup").style.transform = `translateY(${s.loadY}px)`;
  document.getElementById("gaugeNeedle").style.transform = `rotate(${s.needle}deg)`;

  cells.forEach((cell, i) => {
    const g = document.getElementById("cBlock_" + i);
    const st = s.style(cell);
    g.style.opacity = st.op;
    g.style.transform = `translateY(${st.dy}px)`;
    g.querySelector(".frontFace").setAttribute("fill", st.front);
    g.querySelector(".topFace").setAttribute("fill", st.top);
  });
}

function startLoop() { stopLoop(); timer = setInterval(() => render(curr + 1), 2900); }
function stopLoop() { if (timer) { clearInterval(timer); timer = null; } }

document.getElementById("playBtn").addEventListener("click", () => {
  playing = !playing;
  document.getElementById("playBtn").textContent = playing ? "Pause" : "Play";
  if (playing) startLoop(); else stopLoop();
});
document.getElementById("prevBtn").addEventListener("click", () => render(curr - 1));
document.getElementById("nextBtn").addEventListener("click", () => render(curr + 1));
document.getElementById("resetBtn").addEventListener("click", () => render(0));

render(0);
if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) startLoop();
</script>
</body>
</html>"""


def buildQuantumAnimationHtml():
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {
    --canvas: #ffffff;
    --surface: #fafafa;
    --ink: #171717;
    --body: #4d4d4d;
    --mute: #737373;
    --hairline: #e5e5e5;
    --accent: #0070f3;
    --easeOut: cubic-bezier(0.23, 1, 0.32, 1);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', system-ui, sans-serif;
    background: var(--canvas);
    color: var(--ink);
    overflow: auto;
  }
  .card {
    max-width: 820px;
    margin: 0 auto;
    border: 1px solid var(--hairline);
    border-radius: 10px;
    background: var(--surface);
    padding: 14px 16px 12px 16px;
  }
  .topBar {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--hairline);
    padding-bottom: 8px;
  }
  .figTag { font-size: 11px; color: var(--mute); font-family: ui-monospace, Menlo, monospace; }
  .figTitle { font-size: 13px; font-weight: 600; color: var(--ink); }
  svg { width: 100%; max-height: 360px; height: auto; display: block; margin: 0 auto; }
  .qNode, .qEdge, .barFill, .outCell, .inTri { transition: all 600ms var(--easeOut); }
  .bottomBar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid var(--hairline);
    gap: 10px;
    flex-wrap: wrap;
  }
  .controls { display: flex; gap: 6px; align-items: center; }
  button {
    font-family: 'Inter', system-ui, sans-serif;
    font-size: 12px;
    font-weight: 500;
    padding: 5px 11px;
    border-radius: 6px;
    border: 1px solid #d4d4d8;
    background: #ffffff;
    color: var(--ink);
    cursor: pointer;
    transition: background 150ms ease, border-color 150ms ease;
  }
  button:hover { border-color: #171717; background: #f4f4f5; }
  button.primary { background: var(--ink); color: #ffffff; border-color: var(--ink); }
  button.primary:hover { background: #333333; }
  button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .readout { font-size: 11.5px; color: var(--body); display: flex; gap: 14px; }
  .readout b { color: var(--ink); }
  @media (prefers-reduced-motion: reduce) {
    .qNode, .qEdge, .barFill, .outCell, .inTri { transition: none; }
  }
</style>
</head>
<body>
<div class="card">
  <div class="topBar">
    <span class="figTag">Fig 2</span>
    <span class="figTitle">Example: Cantilever Dual Mesh Compiled onto IBM Heavy Hex Qubits</span>
  </div>

  <svg viewBox="0 0 760 350" role="img" aria-label="Quantum Mesh Aware QAOA optimization loop on Heavy Hex">
    <!-- In SVG Live Pass Plaque -->
    <rect x="16" y="10" width="728" height="46" rx="6" fill="#ffffff" stroke="#e5e5e5" stroke-width="1"/>
    <rect x="24" y="19" width="110" height="28" rx="4" fill="#0070f3"/>
    <text id="qSvgBadge" x="79" y="37" text-anchor="middle" font-size="11" font-weight="600" fill="#ffffff">PASS 1 / 5</text>
    <text id="qSvgTitle" x="148" y="29" font-size="11.5" font-weight="600" fill="#171717">Cantilever Dual Mesh to Sparse QUBO</text>
    <text id="qSvgDesc" x="148" y="45" font-size="10.5" fill="#52525b">Each triangle becomes 1 qubit; shared edges (deg &lt;= 3) become Z_i Z_j couplings.</text>

    <!-- ZONE 1: Input Cantilever Mesh (anchored to wall on left) -->
    <g id="zoneInput">
      <rect x="16" y="72" width="194" height="248" rx="8" fill="#ffffff" stroke="#e5e5e5" stroke-width="1"/>
      <text x="113" y="92" text-anchor="middle" font-size="10" font-weight="600" fill="#52525b">1. CANTILEVER MESH</text>
      <!-- Left fixed wall -->
      <rect x="30" y="128" width="16" height="114" fill="#d4d4d8" stroke="#52525b" stroke-width="1"/>
      <!-- Cantilever triangles (6 elements) -->
      <polygon id="it0" class="inTri" points="46,144 102,144 46,184" fill="#dbeafe" stroke="#475569" stroke-width="1"/>
      <polygon id="it1" class="inTri" points="102,144 102,184 46,184" fill="#bfdbfe" stroke="#475569" stroke-width="1"/>
      <polygon id="it2" class="inTri" points="102,144 158,144 102,184" fill="#dbeafe" stroke="#475569" stroke-width="1"/>
      <polygon id="it3" class="inTri" points="158,144 158,184 102,184" fill="#bfdbfe" stroke="#475569" stroke-width="1"/>
      <polygon id="it4" class="inTri" points="46,184 102,184 46,224" fill="#e0f2fe" stroke="#475569" stroke-width="1"/>
      <polygon id="it5" class="inTri" points="102,184 158,184 102,224" fill="#e0f2fe" stroke="#475569" stroke-width="1"/>
      <!-- Downward tip load F -->
      <line x1="158" y1="112" x2="158" y2="136" stroke="#dc2626" stroke-width="2.5"/>
      <polygon points="153,134 163,134 158,143" fill="#dc2626"/>
      <text x="176" y="126" font-size="9.5" font-weight="600" fill="#dc2626">F</text>
      <!-- Dual graph centroids -->
      <circle cx="64" cy="158" r="3" fill="#ea580c"/>
      <circle cx="84" cy="171" r="3" fill="#ea580c"/>
      <circle cx="120" cy="158" r="3" fill="#ea580c"/>
      <circle cx="140" cy="171" r="3" fill="#ea580c"/>
      <circle cx="64" cy="198" r="3" fill="#ea580c"/>
      <circle cx="120" cy="198" r="3" fill="#ea580c"/>
      <text x="113" y="264" text-anchor="middle" font-size="9.5" fill="#71717a">Linear Lagrange volume</text>
      <text x="113" y="278" text-anchor="middle" font-size="9.5" fill="#71717a">keeps graph sparse</text>
      <text x="113" y="294" text-anchor="middle" font-size="9.5" font-weight="600" fill="#171717">(max degree 3)</text>
    </g>

    <!-- Connector 1 -> 2 -->
    <line x1="210" y1="196" x2="236" y2="196" stroke="#94a3b8" stroke-width="2" stroke-dasharray="3 2"/>
    <polygon points="233,191 241,196 233,201" fill="#94a3b8"/>

    <!-- ZONE 2: IBM Heavy Hex Qubit Lattice -->
    <g id="zoneChip">
      <rect x="242" y="72" width="276" height="248" rx="8" fill="#18181b" stroke="#3f3f46" stroke-width="1.2"/>
      <text x="380" y="92" text-anchor="middle" font-size="10" font-weight="600" fill="#e4e4e7">2. IBM HEAVY HEX LATTICE</text>

      <!-- Heavy Hex Couplers -->
      <line id="qe0" class="qEdge" x1="312" y1="156" x2="364" y2="128" stroke="#52525b" stroke-width="3"/>
      <line id="qe1" class="qEdge" x1="364" y1="128" x2="424" y2="142" stroke="#52525b" stroke-width="3"/>
      <line id="qe2" class="qEdge" x1="424" y1="142" x2="452" y2="192" stroke="#52525b" stroke-width="3"/>
      <line id="qe3" class="qEdge" x1="452" y1="192" x2="398" y2="226" stroke="#52525b" stroke-width="3"/>
      <line id="qe4" class="qEdge" x1="398" y1="226" x2="338" y2="212" stroke="#52525b" stroke-width="3"/>
      <line id="qe5" class="qEdge" x1="338" y1="212" x2="312" y2="156" stroke="#52525b" stroke-width="3"/>
      <line id="qe6" class="qEdge" x1="364" y1="128" x2="380" y2="178" stroke="#52525b" stroke-width="3"/>
      <line id="qe7" class="qEdge" x1="380" y1="178" x2="398" y2="226" stroke="#52525b" stroke-width="3"/>

      <!-- Numbered Qubits -->
      <g>
        <circle id="qn0" class="qNode" cx="312" cy="156" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="312" y="160" text-anchor="middle" font-size="9" fill="#ffffff">q0</text>
        <circle id="qn1" class="qNode" cx="364" cy="128" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="364" y="132" text-anchor="middle" font-size="9" fill="#ffffff">q1</text>
        <circle id="qn2" class="qNode" cx="424" cy="142" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="424" y="146" text-anchor="middle" font-size="9" fill="#ffffff">q2</text>
        <circle id="qn3" class="qNode" cx="452" cy="192" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="452" y="196" text-anchor="middle" font-size="9" fill="#ffffff">q3</text>
        <circle id="qn4" class="qNode" cx="398" cy="226" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="398" y="230" text-anchor="middle" font-size="9" fill="#ffffff">q4</text>
        <circle id="qn5" class="qNode" cx="338" cy="212" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="338" y="216" text-anchor="middle" font-size="9" fill="#ffffff">q5</text>
        <circle id="qn6" class="qNode" cx="380" cy="178" r="12" fill="#3f3f46" stroke="#a1a1aa" stroke-width="1.4"/>
        <text x="380" y="182" text-anchor="middle" font-size="9" fill="#ffffff">q6</text>
      </g>

      <!-- Active Pass Status inside Chip -->
      <rect x="260" y="258" width="240" height="46" rx="5" fill="#27272a" stroke="#3f3f46" stroke-width="1"/>
      <text id="chipNote1" x="380" y="276" text-anchor="middle" font-size="9.5" font-weight="600" fill="#38bdf8">WAITING FOR MAPPING</text>
      <text id="chipNote2" x="380" y="293" text-anchor="middle" font-size="9" fill="#a1a1aa">Adjacent triangles -> adjacent qubits</text>
    </g>

    <!-- Connector 2 -> 3 -->
    <line x1="518" y1="196" x2="544" y2="196" stroke="#94a3b8" stroke-width="2" stroke-dasharray="3 2"/>
    <polygon points="541,191 549,196 541,201" fill="#94a3b8"/>

    <!-- ZONE 3: Quantum Amplitude Spectrum + Output Cantilever -->
    <g id="zoneOut">
      <rect x="550" y="72" width="194" height="248" rx="8" fill="#ffffff" stroke="#e5e5e5" stroke-width="1"/>
      <text x="647" y="92" text-anchor="middle" font-size="10" font-weight="600" fill="#52525b">3. MEASUREMENT OUTPUT</text>

      <!-- Probability Bars -->
      <rect id="qb0" class="barFill" x="572" y="148" width="18" height="22" rx="2" fill="#cbd5e1"/>
      <rect id="qb1" class="barFill" x="598" y="148" width="18" height="22" rx="2" fill="#cbd5e1"/>
      <rect id="qb2" class="barFill" x="624" y="148" width="18" height="22" rx="2" fill="#0070f3"/>
      <rect id="qb3" class="barFill" x="650" y="148" width="18" height="22" rx="2" fill="#cbd5e1"/>
      <rect id="qb4" class="barFill" x="676" y="148" width="18" height="22" rx="2" fill="#cbd5e1"/>
      <rect id="qb5" class="barFill" x="702" y="148" width="18" height="22" rx="2" fill="#cbd5e1"/>
      <line x1="566" y1="171" x2="726" y2="171" stroke="#a1a1aa" stroke-width="1"/>
      <text x="647" y="185" text-anchor="middle" font-size="9" fill="#71717a">STATE PROBABILITIES</text>

      <!-- Output Cantilever Truss on Left Wall -->
      <rect x="572" y="208" width="12" height="82" fill="#d4d4d8" stroke="#52525b" stroke-width="1"/>
      <polygon id="oc0" class="outCell" points="584,218 634,218 584,248" fill="#0070f3" opacity="0.2" stroke="#1e3a8a" stroke-width="0.9"/>
      <polygon id="oc1" class="outCell" points="634,218 634,248 584,248" fill="#0070f3" opacity="0.2" stroke="#1e3a8a" stroke-width="0.9"/>
      <polygon id="oc2" class="outCell" points="634,218 684,218 634,248" fill="#0070f3" opacity="0.2" stroke="#1e3a8a" stroke-width="0.9"/>
      <polygon id="oc3" class="outCell" points="684,218 684,248 634,248" fill="#0070f3" opacity="0.2" stroke="#1e3a8a" stroke-width="0.9"/>
      <polygon id="oc4" class="outCell" points="584,248 634,248 584,278" fill="#0070f3" opacity="0.2" stroke="#1e3a8a" stroke-width="0.9"/>
      <polygon id="oc5" class="outCell" points="634,248 684,248 634,278" fill="#e5e7eb" opacity="0.2" stroke="#94a3b8" stroke-width="0.8"/>
      <text id="outBitLabel" x="647" y="306" text-anchor="middle" font-size="9.5" font-weight="600" fill="#171717">BITSTRING: SUPERPOSITION</text>
    </g>
  </svg>

  <div class="bottomBar">
    <div class="controls">
      <button id="qPlayBtn" class="primary">Pause</button>
      <button id="qPrevBtn">Prev</button>
      <button id="qNextBtn">Next</button>
      <button id="qResetBtn">Reset</button>
    </div>
    <div class="readout">
      <span>Color Wave <b id="qWave">0/3</b></span>
      <span>Extra SWAPs <b id="qSwap">0</b></span>
      <span>Opt Prob <b id="qProb">14%</b></span>
    </div>
  </div>
</div>

<script>
const qStages = [
  {
    badge: "PASS 1 / 5", title: "Cantilever Dual Mesh to Sparse QUBO",
    desc: "Each triangle maps to 1 qubit; linear Lagrange volume control keeps couplings strictly on shared edges.",
    note1: "SPARSE QUBO GENERATED", note2: "Each qubit couples to at most 3 neighbors",
    wave: "0/3", swap: "0", prob: "14%", bitLabel: "BITSTRING: SUPERPOSITION",
    nodes: ["#52525b","#52525b","#52525b","#52525b","#52525b","#52525b","#52525b"],
    edges: ["#52525b","#52525b","#52525b","#52525b","#52525b","#52525b","#52525b","#52525b"],
    bars: [22,22,22,22,22,22], outOp: [0.18,0.18,0.18,0.18,0.18,0.18]
  },
  {
    badge: "PASS 2 / 5", title: "Mesh Aware Heavy Hex Qubit Mapping",
    desc: "BFS + 2 opt placement puts adjacent cantilever triangles onto touching Heavy Hex qubits (0 SWAPs).",
    note1: "DIRECT HEAVY HEX EMBEDDING", note2: "Green couplers = 0 SWAP gates needed",
    wave: "0/3", swap: "0", prob: "14%", bitLabel: "BITSTRING: SUPERPOSITION",
    nodes: ["#0070f3","#0070f3","#0070f3","#0070f3","#0070f3","#0070f3","#0070f3"],
    edges: ["#10b981","#10b981","#10b981","#10b981","#10b981","#10b981","#10b981","#10b981"],
    bars: [22,22,22,22,22,22], outOp: [0.22,0.22,0.22,0.22,0.22,0.22]
  },
  {
    badge: "PASS 3 / 5", title: "Edge Colored Parallel Rzz Cost Layer",
    desc: "Commuting Rzz(gamma) gates fire in 3 parallel Vizing color waves, slashing depth by up to 44%.",
    note1: "VIZING EDGE COLORING ACTIVE", note2: "Blue, teal, amber pairs run in parallel",
    wave: "1/3", swap: "0", prob: "42%", bitLabel: "BITSTRING: PHASE ENCODING",
    nodes: ["#0070f3","#0070f3","#0d9488","#0d9488","#d97706","#d97706","#0070f3"],
    edges: ["#0070f3","#52525b","#0d9488","#52525b","#d97706","#52525b","#0070f3","#52525b"],
    bars: [16,15,40,14,13,12], outOp: [0.5,0.5,0.5,0.5,0.5,0.2]
  },
  {
    badge: "PASS 4 / 5", title: "Rx Mixer and Quantum Interference",
    desc: "Global Rx(beta) rotations interfere all 2^N layouts at once, amplifying stiff low mass designs.",
    note1: "CONSTRUCTIVE INTERFERENCE", note2: "Optimal bitstring amplitude rises sharply",
    wave: "3/3", swap: "0", prob: "78%", bitLabel: "BITSTRING: AMPLIFYING",
    nodes: ["#2563eb","#2563eb","#2563eb","#60a5fa","#2563eb","#60a5fa","#2563eb"],
    edges: ["#38bdf8","#38bdf8","#38bdf8","#38bdf8","#38bdf8","#38bdf8","#38bdf8","#38bdf8"],
    bars: [9,8,56,10,7,6], outOp: [0.82,0.82,0.82,0.82,0.82,0.1]
  },
  {
    badge: "PASS 5 / 5", title: "Measurement Collapse to Optimal Cantilever",
    desc: "Measuring the qubits outputs binary layout 111110, retaining the load path and cutting void mass.",
    note1: "OPTIMAL LAYOUT MEASURED", note2: "Ready for 3D watertight STL export",
    wave: "Done", swap: "0", prob: "92%", bitLabel: "BITSTRING: 111110 (OPT)",
    nodes: ["#10b981","#10b981","#10b981","#10b981","#10b981","#3f3f46","#10b981"],
    edges: ["#10b981","#10b981","#10b981","#52525b","#52525b","#10b981","#10b981","#52525b"],
    bars: [4,4,66,5,3,3], outOp: [1.0,1.0,1.0,1.0,1.0,0.0]
  }
];

let qCurr = 0, qPlay = true, qTimer = null;

function renderQ(idx) {
  qCurr = (idx + qStages.length) % qStages.length;
  const s = qStages[qCurr];
  document.getElementById("qSvgBadge").textContent = s.badge;
  document.getElementById("qSvgTitle").textContent = s.title;
  document.getElementById("qSvgDesc").textContent = s.desc;
  document.getElementById("chipNote1").textContent = s.note1;
  document.getElementById("chipNote2").textContent = s.note2;
  document.getElementById("qWave").textContent = s.wave;
  document.getElementById("qSwap").textContent = s.swap;
  document.getElementById("qProb").textContent = s.prob;
  document.getElementById("outBitLabel").textContent = s.bitLabel;

  s.nodes.forEach((col, i) => document.getElementById("qn" + i).setAttribute("fill", col));
  s.edges.forEach((col, i) => {
    const el = document.getElementById("qe" + i);
    el.setAttribute("stroke", col);
    el.setAttribute("stroke-width", col === "#52525b" ? "2.4" : "4");
  });
  s.bars.forEach((h, i) => {
    const b = document.getElementById("qb" + i);
    b.setAttribute("y", String(170 - h));
    b.setAttribute("height", String(h));
  });
  s.outOp.forEach((op, i) => document.getElementById("oc" + i).style.opacity = op);
}

function startQLoop() { stopQLoop(); qTimer = setInterval(() => renderQ(qCurr + 1), 3000); }
function stopQLoop() { if (qTimer) { clearInterval(qTimer); qTimer = null; } }

document.getElementById("qPlayBtn").addEventListener("click", () => {
  qPlay = !qPlay;
  document.getElementById("qPlayBtn").textContent = qPlay ? "Pause" : "Play";
  if (qPlay) startQLoop(); else stopQLoop();
});
document.getElementById("qPrevBtn").addEventListener("click", () => renderQ(qCurr - 1));
document.getElementById("qNextBtn").addEventListener("click", () => renderQ(qCurr + 1));
document.getElementById("qResetBtn").addEventListener("click", () => renderQ(0));

renderQ(0);
if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) startQLoop();
</script>
</body>
</html>"""
