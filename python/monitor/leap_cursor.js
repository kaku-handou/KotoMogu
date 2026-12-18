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
//                           ひらくと pointerup）。今のグラフはこれで回る
//
//  手の位置・板にさわったかは perception/leap_sensor.py が http://localhost:8001/leap から送ってくる
//  （板の位置 TOUCH_Z もそちらで決める）。
//  leap_sensor.py が動いていなくても、ページはふつうに動く（つながるまで静かに待つ）。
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
  let x = 0, y = 0;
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
      release();
      setHover(null);
      wasPress = false;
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
    if (dragTarget) { ring.setAttribute("r", R_FAR); wasPress = !!d.press; return; }

    // ---- 押しこんでクリック ----
    setHover(under ? under.closest(CLICKABLE) : null);
    const near = d.near || 0;
    ring.setAttribute("r", d.press ? R_NEAR : R_FAR - (R_FAR - R_NEAR) * near);
    if (d.press && !wasPress) {            // 板にさわった瞬間だけ（さわったままでは押し続けない）
      flash();
      if (hover) hover.click();
    }
    wasPress = !!d.press;
  }

  // ---- leap_sensor.py につなぐ（切れても EventSource が自分でつなぎ直す）----
  const url = `http://${location.hostname || "localhost"}:8001/leap`;
  const source = new EventSource(url);
  source.onmessage = e => onHand(JSON.parse(e.data));
  source.onerror = () => onHand({ hand: false });

  // ためしに動かすための入り口（ブラウザのコンソールから leapCursor({hand:true,x:.5,y:.5,near:0,press:false})）
  window.leapCursor = onHand;
})();
