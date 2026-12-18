"""
Leap Motion 1（1台）で、サブモニター（monitor/index.html）を操作するための手の位置を送る。

  起動：python フォルダで  python -m perception.leap_sensor

しくみ：
  Leap ─▶ このプログラム ─▶ http://localhost:8001/leap ─▶ index.html がカーソルを描く
  1秒に約60回、手の位置（画面の 0〜1）・グーかどうか・指をどれだけ押しこんだかを送る
  （Server-Sent Events という、ブラウザに送り続けるやり方）。クリックやドラッグはページがする。

  本物のマウスは動かさない。だから Unity やスタッフのマウスとけんかしない。

手の位置の決め方：
  Leap の上に手をかざす。POINT で、人差し指の先か手のひらの真ん中かを選ぶ
  （Leap 1 は指先がぶれやすいので、だめなら手のひらに戻す）。
  左右 X_RANGE、高さ Y_LOW〜Y_HIGH（ミリ）を、縦長の画面（9:16）全体に当てはめる。

クリック（見えないガラスの板）：
  Leap はモニターの真下、緑のランプが自分側。だから指をモニターへ近づけると z（前後）が小さくなる。
  指先の z が TOUCH_Z より奥に入ったら「さわった」（press）。TOUCH_Z + RELEASE まで引いたら「はなした」。
  近さ near（0〜1）も送り、ページはカーソルの輪を小さくして見せる。
  DEBUG_Z = True のあいだは、指の z を 1秒ごとに表示する（TOUCH_Z を決めるため）。
"""

import json
import math
import threading
from collections import deque
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import leap

PORT = 8001
SEND_PER_SECOND = 60

# --- カーソルをどこに合わせるか ---
#   "finger" … 人差し指の先（2026-12-18 に koki が試して決めた。ぶれず、グーでもきれいに動かせた）
#   "palm"   … 手のひらの真ん中（Leap 1 でいちばん安定する。指先がぶれるならこちらに戻す）
POINT = "finger"

# --- 手を動かす範囲（ミリ。Leap の真上が x=0）。本番の置き場所で調整する ---
# 2026-12-18：感度を下げるため 2割広げた（前は ±100mm・130〜480mm。1mm で約 5.4px → 約 4.5px）
X_RANGE = 120        # 左右 ±120mm で、画面の左はし〜右はし
Y_LOW = 130          # この高さで画面のいちばん下
Y_HIGH = 550         # この高さで画面のいちばん上（左右 240mm：高さ 420mm ≒ 9:16）
Y_UP = 35            # カーソルを上にずらす（mm）。高さ 420mm の 1/12 ≒ 縦のモニター（高さ約60cm）で約5cm（koki の希望）

# --- 見えないガラスの板（ミリ。z は Leap の真上が 0、モニター側がマイナス）。本番の置き場所で調整する ---
TOUCH_Z = 0          # 指先がこれより奥（モニター側）に入ったら「さわった」
APPROACH = 60        # 板の手前この距離から、カーソルの輪が小さくなりはじめる
RELEASE = 15         # 板から手前にこれだけ引いたら「はなした」（ふるえで 2回押さないため）
DEBUG_Z = True       # True のあいだ、指の z と、カーソルのぶれの大きさを 1秒ごとに表示する
SCREEN_W, SCREEN_H = 1080, 1920   # 縦のモニターのピクセル（ぶれの表示に使うだけ）

# --- ふるえ止め（One Euro フィルター。2026-12-18、koki の希望で「ブレなく、ほんのちょっと遅れてついてくる」）---
# 指先がほとんど動いていないときは強くなめらかにしてカーソルを止め、大きく動かしたときは追いつくようにする。
# 速さは指先そのものの動きで決める（前は手のひらの速さだったので、指先だけのふるえを見逃していた）。
CALM = 0.8       # 止まっているときの強さ（Hz）。小さいほどブレが消えるが、遅れる
FOLLOW = 0.006   # 動かしたときの追いつき方。大きいほど速く動かしたとき遅れない（そのぶんブレやすい）

# --- グー（にぎる）の判定。行ったり来たりしないよう、入る値と出る値を分ける ---
GRAB_ON = 0.8
GRAB_OFF = 0.5

HAND_LOST_SECONDS = 0.2   # これだけ手が見えなければ「手なし」


def clamp01(v):
    return max(0.0, min(1.0, v))


class OneEuro:
    """One Euro フィルター（1つの数をなめらかにする）。止まっているときは強く、速いときは弱くなめらかにする。"""

    def __init__(self):
        self.value = None
        self.speed = 0.0
        self.t = 0.0

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def reset(self, value, t):
        self.value, self.speed, self.t = value, 0.0, t

    def __call__(self, value, t):
        if self.value is None:
            self.reset(value, t)
            return value
        dt = max(t - self.t, 1e-3)
        self.t = t
        a = self._alpha(1.0, dt)                                   # 速さもなめらかにしてから使う
        self.speed += ((value - self.value) / dt - self.speed) * a
        cutoff = CALM + FOLLOW * abs(self.speed)
        self.value += (value - self.value) * self._alpha(cutoff, dt)
        return self.value


