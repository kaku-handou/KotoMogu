#unityと話す係を作る
#その係の中に、動きの名前を受け取って、unityに送るplayメソッドを作る
#brain.pyでインスタンスを作成する
#unityでplayを押した状態でbrain.pyを起動し、コトハがあいさつすれば成功

import json
import socket
import time

class UnityLink:
    def __init__(self): #selfはインスタンスそのもの
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.address = ("127.0.0.1", 5005)
        self.last_play = 0

    def play(self, motion):
            message = {"type": "play", "motion": motion}
            data = json.dumps(message).encode("utf-8")
            self.sock.sendto(data, self.address)
            self.last_play = time.time()

    def set_bool(self, name, value):
        message = {"type": "bool", "name": name, "value": value}
        data = json.dumps(message).encode("utf-8")
        self.sock.sendto(data, self.address)