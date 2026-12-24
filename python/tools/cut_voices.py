#コトハの声（KotoMogu/voice の元の録音）を、無音の所で短く切って、鳴き声のフォルダに入れる
#  長い声のまま使うと、鳴いている間ずっと耳（voice.py）が休んでしまうため
#起動：python フォルダで  python -m tools.cut_voices 出す先のフォルダ
#  同じ種類（enjoy → happy など）の、前に作った 〇〇_番号.wav は消して作り直す
import re
import sys
import wave
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).resolve().parents[2] / "voice"
KINDS = {"ENJOY": "happy", "SAD": "sad", "IDLE": "idle", "SLEEP": "sleep"} #元の名前 → 鳴き声の種類
LOUDNESS = {"happy": -14, "sad": -14, "idle": -14, "sleep": -24} #そろえる大きさ（dB。0 に近いほど大きい）。寝声は小さめ
PEAK = 0.9          #いちばん大きい所が、これを超えないようにする（音が割れないように）
QUIET = 0.05        #いちばん大きい所の何割より小さければ「無音」とするか
GAP_SECONDS = 0.25  #無音がこれより長く続いたら切る
MAX_SECONDS = 2.6   #これより長い声は、まん中あたりのいちばん静かな所でさらに切る
MIN_SECONDS = 0.2   #これより短い声は使わない
FAINT = 12          #同じ録音のいちばん大きい声より、これだけ（dB）小さい音は使わない（息つぎなど。大きくすると雑音になる）
STEP = 0.01


def read(path): #左右の音をまぜて、1本の数字の列（-1〜1）にする。16ビットの WAV だけ
    with wave.open(str(path)) as w:
        assert w.getsampwidth() == 2, f"{path.name} は 16ビットではありません"
        data = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
        return data.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


def levels(x, rate): #0.01秒ごとの大きさ（0.05秒でならす）
    n = int(rate * STEP)
    power = (x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1)
    return np.sqrt(np.convolve(power, np.ones(5) / 5, "same"))


def split(level, a, b): #長すぎる声を、静かな所で分ける
    if (b - a) * STEP <= MAX_SECONDS:
        return [(a, b)]
    third = (b - a) // 4
    m = a + third + int(np.argmin(level[a + third:b - third]))
    return split(level, a, m) + split(level, m, b)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)))


def pieces(level):
    on = np.flatnonzero(level > level.max() * QUIET)
    if (on[-1] + 1 - on[0]) * STEP <= MAX_SECONDS: #もともと短い声は、前後の無音だけ切る
        return [(on[0], on[-1] + 1)]
    cuts = np.flatnonzero(np.diff(on) * STEP > GAP_SECONDS)
    starts, ends = on[np.r_[0, cuts + 1]], on[np.r_[cuts, len(on) - 1]] + 1
    found = [p for a, b in zip(starts, ends) for p in split(level, a, b)]
    return [(a, b) for a, b in found if (b - a) * STEP >= MIN_SECONDS]


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.wav"):
        if re.fullmatch(rf"({'|'.join(KINDS.values())})_\d+\.wav", old.name):
            old.unlink()

    number = {}
    for path in sorted(SOURCE.glob("KOTOHA_*.wav")):
        name = re.sub(r"\d+$", "", path.stem.split("_", 1)[1])
        if name not in KINDS:
            print(f"{path.name}：使い道が決まっていないので飛ばします")
            continue
        kind = KINDS[name]
        x, rate = read(path)
        clips = []
        for a, b in pieces(levels(x, rate)):
            y = x[max(0, int((a * STEP - 0.03) * rate)):int((b * STEP + 0.06) * rate)].copy()
            fade_in, fade_out = int(rate * 0.015), int(rate * 0.06) #切り口で「プツッ」と鳴らないように
            y[:fade_in] *= np.linspace(0, 1, fade_in)
            y[-fade_out:] *= np.linspace(1, 0, fade_out)
            clips.append((a, y))
        loudest = max(db(y) for _, y in clips)
        clips = [(a, y) for a, y in clips if db(y) > loudest - FAINT]
        #1つの録音は、全部同じだけ大きくする（元の強弱を残す）
        together = np.concatenate([y for _, y in clips])
        gain = min(10 ** ((LOUDNESS[kind] - db(together)) / 20), PEAK / np.abs(together).max())
        for a, y in clips:
            y = y * gain
            number[kind] = number.get(kind, 0) + 1
            file = out / f"{kind}_{number[kind]}.wav"
            with wave.open(str(file), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes((y * 32767).astype("<i2").tobytes())
            print(f"{file.name:14} {len(y) / rate:4.2f}秒  元 {path.name} の {a * STEP:5.2f}秒から  "
                  f"音量 {20 * np.log10(gain):+5.1f}dB → {db(y):5.1f}dB")


if __name__ == "__main__":
    main()
