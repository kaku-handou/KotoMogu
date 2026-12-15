#手を見る係。eyes.py から 1枚ずつ映像をもらい、手の形を brain に送る
#  {"type":"hand","gesture":"Victory"}   同じ形が 0.5秒続いたら 1回
import math
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from perception.link import Hold, send

MODEL = Path(__file__).resolve().parent.parent / "models" / "gesture_recognizer.task"


class Hand:
    def __init__(self):
        self.detector = vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=4,
        ))
        self.hold = Hold()
        self.hands = []      #見つかった手（点の並び）
        self.biggest = None  #一番大きく写った手の番号。この手だけを使う
        self.gesture = ""    #その手の形
        self.score = 0.0     #形の自信（0〜1）
        self.side = ""       #Right / Left

    #映像 1枚を見て、brain に送る
    def look(self, frame, timestamp, now):
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        result = self.detector.recognize_for_video(image, timestamp)

        #手の大きさ＝手首（0番）から中指の付け根（9番）まで
        height, width = frame.shape[:2]
        size = lambda hand: math.dist((hand[0].x * width, hand[0].y * height), (hand[9].x * width, hand[9].y * height))

        self.hands = result.hand_landmarks
        self.biggest = max(range(len(self.hands)), key=lambda i: size(self.hands[i]), default=None)
        self.gesture, self.score, self.side = "", 0.0, ""
        if self.biggest is not None:
            best = result.gestures[self.biggest][0]
            self.gesture, self.score = best.category_name, best.score
            self.side = result.handedness[self.biggest][0].category_name

        #"None" は「どの形でもない」なので、手がないときと同じにする
        label = "" if self.gesture == "None" else self.gesture
        if self.hold.update(label, now):
            send({"type": "hand", "gesture": label})
            print(f"(hand) {label}")

    #確認用の窓に描く（右側に文字）
    def draw(self, frame):
        h, w = frame.shape[:2]
        for i, hand in enumerate(self.hands):
            color = (0, 0, 255) if i == self.biggest else (50, 235, 80) #赤：使っている手
            for point in hand:
                cv2.circle(frame, (int(point.x * w), int(point.y * h)), 4, color, -1)

        lines = [f"hands: {len(self.hands)}", f"gesture: {self.gesture}", f"score: {self.score:.2f}", f"side: {self.side}"]
        for i, line in enumerate(lines):
            cv2.putText(frame, line, (w - 300, 28 + i * 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (50, 235, 80), 2)

    def close(self):
        self.detector.close()