class Hand:
    """いちばん新しい手の状態。Leap の係（別のスレッド）が書き、送る係が読む。"""

    def __init__(self):
        self.lock = threading.Lock()
        self.x = 0.5
        self.y = 0.5
        self.grab = False
        self.z = 999.0
        self.press = False
        self.armed = False       # 一度板の手前に出てから押せる（手を入れたとたんに押されないように）
        self.last_seen = 0.0
        self.last_frame = 0.0
        self.has_pos = False
        self.fx, self.fy, self.fz = OneEuro(), OneEuro(), OneEuro()   # 指先の左右・高さ・前後（mm）
        self.raw_px = deque()      # ぶれの大きさを表示するため：直近1秒の（時刻, フィルター前の画面の位置, 後の位置）

    def update(self, point, grab_strength):
        now = time.time()
        with self.lock:
            if not self.has_pos or now - self.last_seen > HAND_LOST_SECONDS:
                for f, v in ((self.fx, point.x), (self.fy, point.y), (self.fz, point.z)):
                    f.reset(v, now)                 # 手が入ってきたときは、その場所から始める
                self.press = False
                self.armed = False
                self.raw_px.clear()
            mx, my = self.fx(point.x, now), self.fy(point.y, now)
            self.z = self.fz(point.z, now)
            self.x = clamp01((mx + X_RANGE) / (2 * X_RANGE))
            self.y = clamp01((Y_HIGH - (my + Y_UP)) / (Y_HIGH - Y_LOW))
            if DEBUG_Z:
                raw = (clamp01((point.x + X_RANGE) / (2 * X_RANGE)) * SCREEN_W,
                       clamp01((Y_HIGH - (point.y + Y_UP)) / (Y_HIGH - Y_LOW)) * SCREEN_H)
                self.raw_px.append((now, raw, (self.x * SCREEN_W, self.y * SCREEN_H)))
                while self.raw_px and now - self.raw_px[0][0] > 1.0:
                    self.raw_px.popleft()
            # ガラスの板
            if self.z > TOUCH_Z + RELEASE:
                self.armed = True
                self.press = False
            elif self.z < TOUCH_Z and self.armed:
                self.press = True
            if self.grab:
                self.grab = grab_strength > GRAB_OFF
            else:
                self.grab = grab_strength > GRAB_ON
            self.has_pos = True
            self.last_seen = time.time()

    def snapshot(self):
        with self.lock:
            present = time.time() - self.last_seen < HAND_LOST_SECONDS
            if not present:
                self.grab = False
                self.press = False
            near = clamp01((TOUCH_Z + APPROACH - self.z) / APPROACH)
            return {"hand": present, "x": round(self.x, 4), "y": round(self.y, 4),
                    "grab": present and self.grab,
                    "near": round(near, 3), "press": present and self.press}


hand = Hand()


class Listener(leap.Listener):
    def on_connection_event(self, event):
        print("(leap) サービスにつながりました")

    def on_connection_lost_event(self, event):
        print("(leap) サービスとの接続が切れました（自動でつなぎ直します）")

    def on_device_event(self, event):
        try:
            with event.device.open():
                serial = event.device.get_info().serial
        except Exception:
            serial = "?"
        print(f"(leap) Leap を見つけました：{serial}")

    def on_device_lost_event(self, event):
        print("(leap) Leap が見えなくなりました（USB を確かめてください）")

    def on_tracking_event(self, event):
        hand.last_frame = time.time()
        if not event.hands:
            return
        h = event.hands[0]   # 1人で使う前提。2本見えたら最初の手
        if POINT == "finger":
            point = h.index.distal.next_joint   # 人差し指のいちばん先
        else:
            point = h.palm.position
        hand.update(point, h.grab_strength)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/leap":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")   # 8000 番のページから読めるように
        self.end_headers()
        try:
            while True:
                msg = "data: " + json.dumps(hand.snapshot()) + "\n\n"
                self.wfile.write(msg.encode("utf-8"))
                self.wfile.flush()
                time.sleep(1 / SEND_PER_SECOND)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass   # ページが閉じた・読み直した

    def log_message(self, format, *args):
        pass


def watch():
    """Leap からデータが止まったら知らせる。DEBUG_Z なら指の前後（z）も見せる。"""
    warned = False
    while True:
        time.sleep(1)
        if DEBUG_Z and time.time() - hand.last_seen < HAND_LOST_SECONDS:
            mark = "さわった" if hand.press else ("" if hand.armed else "（一度手前に引くと押せる）")
            print(f"(leap) 指の前後 z = {hand.z:6.0f} mm   板 TOUCH_Z = {TOUCH_Z}   {mark}")
            # ぶれ：直近1秒でカーソルが動いた幅（ピクセル）。指を止めたときに見ると、ふるえの大きさになる
            with hand.lock:
                samples = list(hand.raw_px)
            if len(samples) > 10:
                def spread(i, j):
                    vals = [s[i][j] for s in samples]
                    return max(vals) - min(vals)
                print(f"(leap) ぶれ（1秒の幅）  ふるえ止めなし 横 {spread(1, 0):4.0f} 縦 {spread(1, 1):4.0f} px"
                      f"  →  あり 横 {spread(2, 0):4.0f} 縦 {spread(2, 1):4.0f} px")
        stopped = time.time() - hand.last_frame > 3
        if stopped and not warned:
            print("(leap) データが届いていません。止まり続けるなら「サービス」→ UltraleapTracking を再起動")
        if not stopped and warned:
            print("(leap) データがまた届きはじめました")
        warned = stopped


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"(leap) 送り先：http://localhost:{PORT}/leap")

    connection = leap.Connection()
    connection.add_listener(Listener())
    with connection.open():
        connection.set_tracking_mode(leap.TrackingMode.Desktop)   # Leap を机に上向きに置く
        threading.Thread(target=watch, daemon=True).start()
        while True:
            time.sleep(1)


if __name__ == "__main__":
    main()
