"""Use one webcam for expressions and optional local visitor memory."""
import argparse
from contextlib import closing
import json
import socket
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

MODEL = Path(__file__).resolve().parent / "models" / "face_landmarker.task"


def expression(scores):
    if min(scores.get("mouthSmileLeft", 0), scores.get("mouthSmileRight", 0)) >= 0.52:
        return "smile"
    if scores.get("jawOpen", 0) >= 0.65:
        return "mouth_open"
    return ""


class CameraEvents:
    def __init__(self, send):
        self.send = send
        self.last_face = None
        self.candidate = ""
        self.started = 0.0
        self.triggered = False
        self.visit_reacted = False
        self.matches = []

    def update(self, faces, label, now):
        if faces:
            self.last_face = now
        elif self.last_face is not None and now - self.last_face >= 4:
            self.visit_reacted = False
            self.matches.clear()
        if label != self.candidate:
            self.candidate = label
            self.started = now
            self.triggered = False
        if label and not self.triggered and now - self.started >= 0.5:
            self.send(label)
            self.triggered = True

    def visit(self, index):
        if self.visit_reacted:
            return
        if index is None or (self.matches and index != self.matches[-1]):
            self.matches.clear()
        if index is None:
            return
        self.matches.append(index)
        if len(self.matches) >= 3:
            self.visit_reacted = True
            self.send("returning")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=0)
    # dshow: built-in USB cameras. msmf: Windows 11 virtual cameras such as Camo (iPhone).
    parser.add_argument("--backend", choices=["dshow", "msmf"], default="dshow")
    parser.add_argument("--memory", action="store_true")
    parser.add_argument("--forget", action="store_true")
    args = parser.parse_args()

    if args.forget:
        from visitor_memory import DB
        DB.unlink(missing_ok=True)
        DB.with_suffix(".tmp").unlink(missing_ok=True)
        print("Visitor memory cleared.")
        return
    memory = None
    if args.memory:
        from visitor_memory import VisitorMemory
        memory = VisitorMemory()

    options = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_faces=2, output_face_blendshapes=True,
    )
    backend = cv2.CAP_MSMF if args.backend == "msmf" else cv2.CAP_DSHOW
    cap = cv2.VideoCapture(args.camera, backend)
    if not cap.isOpened():
        cap.release()
        cap = cv2.VideoCapture(args.camera)
    try:
        if args.backend == "dshow":
            # Asking a virtual camera for a size it lacks can stall it, so only DSHOW gets this hint.
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open camera index {args.camera}")
        with closing(vision.FaceLandmarker.create_from_options(options)) as detector, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            def send(label):
                udp.sendto(json.dumps({"type": "face", "action": label}).encode("ascii"), ("127.0.0.1", 5007))
                print(f"Camera event: {label}", flush=True)

            events = CameraEvents(send)
            message = ""
            until = 0.0
            timestamp = 0
            next_feature_at = 0.0
            enrollment_samples = []
            while True:
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError("Camera frame unavailable. Check the connection and camera permissions.")
                height, width = frame.shape[:2]
                if width > 640:
                    # Larger frames (e.g. 1280x720 from Camo) only slow detection on low-spec PCs.
                    frame = cv2.resize(frame, (640, round(height * 640 / width)), interpolation=cv2.INTER_AREA)
                now = time.monotonic()
                timestamp = max(timestamp + 1, int(now * 1000))
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                result = detector.detect_for_video(image, timestamp)
                faces = len(result.face_landmarks)
                scores = ({b.category_name: b.score for b in result.face_blendshapes[0]}
                          if faces == 1 and result.face_blendshapes else {})
                label = expression(scores)
                events.update(faces, label, now)
                if faces != 1:
                    enrollment_samples.clear()
                    events.visit(None)
                if memory and faces == 1 and now >= next_feature_at:
                    next_feature_at = now + 0.30
                    vector = memory.feature(frame, result.face_landmarks[0])
                    if vector is None:
                        enrollment_samples.clear()
                        events.visit(None)
                    else:
                        if enrollment_samples and np.dot(vector, enrollment_samples[-1]) < 0.62:
                            enrollment_samples.clear()
                        enrollment_samples = (enrollment_samples + [vector])[-3:]
                        events.visit(memory.match(vector))

                status = label or ("One visitor" if faces == 1 else "Show one face at a time")
                mode = "Q: quit" if not memory else "Q: quit | R: remember with consent"
                for i, text in enumerate([status, mode, message if now < until else ""]):
                    cv2.putText(frame, text, (12, 28 + i * 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (50, 235, 80), 2)
                cv2.imshow("Kotoha camera", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("r") and memory:
                    if faces == 1 and len(enrollment_samples) == 3:
                        average = np.mean(enrollment_samples, axis=0)
                        message = memory.remember(average / np.linalg.norm(average))
                        events.visit_reacted = True
                    else:
                        message = "Hold still with one face close to camera"
                    until = now + 4
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
