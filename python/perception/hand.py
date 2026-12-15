import time
import cv2
import math
import json
import socket
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from perception.camera import find_port

use_camera = "hd webcam"

class HandDetector:
    def __init__(self, model_path):
        base_options = mp_python.BaseOptions(model_asset_path=model_path)
        options = vision.GestureRecognizerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=4,
        )
        self.landmarker = vision.GestureRecognizer.create_from_options(options)
        self.last_timestamp = 0

    def detect(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        timestamp = int(time.monotonic() * 1000)
        if timestamp <= self.last_timestamp:
            timestamp = self.last_timestamp + 1
        self.last_timestamp = timestamp

        result = self.landmarker.recognize_for_video(image, timestamp)
        return result

    def close(self):
        self.landmarker.close()

class Send:
    def __init__(self):
        self.candidate = "" #今続いているgesture
        self.started = 0.0 #そのgestureが始まった時刻
        self.triggered = False #そのgestureをもう送ったか
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) #ソケット作成

    def send(self, gesture):
        hand_json = json.dumps({"type": "hand", "gesture": gesture}).encode("utf-8")
        self.sock.sendto(hand_json, ("127.0.0.1", 5007))

    def update(self, now, gesture):
        if self.candidate == gesture and not ((gesture == "None") or (gesture == "")):
            if self.triggered is False and now - self.started > 0.5:
                self.send(gesture)
                self.started = 0.0
                self.triggered = True
                print(f'(hand.py) send: {gesture}')
        else:
            self.candidate = gesture
            self.started = now
            self.triggered = False



if __name__ == "__main__":
    from perception.camera import Camera

    
    index = find_port(use_camera.lower())
    camera = Camera(index)

    detector = HandDetector("models/gesture_recognizer.task")
    sender = Send()

    cv2.namedWindow("hand", cv2.WINDOW_NORMAL) #マウスで大きさを変えられる窓にする
    cv2.resizeWindow("hand", 960, 540) #最初の大きさ

    while True:
        now = time.monotonic() #画像を読み込むたびその時刻を入れる
        status_dict = {
            "Right": 0,
            "Left": 0,
            "gesture": "",
            "score": 0,
            "side": ""
        }
        biggest_index = None
        biggest_size = 0

        frame = camera.read()
        if frame is None:
            break

        result = detector.detect(frame)

        hands = len(result.hand_landmarks)

        if hands > 0:
            h, w = frame.shape[:2]
            for hand_index in range(hands):
                hand_landmarks = result.hand_landmarks[hand_index]

                #左右計算
                side = result.handedness[hand_index][0].category_name
                status_dict[side] += 1
                
                #手の大きさ
                point0 = (hand_landmarks[0].x * w, hand_landmarks[0].y * h)
                point9 = (hand_landmarks[9].x * w, hand_landmarks[9].y * h)
                size = math.dist(point0, point9)
                if size > biggest_size:
                    biggest_size = size
                    biggest_index = hand_index

            #描画
            for hand_index in range(hands):
                hand_landmarks = result.hand_landmarks[hand_index]
                if biggest_index == hand_index:
                    bgr = (0, 0, 255)
                    gesture = result.gestures[hand_index][0].category_name
                    score = round(result.gestures[hand_index][0].score, 2)
                    side = result.handedness[hand_index][0].category_name

                    status_dict["gesture"] = gesture
                    status_dict["score"] = score
                    status_dict["side"] = side
                else:
                    bgr = (50, 235, 80)

                for i, point in enumerate(hand_landmarks):
                    x = int(point.x * w)
                    y = int(point.y * h)

                    cv2.circle(frame, (x, y), 4, bgr, -1)
                    cv2.putText(frame, str(i), (x + 5, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

        status_list = [
            "Right",
            "Left",
            "gesture",
            "score",
            "side"
        ]

        sender.update(now, status_dict.get("gesture", ""))
        for i, status in enumerate(status_list):
            cv2.putText(frame, f'{status}: {status_dict.get(status)}', (12, 28 + i * 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (50, 235, 80), 2)
        cv2.imshow("hand", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    detector.close()
    camera.release()
    cv2.destroyAllWindows()