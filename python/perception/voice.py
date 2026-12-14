#マイクで声を聞いて、VoiceServer で文字にして、brain と llm.py に送る
#  マイク → 0.3秒ずつ /vad（人の声？）→ 話し終わったら /transcribe（文字に）
#        → 5007（brain）と 5008（llm.py）に {"type":"speech","text":..,"lang":..}
#先に VoiceServer を起動しておく（VoiceServer フォルダで server.py --no-dialogue）
import io
import json
import socket
import time
import urllib.error
import urllib.request
import wave

import sounddevice as sd

SERVER = "http://127.0.0.1:8765" #VoiceServer の住所
SEND_TO = [("127.0.0.1", 5007), ("127.0.0.1", 5008)] #brain と llm.py

RATE = 16000          #1秒を何コマに分けて録るか
CHUNK_SECONDS = 0.3   #何秒ずつ /vad に聞くか
CHUNK = int(RATE * CHUNK_SECONDS) #1回に読むコマ数（4800）
START_CHUNKS = 2      #声が何回続いたら「話し始めた」とするか
SILENCE_SECONDS = 0.9 #何秒黙ったら「話し終わった」とするか
MAX_SECONDS = 10      #長すぎる話はここで区切る
PREROLL_CHUNKS = 3    #話し始める少し前（0.9秒）も入れる。言葉の頭が切れないように

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) #送るだけなので bind はいらない


#---- ステップ1：録った音（数字の列）を WAV にする ----
def to_wav(chunks):
    buffer = io.BytesIO() #ファイルのかわりにメモリの中に書く
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        for chunk in chunks:
            wav.writeframes(chunk.tobytes())
    return buffer.getvalue()


#---- ステップ2：VoiceServer に WAV を送って、返事を辞書で受け取る ----
def ask_server(path, wav_bytes, timeout):
    request = urllib.request.Request(
        SERVER + path,
        data=wav_bytes,
        headers={"Content-Type": "audio/wav"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


#---- ステップ3：文字を brain と llm.py に送る ----
def send_speech(text, lang):
    message = json.dumps({"type": "speech", "text": text, "lang": lang}).encode("utf-8")
    for address in SEND_TO:
        sock.sendto(message, address)


#---- ステップ5：0.3秒の音が人の声かどうか（/vad はお金がかからない）----
def is_voice(chunk):
    result = ask_server("/vad", to_wav([chunk]), timeout=3)
    return result.get("speech", False)


#話し終わった声をまとめて文字にして送る
def recognize(chunks):
    seconds = len(chunks) * CHUNK_SECONDS
    print(f"認識中...（{seconds:.1f}秒）")
    result = ask_server("/transcribe", to_wav(chunks), timeout=30)
    text = (result.get("text") or "").strip()
    lang = result.get("language") or ""
    if text == "":
        print("  文字なし:", result.get("warning", ""))
        return
    print(f"  文字: {text}（{lang}）")
    send_speech(text, lang)


#---- ステップ4：ずっとくり返す ----
def listen(stream):
    before = []      #話し始める前の音（少しだけ取っておく）
    sentence = []    #話している間の音
    speaking = False #今だれかが話しているか
    voice_count = 0  #声が何回続いたか
    silence = 0.0    #何秒黙っているか

    print("聞いています（Ctrl+C で終了）")
    while True:
        chunk, overflowed = stream.read(CHUNK) #0.3秒分たまるまで待つ
        voice = is_voice(chunk)

        if not speaking:
            before = (before + [chunk])[-PREROLL_CHUNKS:]
            voice_count = voice_count + 1 if voice else 0
            if voice_count >= START_CHUNKS:
                print("声を見つけた、録音中...")
                speaking = True
                sentence = list(before) #少し前から録り始めたことにする
                silence = 0.0
            continue

        #話している最中
        sentence.append(chunk)
        silence = 0.0 if voice else silence + CHUNK_SECONDS
        too_long = len(sentence) * CHUNK_SECONDS >= MAX_SECONDS

        if silence >= SILENCE_SECONDS or too_long:
            recognize(sentence)
            speaking = False
            before = []
            voice_count = 0
            #認識を待っている間にたまった古い音は捨てる
            if stream.read_available > 0:
                stream.read(stream.read_available)


if __name__ == "__main__":
    while True:
        try:
            with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as stream:
                listen(stream)
        except KeyboardInterrupt:
            print("おわり")
            break
        except urllib.error.URLError as error:
            #VoiceServer が起動していない・止まった
            print("VoiceServer につながりません。3秒後にもう一度:", error.reason)
            time.sleep(3)
