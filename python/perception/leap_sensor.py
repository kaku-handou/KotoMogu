"""
Leap Motion 1（1台）で、サブモニター（monitor/index.html）を操作するための手の位置を送る。

  起動：python フォルダで  python -m perception.leap_sensor

しくみ：
  Leap ─▶ このプログラム ─▶ http://localhost:8001/leap ─▶ index.html がカーソルを描く
  1秒に約60回、手の位置（画面の 0〜1）とグーかどうかを送る（Server-Sent Events という、
  ブラウザに送り続けるやり方）。クリックやドラッグの判断はページ（index.html）がする。

  本物のマウスは動かさない。だから Unity やスタッフのマウスとけんかしない。

手の位置の決め方：
  Leap の上に手をかざす。POINT で、人差し指の先か手のひらの真ん中かを選ぶ
  （Leap 1 は指先がぶれやすいので、だめなら手のひらに戻す）。
  左右 X_RANGE、高さ Y_LOW〜Y_HIGH（ミリ）を、縦長の画面（9:16）全体に当てはめる。
"""

import json
import threading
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
X_RANGE = 100        # 左右 ±100mm で、画面の左はし〜右はし
Y_LOW = 130          # この高さで画面のいちばん下
Y_HIGH = 480         # この高さで画面のいちばん上（左右 200mm：高さ 350mm ≒ 9:16）

# --- なめらかにする強さ（0〜1。小さいほどなめらかだが遅れる）---
SMOOTH_SLOW = 0.12   # ゆっくり動かしているとき（止めてクリックしやすいように、強くなめらかに）
SMOOTH_FAST = 0.6    # 速く動かしているとき（遅れないように）
FAST_SPEED = 600     # これ（mm/秒）より速いと「速い」

# --- グー（にぎる）の判定。行ったり来たりしないよう、入る値と出る値を分ける ---
GRAB_ON = 0.8
GRAB_OFF = 0.5

HAND_LOST_SECONDS = 0.2   # これだけ手が見えなければ「手なし」


def clamp01(v):
    return max(0.0, min(1.0, v))


class Hand:
    """いちばん新しい手の状態。Leap の係（別のスレッド）が書き、送る係が読む。"""

    def __init__(self):
        self.lock = threading.Lock()
        self.x = 0.5
        self.y = 0.5
        self.grab = False
        self.last_seen = 0.0
        self.last_frame = 0.0
        self.has_pos = False

    def update(self, palm, speed, grab_strength):
        nx = clamp01((palm.x + X_RANGE) / (2 * X_RANGE))
        ny = clamp01((Y_HIGH - palm.y) / (Y_HIGH - Y_LOW))
        k = SMOOTH_SLOW + (SMOOTH_FAST - SMOOTH_SLOW) * clamp01(speed / FAST_SPEED)
        with self.lock:
            if not self.has_pos or time.time() - self.last_seen > HAND_LOST_SECONDS:
                self.x, self.y = nx, ny          # 手が入ってきたときは、その場所から始める
            else:
                self.x += (nx - self.x) * k
                self.y += (ny - self.y) * k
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
            return {"hand": present, "x": round(self.x, 4), "y": round(self.y, 4),
                    "grab": present and self.grab}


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
        v = h.palm.velocity
        speed = (v.x ** 2 + v.y ** 2 + v.z ** 2) ** 0.5
        if POINT == "finger":
            point = h.index.distal.next_joint   # 人差し指のいちばん先
        else:
            point = h.palm.position
        hand.update(point, speed, h.grab_strength)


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
    """Leap からデータが止まったら知らせる。"""
    warned = False
    while True:
        time.sleep(1)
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
