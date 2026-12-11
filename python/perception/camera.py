import cv2
from pygrabber.dshow_graph import FilterGraph

use_camera = "HP"

def find_port(name):
    camera_list = FilterGraph().get_input_devices()
    for i, camera in enumerate(camera_list):
        if name in camera.lower():
            return i

    raise RuntimeError(f"camera.py: カメラが見つかりません。現在認識されているカメラリスト一覧{camera_list}/ indexを取得しようとしたカメラ{name}")


class Camera:
    def __init__(self, index, width=1280, height=720):
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

        if not self.cap.isOpened():
            raise RuntimeError(f"カメラ {index} 番を開けません")


    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None
        return frame

    def release(self):
        self.cap.release()


if __name__ == "__main__":
    index = find_port(use_camera.lower())
    camera = Camera(index)

    while True:
        frame = camera.read()
        if frame is None:
            print("映像が読めません")
            break

        cv2.imshow("camera", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    camera.release()
    cv2.destroyAllWindows()