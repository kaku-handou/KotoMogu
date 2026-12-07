"""Download the OpenCV Zoo SFace model for optional local visitor memory."""
from pathlib import Path
import urllib.request

URL = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
       "face_recognition_sface/face_recognition_sface_2021dec.onnx")
MODEL = Path(__file__).resolve().parent / "models" / "sface.onnx"


def main():
    if MODEL.exists() and MODEL.stat().st_size > 30_000_000:
        return
    temporary = MODEL.with_suffix(".tmp")
    try:
        with urllib.request.urlopen(URL, timeout=45) as source, temporary.open("wb") as target:
            from shutil import copyfileobj
            copyfileobj(source, target)
        if not 30_000_000 <= temporary.stat().st_size <= 50_000_000:
            raise ValueError("Incomplete SFace model download")
        temporary.replace(MODEL)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
