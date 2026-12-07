"""Send camera and animation events to Unity over localhost."""

import json
import socket


class UnityLink:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.address = ("127.0.0.1", 5005)

    def _send(self, message):
        self.sock.sendto(json.dumps(message).encode("utf-8"), self.address)

    def play(self, action):
        self._send({"type": "play", "action": action})

    def face(self, expression):
        self._send({"type": "face", "action": expression})

    def set_bool(self, name, value):
        self._send({"type": "bool", "name": name, "value": value})
