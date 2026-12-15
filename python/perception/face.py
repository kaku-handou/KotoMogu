#顔を見る係。eyes.py から 1枚ずつ映像をもらい、表情と位置を brain に送る
#  {"type":"face","expression":"smile"}                          同じ表情が 0.5秒続いたら 1回
#  {"type":"face_pos","x":0.4,"y":0.5,"visitors":1,"faces":1}   0.1秒ごと
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from perception.link import Hold, send

MODEL = Path(__file__).resolve().parent.parent / "models" / "face_landmarker.task"

WIDTH = 640             #顔の AI にはこの横幅に縮めて渡す（小さいほうが速い）
NEAR_SIZE = 0.07        #目と目の間がこれより大きければ「近くにいる人」（画面の横幅を 1 とする）
POSITION_SECONDS = 0.1  #位置を送る間隔

#画面に出す表情の数値（しきい値を調整するとき用）
NAMES = [
    "eyeBlinkLeft", "eyeBlinkRight", "browInnerUp", "eyeWideLeft", "eyeWideRight",
    "jawOpen", "mouthPucker", "browDownLeft", "browDownRight", "mouthSmileLeft", "mouthSmileRight",
]


#表情の数値から、表情の名前を決める。上にあるものほど優先
def expression(scores):
    get = lambda name: scores.get(name, 0)

    smile = min(get("mouthSmileLeft"), get("mouthSmileRight")) >= 0.2
    jaw_open = get("jawOpen") >= 0.3

    if smile and not jaw_open:
        return "smile"
    if abs(get("eyeBlinkLeft") - get("eyeBlinkRight")) >= 0.15:
        return "wink"
    if min(get("eyeBlinkLeft"), get("eyeBlinkRight")) >= 0.5:
        return "eyes_closed"
    if jaw_open and get("browInnerUp") >= 0.3:
        return "surprised"
    if get("mouthPucker") >= 0.9:
        return "kiss"
    if min(get("browDownLeft"), get("browDownRight")) > 0.01:
        return "frown"
    return ""


#顔の大きさ＝目じりと目じりの間（33番と263番の点）
def size_of(face):
    return face[263].x - face[33].x


class Face:
    def __init__(self):
        self.detector = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL)),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=4,
            output_face_blendshapes=True, #表情の数値も出す
        ))
        self.hold = Hold()
        self.next_position_at = 0.0
        self.faces = []       #見つかった顔（点の並び）
        self.nearest = None   #一番近い顔の番号
        self.visitors = 0     #近くにいる人の数
        self.scores = {}      #一番近い顔の、表情の数値
        self.label = ""       #一番近い顔の、表情の名前

    #映像 1枚を見て、brain に送る
    def look(self, frame, timestamp, now):
        height, width = frame.shape[:2]
        if width > WIDTH:
            frame = cv2.resize(frame, (WIDTH, round(height * WIDTH / width)), interpolation=cv2.INTER_AREA)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        result = self.detector.detect_for_video(image, timestamp)

        self.faces = result.face_landmarks
        near = [i for i, face in enumerate(self.faces) if size_of(face) >= NEAR_SIZE]
        self.visitors = len(near)
        self.nearest = max(near, key=lambda i: size_of(self.faces[i]), default=None)

        self.scores = {}
        if self.nearest is not None and result.face_blendshapes:
            self.scores = {b.category_name: b.score for b in result.face_blendshapes[self.nearest]}
        self.label = expression(self.scores)

        if now >= self.next_position_at:
            self.next_position_at = now + POSITION_SECONDS
            self.send_position()

        if self.hold.update(self.label, now):
            send({"type": "face", "expression": self.label})
            print(f"(face) {self.label}")

    def send_position(self):
        if self.nearest is None: #近くに誰もいない
            send({"type": "face_pos", "x": 0.5, "y": 0.5, "visitors": 0, "faces": 0})
            return
        nose = self.faces[self.nearest][1] #1番の点＝鼻の先
        send({"type": "face_pos", "x": round(nose.x, 3), "y": round(nose.y, 3),
              "visitors": self.visitors, "faces": len(self.faces)})

    #確認用の窓に描く（左側に文字）
    def draw(self, frame):
        h, w = frame.shape[:2]
        for i, face in enumerate(self.faces):
            size = size_of(face)
            if i == self.nearest:
                color = (0, 0, 255)     #赤：一番近い人
                for point in face:
                    cv2.circle(frame, (int(point.x * w), int(point.y * h)), 1, (0, 255, 0), -1)
            elif size >= NEAR_SIZE:
                color = (50, 235, 80)   #緑：近くにいる人
            else:
                color = (160, 160, 160) #灰：遠くの人
            side = face[454]            #顔の横の点
            cv2.putText(frame, f"size:{size:.3f}", (int(side.x * w), int(side.y * h)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        cv2.putText(frame, f"expression: {self.label}", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (50, 235, 80), 2)
        cv2.putText(frame, f"visitors: {self.visitors}", (12, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (50, 235, 80), 2)
        for i, name in enumerate(NAMES):
            cv2.putText(frame, f"{name}: {self.scores.get(name, 0):.2f}", (12, 88 + i * 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 165, 255), 2)

    def close(self):
        self.detector.close()
