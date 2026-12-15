#カメラを名前で探して開く。映像が止まったら、自動でつなぎ直す
#確認：python -m perception.camera（見えているカメラの名前と映像を出す。q で終了）
import ctypes
import time
import uuid
from ctypes import POINTER, byref, c_uint32, c_void_p

import cv2

#上から順に探して、最初に見つかったものを使う（大文字・小文字は気にしない）
#Camo（iPhone）は、先に Camo Studio を起動しておかないと見つからない
CAMERAS = ["Camo", "HD Webcam", "HP"]

WIDTH, HEIGHT = 1280, 720
RETRY_SECONDS = 2 #つなぎ直しの間隔


#---- カメラの名前の一覧 ----
#OpenCV が CAP_MSMF で使うのと同じ Windows の一覧（Media Foundation）を直接読む。
#ほかの方法（DirectShow）の一覧だと、番号がずれて別のカメラが開くことがある
def _guid(text):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)

SOURCE_TYPE = _guid("c60ac5fe-252a-478f-a0ef-bc8fa5f7cad3")
VIDEO = _guid("8ac3587a-4ae7-42d8-99e0-0a6013eef90f")
FRIENDLY_NAME = _guid("60d0e559-52f8-4fa2-bbce-acdb34a8ec01")

#Windows の部品（COM）が持っている機能を、番号で呼び出す
def _call(obj, number, *args):
    table = ctypes.cast(ctypes.cast(obj, POINTER(c_void_p))[0], POINTER(c_void_p))
    function = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *[c_void_p] * len(args))(table[number])
    return function(obj, *args)

RELEASE, GET_STRING, SET_GUID = 2, 13, 24

def list_cameras():
    free = ctypes.windll.ole32.CoTaskMemFree
    free.argtypes = [c_void_p]
    names = []

    ctypes.windll.mfplat.MFStartup(0x20070, 0)
    attributes = c_void_p()
    devices = POINTER(c_void_p)()
    count = c_uint32()
    ctypes.windll.mfplat.MFCreateAttributes(byref(attributes), 1)
    _call(attributes, SET_GUID, byref(SOURCE_TYPE), byref(VIDEO))
    ctypes.windll.mf.MFEnumDeviceSources(attributes, byref(devices), byref(count))

    for i in range(count.value):
        device = c_void_p(devices[i])
        name, length = c_void_p(), c_uint32()
        found = _call(device, GET_STRING, byref(FRIENDLY_NAME), byref(name), byref(length)) == 0
        names.append(ctypes.wstring_at(name.value) if found else "")
        free(name)
        _call(device, RELEASE)

    free(ctypes.cast(devices, c_void_p))
    _call(attributes, RELEASE)
    ctypes.windll.mfplat.MFShutdown()
    return names


#CAMERAS の順に探す。（番号, 名前）を返す。なければ None
def find_camera(wanted):
    names = list_cameras()
    for want in wanted:
        for index, name in enumerate(names):
            if want.lower() in name.lower():
                return index, name
    return None


class Camera:
    def __init__(self, wanted=CAMERAS):
        self.wanted = wanted
        self.name = ""      #今使っているカメラの名前
        self.cap = None
        self.retry_at = 0.0 #次に開いてみる時刻

    #1枚読む。読めないときは None を返し、RETRY_SECONDS ごとに開き直す
    def read(self):
        if self.cap is None and not self._open():
            return None

        ok, frame = self.cap.read()
        if not ok:
            print(f"(camera) 「{self.name}」の映像が止まりました。つなぎ直します")
            self.release()
            return None
        return frame

    def _open(self):
        now = time.monotonic()
        if now < self.retry_at:
            return False
        self.retry_at = now + RETRY_SECONDS

        found = find_camera(self.wanted)
        if found is None:
            print(f"(camera) カメラが見つかりません。探している名前：{self.wanted} 見えている名前：{list_cameras()}")
            return False

        index, name = found
        cap = cv2.VideoCapture(index, cv2.CAP_MSMF)
        if not cap.isOpened():
            print(f"(camera) 「{name}」を開けません。ほかのアプリが使っていないか見てください")
            cap.release()
            return False

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
        self.cap = cap
        self.name = name
        self.wanted = [name] #つなぎ直すときも同じカメラにする（途中で別のカメラに変わらないように）
        print(f"(camera) 「{name}」を使います")
        return True

    def release(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None


if __name__ == "__main__":
    print("見えているカメラ:", list_cameras())
    camera = Camera()

    while True:
        frame = camera.read()
        if frame is not None:
            cv2.imshow("camera", frame)
        if cv2.waitKey(1 if frame is not None else 100) & 0xFF == ord("q"):
            break

    camera.release()
    cv2.destroyAllWindows()
