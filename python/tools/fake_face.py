import json
import socket

BRAIN_ADDRESS = ("127.0.0.1", 5007)     # ← 送り先を brain の窓口に

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

while True:
    name = input("face > ")

    message = {"type": "face", "action": name}     # ← 打った文字を入れる
    data = json.dumps(message).encode("utf-8")
    sock.sendto(data, BRAIN_ADDRESS)

    print("sent:", name)
