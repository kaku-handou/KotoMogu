"""Use one webcam for expressions and optional local visitor memory."""
# ===================================================================
# 顔カメラ：カメラの映像から顔を見つけて、表情を判定し、brain に送る
#
#   カメラ → 1枚ずつ読む → 顔の点と表情の数値を AI で出す
#        → 「笑顔」などを判定 → 0.5秒続いたら brain（5007番）に送る
#
#   起動のしかた（02_Start_Camera.bat がこれを呼ぶ）
#     python run_camera.py --camera 0                  内蔵カメラ
#     python run_camera.py --camera 1 --backend msmf   Camo（iPhone）
#     python run_camera.py --memory                    顔を覚えるモードあり
#     python run_camera.py --forget                    覚えた顔を全部消す
# ===================================================================
import argparse                      # 起動するときの「--camera 1」などを読む道具
from contextlib import closing       # 使い終わったら自動で閉じてくれる道具
import json                          # 辞書 ⇔ JSON の文字
import socket                        # UDP で brain に送る道具
import time                          # 今の時刻
from pathlib import Path             # ファイルの場所を扱う道具

import cv2                           # OpenCV：カメラ・画像を扱う
import mediapipe as mp               # MediaPipe：顔の点と表情を出す AI
import numpy as np                   # 数字の計算（顔を覚えるモードで使う）
from mediapipe.tasks.python import BaseOptions, vision


size_value = 0.07
names = [
    "eyeBlinkLeft",
    "eyeBlinkRight",
    "browInnerUp",
    "eyeWideLeft",
    "eyeWideRight",
    "jawOpen",
    "mouthPucker",
    "browDownLeft",
    "browDownRight",
    "mouthSmileLeft",
    "mouthSmileRight"
]

# 顔の AI のモデル（学習済みの中身）。このファイルと同じ場所の models フォルダにある
MODEL = Path(__file__).resolve().parent / "models" / "face_landmarker.task"


# 表情を判定する関数
def expression(scores):

    smile_bool = min(scores.get("mouthSmileLeft", 0), scores.get("mouthSmileRight", 0)) >= 0.2
    
    jawOpen_bool = scores.get("jawOpen", 0) >= 0.3
    
    wink = abs(scores.get("eyeBlinkLeft", 0) - scores.get("eyeBlinkRight", 0)) >= 0.15
    
    eyes_closed = min(scores.get("eyeBlinkLeft", 0), scores.get("eyeBlinkRight", 0)) >= 0.5
    
    browInnerUp = scores.get("browInnerUp", 0) >= 0.3
    
    kiss = scores.get("mouthPucker", 0) >= 0.9

    frown = min(scores.get("browDownLeft", 0), scores.get("browDownRight", 0)) > 0.01

    #smile
    if smile_bool and not jawOpen_bool:
        return "smile"

    #wink
    if wink:
        return "wink"
    
    #eyes_closed
    if eyes_closed:
        return "eyes_closed"
    
    #surprised
    if jawOpen_bool and browInnerUp:
        return "surprised"
    
    #kiss
    if kiss:
        return "kiss"
    
    #frown
    if frown:
        return "frown"
    
    else:
        return ""

    


# -------------------------------------------------------------------
# 出来事を送るタイミングを管理する係
#   ・同じ表情が 0.5秒続いたら、1回だけ送る（連打しない）
#   ・覚えた顔が3回続けて見つかったら、「おかえり（returning）」を送る
# -------------------------------------------------------------------
class CameraEvents:
    def __init__(self, send):
        self.send = send              # 送るための関数（main の中の send）を覚えておく
        self.last_face = None         # 最後に顔が見えた時刻
        self.candidate = ""           # 今続いている表情（"smile" など）
        self.started = 0.0            # その表情が始まった時刻
        self.triggered = False        # その表情を、もう送ったか
        self.visit_reacted = False    # 「おかえり」を、もう送ったか
        self.matches = []             # 覚えた顔と一致した番号の履歴（顔を覚えるモード用）

    # 映像1枚ごとに呼ばれる
    #   faces：見つかった顔の数 / label：今の表情 / now：今の時刻
    def update(self, faces, label, now):
        if faces:
            self.last_face = now      # 顔が見えている → 最後に見えた時刻を更新
        elif self.last_face is not None and now - self.last_face >= 4:
            # 顔が4秒以上見えない → 人が帰ったとみなして、「おかえり」の記録をリセット
            self.visit_reacted = False
            self.matches.clear()
        if label != self.candidate:
            # 表情が変わった → 新しい表情として、時間を数え直す
            self.candidate = label
            self.started = now
            self.triggered = False
        if label and not self.triggered and now - self.started >= 0.5:
            # 表情があって、まだ送っていなくて、0.5秒続いた → 1回だけ送る
            self.send(label)
            self.triggered = True

    # 顔を覚えるモードで、覚えた顔と一致したか知らせてもらう
    #   index：一致した人の番号（一致しなければ None）
    def visit(self, index):
        if self.visit_reacted:
            return                    # もう「おかえり」を送った人なので何もしない
        if index is None or (self.matches and index != self.matches[-1]):
            self.matches.clear()      # 一致しなかった／別の人になった → 数え直し
        if index is None:
            return
        self.matches.append(index)
        if len(self.matches) >= 3:
            # 同じ人と3回続けて一致した（見間違いではない）→「おかえり」を送る
            self.visit_reacted = True
            self.send("returning")



