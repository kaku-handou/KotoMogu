#unityと話す係を作る
#その係の中に、動きの名前を受け取って、unityに送るplayメソッドを作る
#brain.pyでインスタンスを作成する
#unityでplayを押した状態でbrain.pyを起動し、コトハがあいさつすれば成功

import json
import socket
import time
from brain.events import Finished

class UnityLink:
    def __init__(self): #selfはインスタンスそのもの
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.address = ("127.0.0.1", 5005)
        self.last_play = 0
        self.moving = None #今している動きの名前。「終わったよ」が届いたら None

        #受け取る用の口。送る用と分ける（Windows では、Unity がいないときに送ると、同じ口の受け取りがエラーになる）
        self.finished_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.finished_sock.bind(("127.0.0.1", 5006))
        self.finished_sock.setblocking(False)

    def play(self, motion):
            message = {"type": "play", "motion": motion}
            data = json.dumps(message).encode("utf-8")
            self.sock.sendto(data, self.address)
            self.last_play = time.time()
            self.moving = motion

    def poll(self): #Unity から届いた「終わったよ」を全部取り出す
        finished = []
        while True:
            try:
                data, sender = self.finished_sock.recvfrom(4096)
            except BlockingIOError:
                break
            try:
                message = json.loads(data.decode("utf-8"))
            except ValueError: #読めないデータは捨てて、次を読む
                print("(unity_link) 読めないデータを捨てました:", data[:100])
                continue
            if isinstance(message, dict) and message.get("type") == "finished":
                finished.append(Finished(motion=message.get("motion", "")))
                if message.get("motion") == self.moving:
                    self.moving = None
        return finished

    def cry(self, kind): #鳴く。kind は鳴き声の種類（happy・sad・howl・cold・idle・sleep）
        message = {"type": "cry", "kind": kind}
        data = json.dumps(message).encode("utf-8")
        self.sock.sendto(data, self.address)

    def set_bool(self, name, value):
        message = {"type": "bool", "name": name, "value": value}
        data = json.dumps(message).encode("utf-8")
        self.sock.sendto(data, self.address)

    def look(self, x, y, on): #顔の位置（カメラの映像の 0〜1）を見る。on が False なら、見るのをやめる（0.1秒ごとに送る）
        message = {"type": "look", "x": x, "y": y, "on": on}
        data = json.dumps(message).encode("utf-8")
        try:
            self.sock.sendto(data, self.address)
        except OSError: #Unity がいなくても brain は止まらない（何度も送るので、念のため）
            pass