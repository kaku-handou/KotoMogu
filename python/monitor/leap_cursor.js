// =====================================================================
//  Leap Motion の手で、このページを操作する（カーソル・クリック・ドラッグ）
//
//  使い方：ページの </body> の前に  <script src="leap_cursor.js"></script>  を 1行書くだけ。
//  デザインを作り直しても、この行を入れれば同じように動く。
//
//  ・手をかざす        → 画面にカーソルが出る（本物のマウスは動かさない）
//  ・ボタンの上で止める → 輪が満ちて、DWELL_MS でクリック
//      押せるもの：button、a、input、select、label、[onclick]、data-leap-click を付けたもの
//      押せるものの上にいる間は、その要素に class="leap-hover" が付く（CSS で光らせられる）
//  ・グー（にぎる）     → その場所でドラッグ（にぎった所に pointerdown、動かすと pointermove、
//                         ひらくと pointerup）。今のグラフはこれで回る
//
//  手の位置は perception/leap_sensor.py が http://localhost:8001/leap から送ってくる。
//  leap_sensor.py が動いていなくても、ページはふつうに動く（つながるまで静かに待つ）。
// =====================================================================
(() => {
  const DWELL_MS = 1000;        // 止めてからクリックまで
  const STILL_PX = 40;          // 止めている間、これ以上動いたら数え直し
  const COOLDOWN_MS = 1200;     // クリックしたあと、同じものを続けて押さないための休み
  const CLICKABLE = "button, a[href], input, select, textarea, label, [onclick], [data-leap-click]";
  const POINTER_ID = 77;        // 本物のマウスと区別するための番号

  // ---- 見た目 ----
  const style = document.createElement("style");
  style.textContent = `
    #leap-cursor {
      position: fixed; left: 0; top: 0; z-index: 99999;
      width: 64px; height: 64px; margin: -32px 0 0 -32px;
      pointer-events: none; display: none;
      transition: opacity 0.2s;
    }
    #leap-cursor svg { width: 100%; height: 100%; overflow: visible; }
    #leap-cursor .dot  { fill: #3fe0f0; transition: r 0.15s; }
    #leap-cursor .ring { fill: none; stroke: rgba(63,224,240,0.35); stroke-width: 2; }
    #leap-cursor .fill { fill: none; stroke: #3fe0f0; stroke-width: 4; stroke-linecap: round;
                         transform: rotate(-90deg); transform-origin: 32px 32px; }
    #leap-cursor.grab .dot { r: 14; }
    #leap-cursor.grab .ring { stroke: #3fe0f0; }
    #leap-cursor.clicked .ring { animation: leap-pop 0.35s ease-out; }
    @keyframes leap-pop { from { stroke: #fff; stroke-width: 8; } }
  `;
  document.head.appendChild(style);

  const R = 26, LEN = 2 * Math.PI * R;
  const cursor = document.createElement("div");
  cursor.id = "leap-cursor";
  cursor.innerHTML = `<svg viewBox="0 0 64 64">
      <circle class="ring" cx="32" cy="32" r="${R}"/>
      <circle class="fill" cx="32" cy="32" r="${R}" stroke-dasharray="0 ${LEN}"/>
      <circle class="dot" cx="32" cy="32" r="7"/>
    </svg>`;
  document.body.appendChild(cursor);
  const fillRing = cursor.querySelector(".fill");

  // ---- 状態 ----
  let x = 0, y = 0;
  let hover = null;            // いま上にいる押せるもの
  let dwellStart = 0, dwellX = 0, dwellY = 0;
  let cooldownUntil = 0, lastClicked = null;
  let dragTarget = null;       // グーでつかんでいる要素

  function setProgress(p) {
    fillRing.setAttribute("stroke-dasharray", `${LEN * p} ${LEN}`);
  }

  function pointer(type, target) {
    target.dispatchEvent(new PointerEvent(type, {
      bubbles: true, cancelable: true, composed: true,
      clientX: x, clientY: y, pointerId: POINTER_ID, pointerType: "mouse",
      isPrimary: true, button: 0, buttons: type === "pointerup" ? 0 : 1,
    }));
  }

  function setHover(el) {
    if (el === hover) return;
    if (hover) hover.classList.remove("leap-hover");
    hover = el;
    if (hover) hover.classList.add("leap-hover");
    dwellStart = performance.now(); dwellX = x; dwellY = y;
    if (el !== lastClicked) lastClicked = null;
    setProgress(0);
  }

  function release() {
    if (dragTarget) { pointer("pointerup", dragTarget); dragTarget = null; }
    cursor.classList.remove("grab");
  }

  function onHand(d) {
    if (!d.hand) {
      cursor.style.display = "none";
      release();
      setHover(null);
      return;
    }
    x = d.x * window.innerWidth;
    y = d.y * window.innerHeight;
    cursor.style.display = "block";
    cursor.style.transform = `translate(${x}px, ${y}px)`;

    const under = document.elementFromPoint(x, y);

    // ---- グーでドラッグ ----
    if (d.grab && !dragTarget && under) {
      dragTarget = under;
      cursor.classList.add("grab");
      setHover(null);
      pointer("pointerdown", dragTarget);
    } else if (d.grab && dragTarget) {
      pointer("pointermove", dragTarget);   // つかんだ要素に送り続ける（外に出ても離れない）
    } else if (!d.grab && dragTarget) {
      release();
    }
    if (dragTarget) return;

    // ---- 止めてクリック ----
    setHover(under ? under.closest(CLICKABLE) : null);
    if (!hover) return;
    const now = performance.now();
    if (Math.hypot(x - dwellX, y - dwellY) > STILL_PX) {
      dwellStart = now; dwellX = x; dwellY = y;      // 動いたら数え直し
    }
    if (now < cooldownUntil || hover === lastClicked) { setProgress(0); return; }
    const p = Math.min(1, (now - dwellStart) / DWELL_MS);
    setProgress(p);
    if (p >= 1) {
      hover.click();
      lastClicked = hover;                    // 一度離れるまで、同じものは押さない
      cooldownUntil = now + COOLDOWN_MS;
      setProgress(0);
      cursor.classList.remove("clicked"); void cursor.offsetWidth; cursor.classList.add("clicked");
    }
  }

  // ---- leap_sensor.py につなぐ（切れても EventSource が自分でつなぎ直す）----
  const url = `http://${location.hostname || "localhost"}:8001/leap`;
  const source = new EventSource(url);
  source.onmessage = e => onHand(JSON.parse(e.data));
  source.onerror = () => onHand({ hand: false });

  // ためしに動かすための入り口（ブラウザのコンソールから leapCursor({hand:true,x:.5,y:.5,grab:false})）
  window.leapCursor = onHand;
})();
