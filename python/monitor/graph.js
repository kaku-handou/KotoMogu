// =====================================================================
//  コトハの心（3D グラフ：X 愛情・Y エネルギー・Z 緊張）
//  index.html の「コトハの心を見る」で開く窓の中に描く。開いている間だけ描く（閉じている間は休む）
//  使い方：kotohaGraph.update(/state の中身)、kotohaGraph.open()、kotohaGraph.close()
//  （2026-12-19 に index.html から分けた。中身は前のグラフと同じ）
// =====================================================================
(function () {

// サーバーから届いた最新の値
let target = { affection: 0.5, energy: 0.5, tension: 0.5, fullness: 0.5 };
// 画面に表示している値（target に向かって、なめらかに近づく）
const shown = { affection: 0.5, energy: 0.5, tension: 0.5, fullness: 0.5 };
let latest = null;
let opened = false;

function update(data) {
  latest = data;
  target = {
    affection: data.affection ?? 0.5,
    energy: data.energy ?? 0.5,
    tension: data.tension ?? 0.5,
    fullness: data.fullness ?? 0.5,
  };
  showState(data);
}


// ---------------------------------------------------------------------
//  まんぷく・いまの ようす
// ---------------------------------------------------------------------

// ゲージの目盛り（20個）を作っておく
const gauge = document.getElementById("gauge");
for (let i = 0; i < 20; i++) gauge.appendChild(document.createElement("i"));

function fullnessWord(v) {
  if (v < 0.15) return "STARVING";
  if (v < 0.4) return "HUNGRY";
  if (v < 0.75) return "SATISFIED";
  return "FULL";
}
function fullnessColor(v) {
  return v < 0.15 ? "#ff6a4a" : v < 0.4 ? "#ffc040" : "#3fe0f0";
}

let gaugeKey = "";
function drawGauge(v) {
  const cells = gauge.children;
  const on = Math.round(v * cells.length);
  const color = fullnessColor(v);
  if (gaugeKey !== on + color) {              // 変わったときだけ塗り直す
    gaugeKey = on + color;
    for (let i = 0; i < cells.length; i++) {
      cells[i].style.background = i < on ? color : "";
      cells[i].style.boxShadow = i < on ? `0 0 0.8cqh ${color}88` : "";
    }
  }
  document.getElementById("fullness-value").textContent = Math.round(v * 100) + "%";
  document.getElementById("fullness-word").textContent = fullnessWord(v);
}

function clock(seconds) {
  const s = Math.floor(seconds || 0);
  const h = String(Math.floor(s / 3600)).padStart(2, "0");
  const m = String(Math.floor(s / 60) % 60).padStart(2, "0");
  const sec = String(s % 60).padStart(2, "0");
  return h + ":" + m + ":" + sec;
}

const STATE_TEXT = { awake: "AWAKE", sleeping: "SLEEPING", waking: "WAKING UP" };

function showState(data) {
  const state = data.state || "awake";
  document.getElementById("state-box").className = "hud hud-state " + state;
  document.getElementById("state-text").textContent = STATE_TEXT[state] || state.toUpperCase();
  document.getElementById("state-sub").textContent =
    state === "sleeping" ? "SLEEP " + clock(data.sleep_time) : "ENERGY " + Math.round((data.energy ?? 0) * 100) + "%";
}


// ---------------------------------------------------------------------
//  3D グラフ
// ---------------------------------------------------------------------

const canvas = document.getElementById("space");
const ctx = canvas.getContext("2d");
const css = getComputedStyle(document.documentElement);
const COLOR = {
  ink: css.getPropertyValue("--ink").trim(),
  x: css.getPropertyValue("--affection").trim(),
  y: css.getPropertyValue("--energy").trim(),
  z: css.getPropertyValue("--tension").trim(),
  accent: css.getPropertyValue("--accent").trim(),
};
const FONT = `Consolas, "Yu Gothic UI", "Hiragino Sans", "Meiryo", sans-serif`;

let W = 0, H = 0, dpr = 1;
function resize() {
  dpr = window.devicePixelRatio || 1;
  W = canvas.clientWidth;
  H = canvas.clientHeight;
  canvas.width = W * dpr;
  canvas.height = H * dpr;
}
new ResizeObserver(resize).observe(canvas);

// ドラッグで回せる。ダブルクリックで元に戻る
// Leap の手でも、グーでにぎって動かすと回る（leap_cursor.js がドラッグを送る）
// 回る量：画面で 1px 動かすと TURN だけ回る。Leap の手は少し動かすだけでカーソルが大きく動くので、
// グーでつかんだとき（pointerId 77 は leap_cursor.js のにせのポインター）だけ LEAP_TURN 倍にする（2026-12-18、koki）
const TURN = 0.008;
const LEAP_TURN = 1 / 2;
let dragYaw = 0, dragPitch = 0, dragging = null;
canvas.addEventListener("pointerdown", e => { dragging = { x: e.clientX, y: e.clientY, yaw: dragYaw, pitch: dragPitch, turn: e.pointerId === 77 ? TURN * LEAP_TURN : TURN }; try { canvas.setPointerCapture(e.pointerId); } catch (_) {} });   // Leap の手（にせのポインター）だとつかめないので、失敗しても止めない
canvas.addEventListener("pointermove", e => {
  if (!dragging) return;
  dragYaw = dragging.yaw + (e.clientX - dragging.x) * dragging.turn;
  dragPitch = dragging.pitch + (e.clientY - dragging.y) * dragging.turn;   // 上下も止めずに、ぐるっと一周できる
});
canvas.addEventListener("pointerup", () => { dragging = null; });
canvas.addEventListener("dblclick", () => { dragYaw = 0; dragPitch = 0; });

// ---------------------------------------------------------------------
//  軸の説明：下の 3つの欄と、右上のまんぷくを押す（マウス・タッチ・Leap で指を押しこむ）と、
//  その軸の説明カードが出て、その軸だけ明るくなる。AXIS_SECONDS 秒で消える。もう一度押しても消える
//  文はここを書きかえる
// ---------------------------------------------------------------------
const AXIS_SECONDS = 8;
const AXIS_TEXT = {
  x: { title: "X 愛情", color: "--affection",
       lead: "コトハが どれだけ あなたを すきか",
       rows: [["上がる", "えがお・手をひらく・ピース・ILoveYou・「かわいい」"],
              ["下がる", "グー・👎・しかめっつら"]] },
  y: { title: "Y エネルギー", color: "--energy",
       lead: "げんきさ",
       rows: [["", "時間がたつと下がる。100年後へ送る ことばを たべると、げんきになる。だれもいないと ねむる。"]] },
  f: { title: "まんぷく", color: "--accent",
       lead: "コトハの おなかの ぐあい",
       rows: [["へる", "時間がたつと すこしずつ（約17分で からっぽ）"],
              ["ふえる", "100年後へ送る ことばを たべると いっぱいになる"]] },
  z: { title: "Z 緊張", color: "--tension",
       lead: "どきどき・こわさ",
       rows: [["上がる", "グー・👎・しかめっつら"],
              ["下がる", "えがお・ピース・手をひらく"]] },
};

let focusAxis = null;      // いま説明している軸（"x" "y" "z" "f"）。なければ null
let focusUntil = 0;
const axisCard = document.getElementById("axis-card");

function showAxis(key) {
  document.querySelectorAll("[data-axis]").forEach(d => d.classList.toggle("on", d.dataset.axis === key));
  if (!key) {
    focusAxis = null;
    axisCard.classList.remove("show");
    return;
  }
  const a = AXIS_TEXT[key];
  focusAxis = key;
  focusUntil = performance.now() + AXIS_SECONDS * 1000;
  axisCard.style.setProperty("--c", `var(${a.color})`);
  axisCard.innerHTML =
    `<div class="title">${a.title}</div><div class="lead">${a.lead}</div>` +
    a.rows.map(([k, t]) => `<div class="row">${k ? `<b>${k}</b>` : ""}<span>${t}</span></div>`).join("") +
    `<div class="time"></div>`;
  axisCard.classList.add("show");
}

document.querySelectorAll("[data-axis]").forEach(d => {
  d.addEventListener("click", () => showAxis(focusAxis === d.dataset.axis ? null : d.dataset.axis));
});

// 残り時間の線を縮め、時間が来たら閉じる（draw から毎フレーム呼ぶ）
function updateAxisCard(now) {
  if (!focusAxis) return;
  const left = (focusUntil - now) / (AXIS_SECONDS * 1000);
  if (left <= 0) { showAxis(null); return; }
  const bar = axisCard.querySelector(".time");
  if (bar) bar.style.width = (left * 100) + "%";
}

// 説明中は、ほかの軸をうすくする
function axisAlpha(key, base = 1) {
  const isAxis = focusAxis === "x" || focusAxis === "y" || focusAxis === "z";   // まんぷく（f）のときは、うすくしない
  return isAxis && focusAxis !== key ? base * 0.18 : base;
}

let yaw = 0, pitch = 0, scale = 1, cx = 0, cy = 0;

// カメラの近さ。小さいほど近く、遠近感が強くなる（2 より小さくはしない）
const CAMERA = 2.3;
// グラフの大きさ。1 で画面の幅いっぱい。大きくすると、回したときに端が少しはみ出す
const ZOOM = 1.08;

// 3D の点 [x, y, z]（それぞれ 0〜1）を、画面の位置に変える
function project(p) {
  const x = p[0] - 0.5, y = p[1] - 0.5, z = p[2] - 0.5;
  const x1 = x * Math.cos(yaw) - z * Math.sin(yaw);
  const z1 = x * Math.sin(yaw) + z * Math.cos(yaw);
  const y2 = y * Math.cos(pitch) - z1 * Math.sin(pitch);
  const z2 = y * Math.sin(pitch) + z1 * Math.cos(pitch);
  const persp = CAMERA / (CAMERA - z2);        // 手前ほど大きく見える（カメラが近いほど強くなる）
  return { x: cx + x1 * scale * persp, y: cy - y2 * scale * persp, depth: z2 };
}

function line(a, b, color, width = 1, dash = []) {
  const p = project(a), q = project(b);
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.setLineDash(dash);
  ctx.beginPath();
  ctx.moveTo(p.x, p.y);
  ctx.lineTo(q.x, q.y);
  ctx.stroke();
  ctx.setLineDash([]);
}

function text(str, pt, color, size, align = "center", weight = "") {
  const p = project(pt);
  ctx.font = `${weight} ${size}px ${FONT}`;
  // 画面の端からはみ出しそうなときは、内側に寄せて全部読めるようにする
  const half = ctx.measureText(str).width / 2 + 6;
  if (align === "center") p.x = Math.max(half, Math.min(W - half, p.x));
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.strokeStyle = "rgba(0,0,0,0.85)";   // 文字のまわりを黒でふちどって、線と重なっても読めるように
  ctx.lineWidth = 5;
  ctx.lineJoin = "round";
  ctx.strokeText(str, p.x, p.y);
  ctx.fillStyle = color;
  ctx.fillText(str, p.x, p.y);
}

// グラフの大きさと真ん中の位置を決める。
// どの向きに回しても大きさが変わらないように、「中心から軸の先までの長さ」だけで決める。
// 上の文字（ようす・まんぷく）と下の数字の分だけ、上下をあけておく
const AXIS = 0.64;   // 中心から軸の先（矢印）までの長さ
function fit() {
  const padX = W * 0.04;
  const padTop = H * 0.13, padBottom = H * 0.12;
  const reach = 2 * AXIS * CAMERA / (CAMERA - AXIS * 0.6);
  scale = Math.min((W - padX * 2) / reach, (H - padTop - padBottom) / reach) * ZOOM;
  cx = W / 2;
  cy = padTop + (H - padTop - padBottom) / 2;
}

// 中心（0.5, 0.5, 0.5）を通る水平な面に、同心円を描く
function drawRing(radius, color, width = 1) {
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.beginPath();
  for (let i = 0; i <= 96; i++) {
    const a = i / 96 * Math.PI * 2;
    const p = project([0.5 + Math.cos(a) * radius, 0.5, 0.5 + Math.sin(a) * radius]);
    if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
  }
  ctx.stroke();
}

function arrow(from, to, color) {
  ctx.shadowColor = color;
  ctx.shadowBlur = 14;
  line(from, to, color, 2.5);
  const a = project(from), b = project(to);
  const ang = Math.atan2(b.y - a.y, b.x - a.x);
  const s = Math.max(8, H * 0.016);
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(b.x, b.y);
  ctx.lineTo(b.x - s * Math.cos(ang - 0.4), b.y - s * Math.sin(ang - 0.4));
  ctx.lineTo(b.x - s * Math.cos(ang + 0.4), b.y - s * Math.sin(ang + 0.4));
  ctx.closePath();
  ctx.fill();
  ctx.shadowBlur = 0;
}

// コトハが通ってきた道（あしあと）
const trail = [];
let trailTimer = 0;

// 鼓動の色（ようすで変わる）
const STATE_RGB = { awake: "63,224,240", sleeping: "143,134,255", waking: "255,192,64" };

let lastFrame = performance.now();
let pulse = 0;

function draw(now) {
  if (!opened) return;                      // 閉じたら描くのをやめる
  const dt = Math.min(0.1, (now - lastFrame) / 1000);
  lastFrame = now;

  // 表示している値を、届いた値になめらかに近づける
  const k = 1 - Math.exp(-dt * 5);
  for (const key in shown) shown[key] += (target[key] - shown[key]) * k;

  // ゆっくり首を振るように回る（ドラッグした分も足す）
  const t = now / 1000;
  const baseYaw = Math.PI / 4 + dragYaw;
  const basePitch = 0.22 + dragPitch;
  fit();
  yaw = baseYaw + Math.sin(t * 0.16) * 0.28;
  pitch = basePitch + Math.sin(t * 0.11) * 0.04;

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);

  // --- 中心を通る水平な面の同心円（枠のかわりに、奥行きの手がかりにする） ---
  for (let i = 1; i <= 5; i++) {
    drawRing(i / 10, i === 5 ? "rgba(63,224,240,0.22)" : "rgba(255,255,255,0.07)", i === 5 ? 1.3 : 1);
  }

  // --- 軸：中心（0.5）で十字に交わる。プラス側は明るく矢印つき、マイナス側は少し暗く ---
  const A = AXIS;
  // （軸の説明中は、ほかの軸をうすくする：axisAlpha）
  ctx.globalAlpha = axisAlpha("x", 0.4); line([0.5 - A,0.5,0.5], [0.5,0.5,0.5], COLOR.x, 2.5);
  ctx.globalAlpha = axisAlpha("y", 0.4); line([0.5,0.5 - A,0.5], [0.5,0.5,0.5], COLOR.y, 2.5);
  ctx.globalAlpha = axisAlpha("z", 0.4); line([0.5,0.5,0.5 - A], [0.5,0.5,0.5], COLOR.z, 2.5);
  ctx.globalAlpha = axisAlpha("x"); arrow([0.5,0.5,0.5], [0.5 + A,0.5,0.5], COLOR.x);
  ctx.globalAlpha = axisAlpha("y"); arrow([0.5,0.5,0.5], [0.5,0.5 + A,0.5], COLOR.y);
  ctx.globalAlpha = axisAlpha("z"); arrow([0.5,0.5,0.5], [0.5,0.5,0.5 + A], COLOR.z);
  ctx.globalAlpha = 1;

  // 目盛り：0.1 ごとに小さな点、0 と 1 には数字
  for (let i = 0; i <= 10; i++) {
    const v = i / 10;
    if (i === 5) continue;
    for (const pt of [[v,0.5,0.5], [0.5,v,0.5], [0.5,0.5,v]]) {
      const q = project(pt);
      ctx.fillStyle = i % 5 === 0 ? "rgba(255,255,255,0.7)" : "rgba(255,255,255,0.3)";
      ctx.beginPath(); ctx.arc(q.x, q.y, i % 5 === 0 ? 2.6 : 1.6, 0, Math.PI * 2); ctx.fill();
    }
  }
  const ts = Math.max(9, W * 0.022);
  for (const v of [0, 1]) {
    const s = v.toFixed(1);
    text(s, [v,0.44,0.5], "#7d8c96", ts);         // X の目盛り
    text(s, [0.44,v,0.5], "#7d8c96", ts);         // Y の目盛り
    text(s, [0.5,0.44,v], "#7d8c96", ts);         // Z の目盛り
  }
  text("0.5", [0.45,0.45,0.45], "#7d8c96", ts);   // 中心

  const fs = Math.max(12, W * 0.034);
  ctx.globalAlpha = axisAlpha("x"); text("X 愛情", [0.5 + A + 0.09,0.5,0.5], COLOR.x, fs, "center", "bold");
  ctx.globalAlpha = axisAlpha("y"); text("Y エネルギー", [0.5,0.5 + A + 0.07,0.5], COLOR.y, fs, "center", "bold");
  ctx.globalAlpha = axisAlpha("z"); text("Z 緊張", [0.5,0.5,0.5 + A + 0.09], COLOR.z, fs, "center", "bold");
  ctx.globalAlpha = 1;
  updateAxisCard(now);

  // --- コトハの点 ---
  const X = shown.affection, Y = shown.energy, Z = shown.tension;
  const P = [X, Y, Z];
  const state = latest?.state || "awake";
  const rgb = STATE_RGB[state] || STATE_RGB.awake;

  // あしあと：0.2 秒ごとに今の場所を覚えて、古いものほどうすく描く
  trailTimer += dt;
  if (trailTimer > 0.2) {
    trailTimer = 0;
    trail.push(P.slice());
    if (trail.length > 90) trail.shift();
  }
  for (let i = 1; i < trail.length; i++) {
    const a = i / trail.length;
    line(trail[i - 1], trail[i], `rgba(${rgb},${a * 0.45})`, 1 + a * 1.5);
  }

  // 点から中心の水平な面へ下ろした線と、そこから X 軸・Z 軸へ引いた線
  // （どこにいるかが読み取りやすくなる）
  const F = [X, 0.5, Z];                  // 水平な面に落ちた影
  line(P, F, COLOR.y, 1.3, [5,5]);
  line(F, [X,0.5,0.5], COLOR.z, 1.3, [5,5]);
  line(F, [0.5,0.5,Z], COLOR.x, 1.3, [5,5]);
  for (const [s, c] of [[F, "rgba(255,255,255,0.8)"], [[X,0.5,0.5], COLOR.x], [[0.5,0.5,Z], COLOR.z]]) {
    const q = project(s);
    ctx.fillStyle = c;
    ctx.beginPath(); ctx.arc(q.x, q.y, 3.5, 0, Math.PI * 2); ctx.fill();
  }

  // 鼓動：起きているときは速く、寝ているときはゆっくり
  const period = state === "sleeping" ? 4.0 : state === "waking" ? 0.6 : 1.6;
  pulse = (pulse + dt / period) % 1;
  const p = project(P);
  const r = Math.max(8, W * 0.02);
  const ring = r + pulse * r * 5;
  ctx.strokeStyle = `rgba(${rgb},${(1 - pulse) * 0.8})`;
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(p.x, p.y, ring, 0, Math.PI * 2); ctx.stroke();

  const glow = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r * 5);
  glow.addColorStop(0, `rgba(${rgb},0.45)`);
  glow.addColorStop(1, `rgba(${rgb},0)`);
  ctx.fillStyle = glow;
  ctx.beginPath(); ctx.arc(p.x, p.y, r * 5, 0, Math.PI * 2); ctx.fill();

  // まんぷくの輪：点のまわりを、まんぷくの分だけ囲む
  const fr = r * 2.1;
  ctx.lineCap = "round";
  ctx.strokeStyle = "rgba(255,255,255,0.12)";
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(p.x, p.y, fr, 0, Math.PI * 2); ctx.stroke();
  const fc = fullnessColor(shown.fullness);
  ctx.strokeStyle = fc;
  ctx.shadowColor = fc;
  ctx.shadowBlur = 10;
  ctx.beginPath();
  ctx.arc(p.x, p.y, fr, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * shown.fullness);
  ctx.stroke();
  ctx.shadowBlur = 0;
  ctx.lineCap = "butt";

  ctx.fillStyle = "#ffffff";
  ctx.shadowColor = `rgb(${rgb})`;
  ctx.shadowBlur = 20;
  ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
  ctx.shadowBlur = 0;
  ctx.fillStyle = `rgb(${rgb})`;
  ctx.beginPath(); ctx.arc(p.x, p.y, r * 0.5, 0, Math.PI * 2); ctx.fill();

  // 点の横の名前ラベル（ようすと、まんぷく）
  const ls = Math.max(12, W * 0.032);
  const lx = p.x + fr + r * 0.8, ly = p.y - r * 1.2;
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  ctx.font = `bold ${ls}px ${FONT}`;
  ctx.strokeStyle = "rgba(0,0,0,0.85)";
  ctx.lineWidth = 5;
  ctx.strokeText("KOTOHA", lx, ly);
  ctx.fillStyle = COLOR.ink;
  ctx.fillText("KOTOHA", lx, ly);
  ctx.font = `${ls * 0.6}px ${FONT}`;
  const sub = (STATE_TEXT[state] || state.toUpperCase()) + "  ·  " + Math.round(shown.fullness * 100) + "%";
  ctx.strokeText(sub, lx, ly + ls * 0.95);
  ctx.fillStyle = `rgb(${rgb})`;
  ctx.fillText(sub, lx, ly + ls * 0.95);

  // 下の数字
  document.getElementById("x-value").textContent = X.toFixed(2);
  document.getElementById("y-value").textContent = Y.toFixed(2);
  document.getElementById("z-value").textContent = Z.toFixed(2);

  drawGauge(shown.fullness);

  requestAnimationFrame(draw);
}

// 開いたとき：値は今のものから始め（遠くからすべって来ないように）、あしあとも消す
function open() {
  if (opened) return;
  opened = true;
  for (const key in shown) shown[key] = target[key];
  trail.length = 0;
  lastFrame = performance.now();
  requestAnimationFrame(draw);
}

function close() {
  opened = false;
  showAxis(null);
  dragging = null;
}

window.kotohaGraph = { update, open, close, fullnessColor };
})();
