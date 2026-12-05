"""Opt-in SFace embeddings. No camera frames or names are stored."""
import json
import os
from pathlib import Path
import time

import cv2
import numpy as np

MODEL = Path(__file__).resolve().parent / "models" / "sface.onnx"
DB = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "KotohaExhibit" / "faces.json"
ALIGN = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                  [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float32)
MATCH = 0.56
MIN_MARGIN = 0.07
TTL = 86400
CAPACITY = 30


class VisitorMemory:
    def __init__(self):
        self.recognizer = cv2.FaceRecognizerSF.create(str(MODEL), "")
        self.records = []
        if DB.exists():
            entries = json.loads(DB.read_text(encoding="utf-8"))
            now = time.time()
            for item in entries[-CAPACITY:]:
                if now - item["created"] < TTL:
                    vector = np.asarray(item["embedding"], dtype=np.float32)
                    if vector.shape == (128,) and np.isfinite(vector).all():
                        self.records.append(item)
            if len(self.records) != len(entries):
                self._save()

    def feature(self, image, landmarks):
        h, w = image.shape[:2]
        xy = lambda i: np.array([landmarks[i].x * w, landmarks[i].y * h], dtype=np.float32)
        eyes = sorted([(xy(33) + xy(133)) / 2, (xy(263) + xy(362)) / 2], key=lambda p: p[0])
        mouth = sorted([xy(61), xy(291)], key=lambda p: p[0])
        points = np.array([*eyes, xy(1), *mouth])
        if not np.isfinite(points).all() or np.linalg.norm(eyes[0] - eyes[1]) < 40:
            return None
        matrix, _ = cv2.estimateAffinePartial2D(points, ALIGN, method=cv2.LMEDS)
        if matrix is None:
            return None
        aligned = cv2.warpAffine(image, matrix, (112, 112))
        vector = self.recognizer.feature(aligned).astype(np.float32).reshape(-1)
        norm = np.linalg.norm(vector)
        if not np.isfinite(norm) or norm < 1e-6:
            return None
        return vector / norm

    def match(self, vector):
        now = time.time()
        scores = sorted((float(np.dot(vector, item["embedding"])), index)
                        for index, item in enumerate(self.records)
                        if now - item["created"] < TTL)
        if not scores:
            return None
        best, index = scores[-1]
        if best < MATCH or (len(scores) > 1 and best - scores[-2][0] < MIN_MARGIN):
            return None
        return index

    def remember(self, vector):
        if self.match(vector) is not None:
            return "Already remembered"
        now = time.time()
        self.records = [item for item in self.records if now - item["created"] < TTL]
        self.records = (self.records + [{"created": now, "embedding": vector.tolist()}])[-CAPACITY:]
        self._save()
        return "Remembered for 24 hours"

    def _save(self):
        DB.parent.mkdir(parents=True, exist_ok=True)
        pending = DB.with_suffix(".tmp")
        pending.write_text(json.dumps(self.records), encoding="utf-8")
        pending.replace(DB)
