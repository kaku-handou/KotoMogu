#コトハの耳。マイクで声を聞いて、OpenAI で文字にして、brain と llm.py に送る
#  マイク → 0.3秒ずつ「人の声？」（PC の中で判定、無料）→ 話し終わったら文字に（OpenAI、有料）
#        → 5007（brain）と 5008（llm.py）に {"type":"speech","text":..,"lang":..}
#  声が続いている間は、0.3秒ごとに {"type":"hearing"} を 5007 に送る（コトハが聞くポーズをする）
#  コトハが鳴いている間は聞かない（Unity の VoicePlayer.cs が 5009 に知らせてくる）
#起動：python -m perception.voice（Ctrl+C で終了）
import io
import json
import socket
import time
import wave

import numpy as np
import sounddevice as sd
import webrtcvad
from openai import OpenAI, OpenAIError

from perception.link import BRAIN, LLM, send

RATE = 16000          #1秒を何コマに分けて録るか
CHUNK_SECONDS = 0.3   #何秒ずつ「人の声？」を調べるか
CHUNK = int(RATE * CHUNK_SECONDS) #1回に読むコマ数（4800）
START_CHUNKS = 2      #声が何回続いたら「話し始めた」とするか
SILENCE_SECONDS = 0.9 #何秒黙ったら「話し終わった」とするか
MAX_SECONDS = 10      #長すぎる話はここで区切る
PREROLL_CHUNKS = 3    #話し始める少し前（0.9秒）も入れる。言葉の頭が切れないように

#---- コトハが鳴いている間は、耳を休ませる ----
CRYING_PORT = 5009  #Unity から {"type":"crying","until":鳴き終わる時刻} が届く
CRYING_REST = 0.5   #鳴き終わってからも、この秒数は聞かない（部屋のひびき・スピーカーとマイクの遅れの分）
CRYING_MAX = 15     #これより長くは休まない（おかしな時刻が届いても、耳がふさがったままにならないように）

#---- 人の声かどうかの基準 ----
VAD_MODE = 2               #0〜3。大きいほど、声以外をきびしく捨てる
VAD_FRAME = int(RATE * 0.03) #0.03秒ずつ調べる（webrtcvad の決まり）
MIN_LOUDNESS = 0.0025      #これより静かな音は声とみなさない（一番大きい音を 1 とする）
VOICE_RATIO = 0.40         #0.3秒のうち、声が何割以上あれば「声」とするか
MIN_VOICED_SECONDS = 0.21  #録音全体で、声がこれより短ければ OpenAI に送らない

#---- 文字にする AI への説明 ----
MODEL = "gpt-transcribe"
WAIT_SECONDS = 8.0 #AI の答えをこれ以上は待たない。待つ間は声を聞けないので、ネットが切れたら早くあきらめる（ふだんは 0.5〜3秒で返る）
KEYWORDS = [ #聞き取ってほしい、特別なことば
    "コトハ", "Kotoha", "未来ペット",
    "バイバイ", "またね", "さようなら", "bye bye", #食べる合図。短い一言だけだと、教えておかないと空の答えがよく返ってくる
]
#話されそうな言語。これも伝えると、短い一言を聞き逃しにくい（ミャンマー語 "my" を入れると AI がエラーを返すので、入れない）
LANGUAGES = ["ja", "en", "zh", "fr", "tr", "ko", "vi"]
PROMPT = (
    "This recording is from a multilingual interactive virtual pet exhibition at a Japanese school. "
    "Visitors may speak Japanese, Mandarin Chinese, English, French, Turkish, Korean, Vietnamese, "
    "or Burmese (Myanmar language). "
    "The virtual pet is named Kotoha (コトハ). "
    "Visitors may say greetings and short requests. "
    "The environment may contain background conversations, music, and exhibition narration."
)


#コトハが鳴いているかを知る係
class Crying:
    def __init__(self):
        self.until = 0.0 #この時刻まで鳴いている
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind(("127.0.0.1", CRYING_PORT))
        except OSError as error: #ほかのプログラムが使っている。鳴き声も聞いてしまうが、耳は止めない
            print(f"番号 {CRYING_PORT} が使えません。コトハの鳴き声も聞いてしまいます:", error)
            self.sock.close()
            self.sock = None
            return
        self.sock.setblocking(False)

    def now(self, now): #今読んだ 0.3秒の音に、コトハの鳴き声が入っているかもしれないか
        while self.sock is not None:
            try:
                data, _ = self.sock.recvfrom(1024)
            except OSError: #もう届いていない
                break
            try:
                until = float(json.loads(data.decode("utf-8"))["until"])
            except (ValueError, KeyError, TypeError): #読めないデータは捨てる
                continue
            if until - now < CRYING_MAX:
                self.until = max(self.until, until)
        return now < self.until + CRYING_REST + CHUNK_SECONDS


#音の大きさ（0〜1）
def loudness(audio):
    return float(np.sqrt(np.mean((audio / 32768.0) ** 2)))