def main():
    # ---- 起動するときの指定を読む ----
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=0)       # カメラの番号（何も書かなければ 0）
    # dshow: built-in USB cameras. msmf: Windows 11 virtual cameras such as Camo (iPhone).
    # カメラの開き方：dshow（内蔵カメラ向け）/ msmf（Camo などの仮想カメラ向け）
    parser.add_argument("--backend", choices=["dshow", "msmf"], default="dshow")
    parser.add_argument("--memory", action="store_true")       # 書けば、顔を覚えるモード
    parser.add_argument("--forget", action="store_true")       # 書けば、覚えた顔を消して終わる
    args = parser.parse_args()

    # ---- 覚えた顔を消すだけのとき ----
    if args.forget:
        from visitor_memory import DB
        DB.unlink(missing_ok=True)                    # 覚えた顔のファイルを消す
        DB.with_suffix(".tmp").unlink(missing_ok=True)
        print("Visitor memory cleared.")
        return
    # ---- 顔を覚えるモードの準備（使うときだけ） ----
    memory = None
    if args.memory:
        from visitor_memory import VisitorMemory
        memory = VisitorMemory()

    # ---- 顔の AI の設定 ----
    options = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL)),
        # VIDEO：動画として、前の1枚とのつながりも使って安定させる
        # output_face_blendshapes=True：表情の数値（52種類）も出してもらう
        # 
        running_mode=vision.RunningMode.VIDEO, num_faces=4, output_face_blendshapes=True,
    )

    # ---- カメラを開く ----
    backend = cv2.CAP_MSMF if args.backend == "msmf" else cv2.CAP_DSHOW
    cap = cv2.VideoCapture(args.camera, backend)
    if not cap.isOpened():
        # 指定の方式で開けなかったら、OpenCV におまかせの方式でもう一度
        cap.release()
        cap = cv2.VideoCapture(args.camera)
    try:
        if args.backend == "dshow":
            # Asking a virtual camera for a size it lacks can stall it, so only DSHOW gets this hint.
            # 内蔵カメラには「640×480 でちょうだい」と頼む（小さいほうが速い）
            # 仮想カメラに頼むと止まることがあるので、msmf のときは頼まない
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open camera index {args.camera}")

        # 顔の AI（detector）と、送る道具（udp）を用意する。with を抜けると自動で閉じる
        with closing(vision.FaceLandmarker.create_from_options(options)) as detector, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:

            # 出来事を reciever（5007番）に送る関数
            #   例 {"type": "face", "action": "smile"}
            def send(label):
                udp.sendto(json.dumps({"type": "face", "expression": label}).encode("ascii"), ("127.0.0.1", 5007))
                print(f"Camera event: {label}", flush=True)

            # 顔の位置を reciever（5007番）に送る関数（0.1秒に1回呼ぶ予定。print はしない）
            #   faces：顔の数 / x, y：顔の位置（0〜1）
            def send_position(x, y, visitors, faces):
                udp.sendto(json.dumps({"type": "face_pos", "x": x, "y": y, "visitors": visitors, "faces": faces}).encode("ascii"), ("127.0.0.1", 5007))

            def write_position(index, biggest_index, size):
                h, w = frame.shape[:2]
                x = result.face_landmarks[index][454].x
                y = result.face_landmarks[index][454].y

                px = int(x * w)
                py = int(y * h)

                if index == biggest_index:
                    bgr = (0, 0, 255) #red
                elif size >= size_value:
                    bgr = (50, 235, 80) #green
                else:
                    bgr = (160, 160, 160)

                lines = [
                    f'x:{round(x, 2)}',
                    f'y:{round(y, 2)}',
                    f'size:{round(size, 3)}'
                ]

                for i, line in enumerate(lines):
                    cv2.putText(frame, line, (px, py + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, bgr, 2)

            events = CameraEvents(send)       # 送るタイミングを管理する係
            message = ""                      # 画面に一時的に出すメッセージ（顔を覚えたときなど）
            until = 0.0                       # そのメッセージを、いつまで出すか
            timestamp = 0                     # AI に渡す時刻（ミリ秒）
            next_feature_at = 0.0             # 次に「顔を覚える処理」をする時刻
            next_position_at = 0.0
            enrollment_samples = []           # 覚えるための、顔の特徴の見本（直近3つ）
            biggest_index = None

            # ---- ここから、映像1枚ごとのくり返し ----
            while True:
                ok, frame = cap.read()        # カメラから1枚読む
                if not ok:
                    raise RuntimeError("Camera frame unavailable. Check the connection and camera permissions.")
                height, width = frame.shape[:2]
                if width > 640:
                    # Larger frames (e.g. 1280x720 from Camo) only slow detection on low-spec PCs.
                    # 横幅が 640 より大きい映像（iPhone は 1280）は、640 に縮めて速くする
                    frame = cv2.resize(frame, (640, round(height * 640 / width)), interpolation=cv2.INTER_AREA)
                
                now = time.monotonic() #画像を読み込むたびにその時刻を入れる

                # AI には、毎回少しずつ増える時刻を渡す決まりがある（同じ時刻を2回渡すとエラー）
                timestamp = max(timestamp + 1, int(now * 1000))
                # OpenCV の色の並び（青緑赤）を、AI が使う並び（赤緑青）に変えて渡す
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                result = detector.detect_for_video(image, timestamp)   # AI で顔を探す

                # result.face_landmarks  ：見つかった顔のリスト（1つの顔 ＝ 478個の点）
                #   result.face_landmarks[0][1].x → 1人目の顔の、1番の点（鼻の先）の左右の位置
                # result.face_blendshapes：見つかった顔ごとの、表情の数値（52種類）
                faces = len(result.face_landmarks)                      # 見つかった顔の数

                #一番大きい顔を探して、0.1秒に1回 send_position で送る
                biggest_index = None
                biggest_size = 0
                visitors = 0
                
                for i in range(faces):
                    face = result.face_landmarks[i]
                    size = face[263].x - face[33].x
                    if size < size_value:
                        continue
                    visitors += 1

                    if size > biggest_size:
                        biggest_index = i
                        biggest_size = size

                if now >= next_position_at:
                    next_position_at = now + 0.1

                    if biggest_index is None:
                        send_position(0.5, 0.5, 0, 0)

                    else:
                        x = round(result.face_landmarks[biggest_index][1].x, 3)
                        y = round(result.face_landmarks[biggest_index][1].y, 3)
                        send_position(x, y, visitors, faces)


                    
                # 一番近い顔の表情の数値を辞書にする
                scores = ({b.category_name: b.score for b in result.face_blendshapes[biggest_index]}
                          if biggest_index is not None and result.face_blendshapes else {})
                label = expression(scores)        # "smile" / "mouth_open" / ""
                events.update(visitors, label, now)  # 0.5秒続いたら送る

                # ---- 顔を覚えるモードの処理 ----
                if faces != 1:
                    # 顔が1つでないときは、覚える見本を捨てる
                    enrollment_samples.clear()
                    events.visit(None)
                if memory and faces == 1 and now >= next_feature_at:
                    next_feature_at = now + 0.30          # 0.3秒に1回だけやる（重い処理なので）
                    vector = memory.feature(frame, result.face_landmarks[0])   # 顔の特徴を数字の並びにする
                    if vector is None:
                        enrollment_samples.clear()
                        events.visit(None)
                    else:
                        # 前の見本と似ていなければ（別の人・ぶれた）、見本を最初から集め直す
                        if enrollment_samples and np.dot(vector, enrollment_samples[-1]) < 0.62:
                            enrollment_samples.clear()
                        enrollment_samples = (enrollment_samples + [vector])[-3:]   # 直近3つだけ残す
                        events.visit(memory.match(vector))       # 覚えた顔と一致するか調べて知らせる

                # ---- カメラの窓に、文字を書いて表示する ----
                status_expression = "expression:" + label
                status_visitors = "visitors:" + str(visitors)
                
                mode = "Q: quit" if not memory else "Q: quit | R: remember with consent"
                status_list = [
                    status_expression, 
                    status_visitors, 
                    mode, 
                    message if now < until else ""
                ]
                for i, text in enumerate(status_list):
                    cv2.putText(frame, text, (12, 28 + i * 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (50, 235, 80), 2)

                for i, name in enumerate(names):
                    cv2.putText(frame, f"{name}: {scores.get(name, 0):.2f}", (12, 28 + len(status_list) * 26 + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 2)

                for i in range(faces):
                    face = result.face_landmarks[i]
                    size = face[263].x - face[33].x

                    write_position(i, biggest_index, size)

                if biggest_index is not None:
                    h, w = frame.shape[:2]
                    for point in result.face_landmarks[biggest_index]:
                        px = int(point.x * w)
                        py = int(point.y * h)
                        cv2.circle(frame, (px, py), 1, (0, 255, 0), -1)
                
                cv2.imshow("Kotoha camera", frame)

                # ---- キーボード ----
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break                                 # Q：終わる
                if key == ord("r") and memory:
                    # R：今映っている人の顔を覚える（本人の同意を得てから押す）
                    if faces == 1 and len(enrollment_samples) == 3:
                        average = np.mean(enrollment_samples, axis=0)        # 見本3つの平均
                        message = memory.remember(average / np.linalg.norm(average))
                        events.visit_reacted = True
                    else:
                        message = "Hold still with one face close to camera"
                    until = now + 4                       # メッセージを4秒間表示
    finally:
        # 何があっても（Q で終わっても、エラーでも）、最後にカメラと窓を閉じる
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
