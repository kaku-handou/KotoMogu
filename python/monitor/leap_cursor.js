// =====================================================================
//  Leap Motion の手で、このページを操作する（カーソル・クリック・ドラッグ）
//
//  使い方：ページの </body> の前に  <script src="leap_cursor.js"></script>  を 1行書くだけ。
//  デザインを作り直しても、この行を入れれば同じように動く。
//
//  ・手をかざす          → 画面にカーソルが出る（本物のマウスは動かさない）
//  ・指をモニターへ押しこむ → 見えないガラスの板にさわったら、カーソルの下のものをクリック
//      近づくほどカーソルの輪が小さくなり、さわった瞬間に光る。指を引くと、また押せる
//      押せるもの：button、a、input、select、label、[onclick]、data-leap-click を付けたもの
//      押せるものの上にいる間は、その要素に class="leap-hover" が付く（CSS で光らせられる）
//  ・グー（にぎる）       → その場所でドラッグ（にぎった所に pointerdown、動かすと pointermove、
//                           ひらくと pointerup）。つばさはこれで羽ばたく
//
//  手の位置・板にさわったかは perception/leap_sensor.py が http://localhost:8001/leap から送ってくる
//  （板の位置 TOUCH_Z もそちらで決める）。
//  leap_sensor.py が動いていなくても、ページはふつうに動く（つながるまで静かに待つ）。
//
//  なめらかに動かすしくみ（2026-12-18）：手の位置は 1秒に約57回しか届かず、画面の描き直し（60回以上）と
//  合わないので、届いた位置へ飛ぶとコマ落ちのようにカクつく。そこで、届いた位置を時刻つきで覚えておき、
//  画面を描き直すたびに「少し前（届く間隔の 1.3倍）」の時刻の位置を、前後 2つの間から計算して描く（約20ms 遅れる）。
//  グーで回すときも、この位置を使う。
// =====================================================================
(() => {
  const CLICKABLE = "button, a[href], input, select, textarea, label, [onclick], [data-leap-click]";
  const POINTER_ID = 77;        // 本物のマウスと区別するための番号

  // ---- 見た目 ----
  const style = document.createElement("style");
  style.textContent = `
    #leap-cursor {
      position: fixed; left: 0; top: 0; z-index: 99999;
      width: 64px; height: 64px; margin: -32px 0 0 -32px;
      pointer-events: none; display: none;
    }
    #leap-cursor svg { width: 100%; height: 100%; overflow: visible; }
    #leap-cursor .dot  { fill: #3fe0f0; transition: r 0.15s; }
    #leap-cursor .ring { fill: none; stroke: rgba(63,224,240,0.55); stroke-width: 2.5; }
    #leap-cursor.hover .ring { stroke: #3fe0f0; }
    #leap-cursor.grab .dot { r: 14; }
    #leap-cursor.grab .ring { stroke: #3fe0f0; }
    #leap-cursor.clicked .ring { animation: leap-pop 0.35s ease-out; }
    @keyframes leap-pop { from { stroke: #fff; stroke-width: 8; } }
  `;
  document.head.appendChild(style);

  const R_FAR = 26, R_NEAR = 9;   // 輪の大きさ：遠いとき〜板にさわる直前
  const cursor = document.createElement("div");
  cursor.id = "leap-cursor";
  cursor.innerHTML = `<svg viewBox="0 0 64 64">
      <circle class="ring" cx="32" cy="32" r="${R_FAR}"/>
      <circle class="dot" cx="32" cy="32" r="7"/>
    </svg>`;
  document.body.appendChild(cursor);
  const ring = cursor.querySelector(".ring");

  // ---- 状態 ----
  let x = 0, y = 0;            // いま画面に描いているカーソルの位置（なめらかにつないだもの）
  let shown = false;           // カーソルが出ているか
  let samples = [];            // 届いた位置 [{t, x, y}]（新しいものが最後。数個だけ残す）
  let gap = 1000 / 57;         // データが届く間隔（ms）。届くたびに測りなおす
  const BEHIND = 1.3;          // 描く時刻を「届く間隔」の何倍だけ前にするか（届くのが少しおくれても、前後 2つがそろうように）
  let hover = null;            // いま上にいる押せるもの
  let wasPress = false;
  let dragTarget = null;       // グーでつかんでいる要素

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
    cursor.classList.toggle("hover", !!hover);
  }

  function release() {
    if (dragTarget) { pointer("pointerup", dragTarget); dragTarget = null; }
    cursor.classList.remove("grab");
  }

  function flash() {
    cursor.classList.remove("clicked"); void cursor.offsetWidth; cursor.classList.add("clicked");
  }

  function onHand(d) {
    if (!d.hand) {
      cursor.style.display = "none";
      shown = false;
      release();
      setHover(null);
      wasPress = false;
      return;
    }
    const now = performance.now();
    const tx = d.x * window.innerWidth, ty = d.y * window.innerHeight;
    if (!shown) {                          // 手が入ってきたときは、その場所にすぐ出す
      samples = [];
      x = tx; y = ty;
      shown = true;
      cursor.style.display = "block";
      draw();
    } else {
      const g = now - samples[samples.length - 1].t;
      if (g > 4 && g < 60) gap += (g - gap) * 0.1;   // 届く間隔をゆっくり測りなおす（とびぬけた値は無視）
    }
    samples.push({ t: now, x: tx, y: ty });
    if (samples.length > 8) samples.shift();

    const under = document.elementFromPoint(x, y);

    // ---- グーでドラッグ ----
    if (d.grab && !dragTarget && under) {
      dragTarget = under;
      cursor.classList.add("grab");
      setHover(null);
      pointer("pointerdown", dragTarget);
    } else if (!d.grab && dragTarget) {
      release();
    }
    if (dragTarget) { ring.setAttribute("r", R_FAR); wasPress = !!d.press; return; }

    // ---- 押しこんでクリック ----
    setHover(under ? under.closest(CLICKABLE) : null);
    const near = d.near || 0;
    ring.setAttribute("r", d.press ? R_NEAR : R_FAR - (R_FAR - R_NEAR) * near);
    if (d.press && !wasPress) {            // 板にさわった瞬間だけ（さわったままでは押し続けない）
      flash();
      if (hover) hover.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, clientX: x, clientY: y }));   // どこを押したかも伝える（つばさの羽のため）
    }
    wasPress = !!d.press;
  }

  function draw() {
    cursor.style.transform = `translate(${x}px, ${y}px)`;
    window.leapPos = { x, y };             // ページが「今どこをさわっているか」を知るため（つばさの羽が光る）
  }

  // ---- 画面を描き直すたびに、目的地へ少しずつ進める ----
  function frame() {
    requestAnimationFrame(frame);
    if (!shown) return;
    const at = performance.now() - gap * BEHIND;   // この時刻の位置を描く
    let a = samples[0], b = samples[samples.length - 1];
    for (let i = samples.length - 1; i > 0; i--) {
      if (samples[i - 1].t <= at) { a = samples[i - 1]; b = samples[i]; break; }
    }
    const k = b.t > a.t ? Math.max(0, Math.min(1, (at - a.t) / (b.t - a.t))) : 1;   // a と b の間のどこか
    const nx = a.x + (b.x - a.x) * k, ny = a.y + (b.y - a.y) * k;
    if (nx === x && ny === y) return;
    x = nx; y = ny;
    draw();
    if (dragTarget) pointer("pointermove", dragTarget);   // つかんだ要素に送り続ける（外に出ても離れない）
  }
  requestAnimationFrame(frame);

  // ---- leap_sensor.py につなぐ（切れても EventSource が自分でつなぎ直す）----
  const url = `http://${location.hostname || "localhost"}:8001/leap`;
  const source = new EventSource(url);
  source.onmessage = e => {
    const d = JSON.parse(e.data);
    window.leapState = { hand: !!d.hand, at: performance.now() };   // ページが「Leap がつながっているか・手があるか」を知るため（Leap の案内に使う）
    onHand(d);
  };
  source.onerror = () => onHand({ hand: false });

  // ためしに動かすための入り口（ブラウザのコンソールから leapCursor({hand:true,x:.5,y:.5,near:0,press:false})）
  window.leapCursor = onHand;
})();