#0.03秒ずつ調べて、声だったかどうかを並べる（例：[False, True, True, ...]）
def voiced_frames(audio):
    vad = webrtcvad.Vad(VAD_MODE) #前の音の影響を受けないように、毎回新しくする
    data = audio.tobytes()
    size = VAD_FRAME * 2 #1コマ = 2バイト
    return [vad.is_speech(data[i:i + size], RATE) for i in range(0, len(data) - size + 1, size)]


#0.3秒の音が、人の声かどうか
def is_voice(chunk):
    frames = voiced_frames(chunk)
    return sum(frames) / len(frames) >= VOICE_RATIO and loudness(chunk) >= MIN_LOUDNESS


#録った音（数字の列）を WAV にする。ファイルのかわりにメモリの中に書く
def to_wav(audio):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(audio.tobytes())
    return buffer.getvalue()


#OpenAI で文字にする。（文字, 言語）を返す
def transcribe(client, audio):
    result = client.audio.transcriptions.create(
        model=MODEL,
        file=("visitor.wav", to_wav(audio)),
        prompt=PROMPT,
        extra_body={"keywords": KEYWORDS, "languages": LANGUAGES},
    )
    text = (getattr(result, "text", "") or "").strip()

    lang = ""
    languages = getattr(result, "languages", None) #例 [{"code": "ja"}]
    if languages:
        first = languages[0]
        lang = (first.get("code") if isinstance(first, dict) else getattr(first, "code", "")) or ""
    return text, lang


#話し終わった声をまとめて文字にして送る
def recognize(client, chunks):
    audio = np.concatenate(chunks)
    if loudness(audio) < MIN_LOUDNESS or sum(voiced_frames(audio)) * 0.03 < MIN_VOICED_SECONDS:
        print("  声が短すぎるので送りません")
        return

    print(f"認識中...（{len(audio) / RATE:.1f}秒）")
    try:
        text, lang = transcribe(client, audio)
    except OpenAIError as error: #ネットが切れた・時間切れなど。この一言はあきらめて、次を聞く
        print("  OpenAI のエラー:", type(error).__name__, str(error)[:200])
        return

    if text == "":
        print("  文字なし")
        return
    print(f"  文字: {text}（{lang}）")
    message = {"type": "speech", "text": text, "lang": lang}
    send(message, BRAIN)
    send(message, LLM)


#ずっと聞く
def listen(stream, client, crying):
    before = []      #話し始める前の音（少しだけ取っておく）
    sentence = []    #話している間の音
    speaking = False #今だれかが話しているか
    voice_count = 0  #声が何回続いたか
    silence = 0.0    #何秒黙っているか

    print("聞いています（Ctrl+C で終了）")
    while True:
        chunk, overflowed = stream.read(CHUNK) #0.3秒分たまるまで待つ

        if crying.now(time.time()): #コトハが鳴いている。この音は捨てる
            if speaking: #だれかが話している途中だった。鳴く前までの声を文字にする
                recognize(client, sentence)
            speaking = False
            before = []
            voice_count = 0
            continue

        voice = is_voice(chunk)

        if not speaking:
            before = (before + [chunk])[-PREROLL_CHUNKS:]
            voice_count = voice_count + 1 if voice else 0
            if voice_count >= START_CHUNKS:
                print("声を見つけた、録音中...")
                speaking = True
                sentence = list(before) #少し前から録り始めたことにする
                silence = 0.0
                send({"type": "hearing"}, BRAIN) #だれかが話し始めた。コトハが首をかしげて聞く（文字になるまでの間をうめる）
            continue

        #話している最中
        sentence.append(chunk)
        silence = 0.0 if voice else silence + CHUNK_SECONDS
        if voice:
            send({"type": "hearing"}, BRAIN) #まだ話している
        too_long = len(sentence) * CHUNK_SECONDS >= MAX_SECONDS

        if silence >= SILENCE_SECONDS or too_long:
            recognize(client, sentence)
            speaking = False
            before = []
            voice_count = 0
            #認識を待っている間にたまった古い音は捨てる
            if stream.read_available > 0:
                stream.read(stream.read_available)


def main():
    try:
        client = OpenAI(timeout=WAIT_SECONDS, max_retries=0) #やり直すと待ちが 2倍になるので、やり直さない
    except OpenAIError:
        raise SystemExit("OPENAI_API_KEY がありません。setx で入れて、PowerShell を開き直してください")

    crying = Crying()
    while True:
        try:
            with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as stream:
                listen(stream, client, crying)
        except KeyboardInterrupt:
            print("おわり")
            break
        except sd.PortAudioError as error: #マイクが抜けた・見つからない
            print("マイクが使えません。3秒後にもう一度:", error)
            time.sleep(3)
            sd._terminate() #マイクの一覧を読み直す
            sd._initialize()


if __name__ == "__main__":
    main()
