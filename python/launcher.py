"""
KOTOHA の起こす係。全部を起動して、どれかが止まったら起動し直す。

  起動：KotoMogu フォルダの「KOTOHA起動.bat」をダブルクリック
        （または python フォルダで  .venv\\Scripts\\python.exe -m launcher）
  終わり：この黒い窓を閉じる（または Ctrl+C）。起動したものは全部いっしょに止まる

やること：
  1. 番号の口（ポート）が空いているか調べる。前に起動したものが残っていたら、何もしないで終わる
  2. Camo Studio を起動する（最初に 1回）
  3. PROGRAMS を上から順に起動する。目（eyes）は、Camo が見えるまで少し待ってから起動する
     （先に起動すると内蔵カメラを使い始めて、そのあと Camo に変わらないため）
  4. どれかが止まったら、少し待って起動し直す。すぐ止まるのをくり返すときは、待つ時間をのばす（あきらめない）
  5. brain のサーバーが返事をしたら、サブモニターを Chrome の全画面で開く（1回だけ）

表示は全部この窓に [brain] のように並び、プログラムごとに時刻つきで python/logs/ にも残る。
"""

import ctypes
import datetime
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parent
LOG_DIR = PYTHON_DIR / "logs"

# --- Unity のビルドした exe。見つからなければ飛ばす（PC ごとに場所がちがえば書き換える） ---
# 2026-12-25 から新しいコトハ（new2 は、新しい動き 12種類つき）。戻し方は CLAUDE.md の「新しいコトハ」の章
UNITY_EXE = r"C:\kotoha exe new2\Kotomogu.exe"

# --- 起動するもの（上から順に）。2台の PC に分けるときは、その PC で動かさない行の頭に # を付ける ---
PROGRAMS = [
    ("llm", [sys.executable, "-m", "brain.llm"]),
    ("brain", [sys.executable, "-m", "brain.brain"]),
    ("eyes", [sys.executable, "-m", "perception.eyes"]),
    ("voice", [sys.executable, "-m", "perception.voice"]),
    ("leap", [sys.executable, "-m", "perception.leap_sensor"]),
    ("unity", [UNITY_EXE]),
]
START_GAP = 1.5      # 1つ起動したら、次まで何秒あけるか

# --- 止まったときの待ち時間（秒）。すぐ止まるのが続くと 3 → 6 → 12 → 24 → 30 とのばす ---
FIRST_WAIT = 3
MAX_WAIT = 30
LONG_RUN = 30        # これより長く動いてから止まったら、待ち時間を 3秒に戻す

# --- Camo（iPhone のカメラ） ---
USE_CAMO = True      # iPhone を使わない PC では False
CAMO_APP = r"shell:AppsFolder\ReincubateLtd.CamoStudio_9bq3v28c93p4r!App"   # Microsoft Store の Camo Studio
CAMO_WAIT = 20       # 目を起動する前に、Camo のカメラが見えるまで最大何秒待つか

# --- サブモニター（縦のモニターに Chrome の全画面で出す） ---
USE_CHROME = True
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME_POSITION = "-1080,-840"    # 縦のモニターの左上（会場でモニターの並びが変わったら直す）
MONITOR_URL = "http://localhost:8000/monitor/"
STATE_URL = "http://127.0.0.1:8000/state"
MONITOR_WAIT = 60    # brain のサーバーが返事をするまで最大何秒待つか

# --- 使う番号の口。どれかがもう使われていたら、前に起動したものが残っている ---
PORTS = [
    ("udp", 5005, "Unity"),
    ("udp", 5006, "brain"),
    ("udp", 5007, "brain"),
    ("udp", 5008, "llm"),
    ("udp", 5009, "耳"),
    ("tcp", 8000, "brain のサーバー"),
    ("tcp", 8001, "Leap"),
]

ENV = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")   # 子の表示を日本語のまま、すぐ届くように
stopping = threading.Event()
today = datetime.date.today().isoformat()


# ---- 表示と記録 ----
# 表示は「表示係」の 1本の道でだけ窓に出す。窓が止まっても（文字を選んだときなど）、
# プログラムのほうは止まらないようにするため
lines = queue.Queue()


def printer():
    while True:
        print(lines.get(), flush=True)


class Log:
    """1つのプログラムの記録。python/logs/名前_日付.log に時刻つきで足していく"""

    def __init__(self, name):
        self.name = name
        self.file = open(LOG_DIR / f"{name}_{today}.log", "a", encoding="utf-8")

    def write(self, text):
        now = datetime.datetime.now().strftime("%H:%M:%S")
        try:
            self.file.write(f"{now} {text}\n")
            self.file.flush()
        except OSError:
            pass   # 記録が書けなくても、コトハは止めない
        lines.put(f"{now} [{self.name:<5}] {text}")


launcher_log = None


def say(text):
    launcher_log.write(text)


# ---- この係が終わったら、起動したものを全部いっしょに終わらせる ----
# Windows の「ジョブ」という入れ物にこの係を入れる。あとから起動したものも同じ入れ物に入り、
# この係が終わる（窓を閉じる・Ctrl+C・エラー）と、入れ物ごと全部終わる。Unity や Chrome も止まる
def stop_all_when_i_stop():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_ulonglong * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]

    job = k32.CreateJobObjectW(None, None)
    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000   # 入れ物を閉じたら、中のものを全部終わらせる
    ok = job and k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) \
        and k32.AssignProcessToJobObject(job, k32.GetCurrentProcess())
    if not ok:
        say("（注意）窓を閉じても、起動したものが残るかもしれません。残ったらタスクマネージャーで閉じてください")
    return job


