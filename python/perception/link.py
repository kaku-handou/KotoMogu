#目（eyes.py）と耳（voice.py）が、どちらも使う道具
import json
import socket

BRAIN = ("127.0.0.1", 5007) #brain.py
LLM = ("127.0.0.1", 5008)   #llm.py

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) #送るだけなので bind はいらない


def send(message, address=BRAIN):
    sock.sendto(json.dumps(message, ensure_ascii=False).encode("utf-8"), address)


#同じもの（表情や手の形）が HOLD_SECONDS 秒続いたら、1回だけ知らせる係
#  一瞬の見間違いを送らない・同じものを連打しないため
HOLD_SECONDS = 0.5

class Hold:
    def __init__(self):
        self.candidate = ""    #今続いているもの
        self.started = 0.0     #それが始まった時刻
        self.triggered = False #もう知らせたか

    def update(self, label, now):
        if label != self.candidate: #変わったので、時間を数え直す
            self.candidate = label
            self.started = now
            self.triggered = False

        if label and not self.triggered and now - self.started >= HOLD_SECONDS:
            self.triggered = True
            return True
        return False
