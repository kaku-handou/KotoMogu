#perceptionからJSON形式で受け取る
#events.py型に変換する
#brain.pyに渡して、その中で動かす
import json
import socket
from brain.events import Face, FacePos, Speech, Llm, Hand, Hearing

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

            try:
                text = data.decode("utf-8") #バイトから文字への変換
                message = json.loads(text) #文字から辞書への変換
            except ValueError: #読めないデータ（途中で切れた JSON など）は捨てて、次を読む
                print("(receiver) 読めないデータを捨てました:", data[:100])
                continue
            if not isinstance(message, dict): #{...} の形でなければ捨てる
                print("(receiver) 形のちがうデータを捨てました:", data[:100])
                continue

            event = self.to_event(message)
            if event is not None:
                events.append(event)

        return events

    def to_event(self, message):
        kind = message.get("type")
        if kind == "face":
            return Face(
                    expression=message.get("expression", "")
                )

        if kind == "face_pos":
            return FacePos(
                    x=message.get("x", 0.5),
                    y=message.get("y", 0.5),
                    visitors=message.get("visitors", 0),
                    faces=message.get("faces", 0)
                )

        if kind == "speech":
            return Speech(
                text=message.get("text", ""),
                lang=message.get("lang", "")
            )

        if kind == "hearing":
            return Hearing()

        if kind == "llm":
            return  Llm(
                llm_affection=message.get("affection", 0),
                llm_tension=message.get("tension", 0),
                llm_confidence=message.get("confidence", 0.5),
                text=str(message.get("text", "")),
                lang=str(message.get("lang", "")),
                kotoha=message.get("kotoha") is True,
                show=message.get("show") is True,
                future=message.get("future") is True,
                reply=str(message.get("reply", "")),
                grow=str(message.get("grow", "")),
            )

        if kind == "hand":
            return Hand(
                gesture=message.get("gesture", "")
            )
        
        else:
            print("unknown type:", kind)
            return None