# 窓の文字をマウスで選ぶと、Windows は窓への表示を止めてしまう。うっかり選んでも止まらないよう、選べなくする
def no_select_in_window():
    k32 = ctypes.windll.kernel32
    handle = k32.GetStdHandle(-10)   # 入力
    mode = wintypes.DWORD()
    if k32.GetConsoleMode(handle, ctypes.byref(mode)):
        k32.SetConsoleMode(handle, (mode.value & ~0x0040) | 0x0080)   # 選ぶ機能を切る


# ---- 起動前の確かめ ----
def busy_ports():
    busy = []
    for kind, port, owner in PORTS:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM if kind == "udp" else socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            busy.append(f"{port}（{owner}）")
        finally:
            s.close()
    return busy


def start_camo():
    try:
        os.startfile(CAMO_APP)
        say("Camo Studio を起動しました")
    except OSError as error:
        say(f"Camo Studio を起動できません：{error}")


def wait_for_camo(since):
    from perception.camera import list_cameras
    while True:
        try:
            if any("camo" in name.lower() for name in list_cameras()):
                say("Camo のカメラが見えました")
                return
        except Exception:
            pass
        if time.monotonic() - since > CAMO_WAIT:
            say("（注意）Camo のカメラが見えません。iPhone と Camo Studio を確かめてください。このままだと内蔵カメラを使います")
            return
        time.sleep(1)


def open_monitor():
    for _ in range(MONITOR_WAIT):
        try:
            urllib.request.urlopen(STATE_URL, timeout=1)
            break
        except OSError:
            time.sleep(1)
    else:
        say("（注意）brain のサーバーが返事をしません。サブモニターは開きますが、つながるまで SIGNAL LOST です")
    if not Path(CHROME).exists():
        say(f"Chrome が見つかりません：{CHROME}")
        return
    profile = Path(os.environ.get("TEMP", str(PYTHON_DIR))) / "kotoha-monitor"   # 分けないと、開いている Chrome に吸いこまれる
    subprocess.Popen([CHROME, f"--user-data-dir={profile}", f"--window-position={CHROME_POSITION}",
                      "--kiosk", "--no-first-run", "--autoplay-policy=no-user-gesture-required",   # だれもさわっていなくても、音を鳴らせるようにする
                      f"{MONITOR_URL}?v={int(time.time())}"],   # 毎回ちがう住所にして、Chrome が覚えている古いページを使わせない
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    say("サブモニターを開きました（終わりは Alt+F4、またはこの窓を閉じる）")


# ---- 1つのプログラムの見張り番 ----
class Keeper(threading.Thread):
    def __init__(self, name, command):
        super().__init__(daemon=True)
        self.label = name
        self.command = command
        self.log = Log(name)
        self.process = None
        self.restarts = 0
        self.quick = 0     # すぐ止まったのが何回続いているか

    def run(self):
        while not stopping.is_set():
            started = time.monotonic()
            code = None
            try:
                cwd = Path(self.command[0]).parent if self.label == "unity" else PYTHON_DIR
                self.process = subprocess.Popen(
                    self.command, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1)
                say(f"{self.label} を起動しました")
                for line in self.process.stdout:
                    self.log.write(line.rstrip())
                code = self.process.wait()
            except Exception as error:   # 起動できない・読めない。見張りは続ける
                say(f"{self.label} を動かせません：{type(error).__name__} {error}")

            if stopping.is_set():
                break
            self.quick = self.quick + 1 if time.monotonic() - started < LONG_RUN else 0
            wait = min(FIRST_WAIT * 2 ** max(self.quick - 1, 0), MAX_WAIT)
            self.restarts += 1
            say(f"★ {self.label} が止まりました（終わりの番号 {code}、起動してから {self.restarts} 回目）。{wait}秒後に起動し直します")
            stopping.wait(wait)

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()


def main():
    global launcher_log
    LOG_DIR.mkdir(exist_ok=True)
    threading.Thread(target=printer, daemon=True).start()
    launcher_log = Log("起こす係")
    no_select_in_window()

    say("KOTOHA の起こす係を始めます。終わるときは、この窓を閉じる（または Ctrl+C）")
    busy = busy_ports()
    if busy:
        say("番号の口がもう使われています：" + "、".join(busy))
        say("前に起動したもの（黒い窓・Unity・Unity エディタの Play）を全部閉じてから、もう一度起動してください")
        time.sleep(0.5)
        return
    stop_all_when_i_stop()   # この係が終わると（どんな終わり方でも）、入れ物ごと残りも全部終わる

    camo_since = time.monotonic()
    if USE_CAMO:
        start_camo()

    keepers = []
    for name, command in PROGRAMS:
        if name == "unity" and not Path(command[0]).exists():
            say(f"Unity の exe が見つからないので飛ばします：{command[0]}")
            continue
        if name == "eyes" and USE_CAMO:
            wait_for_camo(camo_since)
        keeper = Keeper(name, command)
        keeper.start()
        keepers.append(keeper)
        time.sleep(START_GAP)

    if USE_CHROME:
        threading.Thread(target=open_monitor, daemon=True).start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stopping.set()
        say("全部止めます")
        for keeper in keepers:
            keeper.stop()
        time.sleep(1)   # 最後の表示が窓に出るまで待つ


if __name__ == "__main__":
    main()
