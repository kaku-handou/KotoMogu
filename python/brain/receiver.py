"""Receive camera events on the local Python brain port."""

import json
import math
import socket

from brain.events import Face, FacePos


class Receiver:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 5007))
        self.sock.setblocking(False)

    def poll(self):
        events = []
        for _ in range(64):
            try:
                data, _ = self.sock.recvfrom(4096)
            except BlockingIOError:
                break
            try:
                event = self.to_event(json.loads(data))
            except (ValueError, RecursionError):
                continue
            if event is not None:
                events.append(event)
        return events

    @staticmethod
    def to_event(message):
        if not isinstance(message, dict):
            return None
        kind = message.get("type")
        if kind == "face":
            label = message.get("action", message.get("expression"))
            return Face(expression=label) if isinstance(label, str) and label else None
        if kind == "face_pos":
            x, y = message.get("x", 0.5), message.get("y", 0.5)
            visitors, faces = message.get("visitors", message.get("visitor", 0)), message.get("faces", 0)
            if all(type(v) in (int, float) and 0 <= v <= 1 and math.isfinite(v) for v in (x, y)) and (
                    type(visitors) is int and type(faces) is int and 0 <= visitors <= faces):
                return FacePos(x=x, y=y, visitors=visitors, faces=faces)
        return None
