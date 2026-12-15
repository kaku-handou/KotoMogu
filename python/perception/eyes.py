#コトハの目。カメラを 1回だけ開いて、同じ映像を顔（face.py）と手（hand.py）に渡す
#起動：python -m perception.eyes（確認用の窓で q を押すと終了）
import time
from concurrent.futures import ThreadPoolExecutor

import cv2

from perception.camera import Camera
from perception.face import Face
from perception.hand import Hand

WINDOW = "KOTOHA eyes"


def main():
    camera = Camera()
    parts = [Face(), Hand()]
    timestamp = 0

    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL) #マウスで大きさを変えられる窓にする
    cv2.resizeWindow(WINDOW, 960, 540)

    with ThreadPoolExecutor(len(parts)) as pool: #顔と手を同時に見るため
        while True:
            frame = camera.read()
            if frame is None:
                if cv2.waitKey(100) & 0xFF == ord("q"):
                    break
                continue

            now = time.monotonic()
            timestamp = max(timestamp + 1, int(now * 1000)) #AI には、毎回必ず増える時刻を渡す決まり

            jobs = [pool.submit(part.look, frame, timestamp, now) for part in parts]
            for job in jobs:
                job.result() #2つとも終わるまで待つ。中でエラーが起きていたら、ここで出る

            for part in parts: #見終わってから描く（描いたものを AI に見せないため）
                part.draw(frame)
            cv2.imshow(WINDOW, frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    for part in parts:
        part.close()
    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
