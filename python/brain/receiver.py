#perceptionからJSON形式で受け取る
#events.py型に変換する
#brain.pyに渡して、その中で動かす
import json
import socket
from brain.events import Face

class Receiver:
    def __init__(self): #selfはインスタンスそのもの
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 5007)) #ポートを開く
        self.sock.setblocking(False) #messagesが空っぽの時でも待たない

    def poll(self):
        events = [] #届いたものを入れる

        while True:
            try:
                data, sender = self.sock.recvfrom(4096) #jsonと送り主のipとport
            except BlockingIOError:
                break

            text = data.decode("utf-8") #バイトから文字への変換
            message = json.loads(text) #文字から辞書への変換

            event = self.to_event(message)
            if event is not None:
                events.append(event)

        return events

    def to_event(self, message):
        kind = message.get("type")
        if message.get("type") == "face":
            return Face(action=message.get("action", ""))
        else:
            print("unknown type:", kind)
            return None