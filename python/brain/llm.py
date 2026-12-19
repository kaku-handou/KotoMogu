#voice.py から届いたことば（5008番）を AI で採点して、brain（5007番）に送る
#  返すもの：affection・tension・confidence（気分を動かす）、kotoha（コトハに話しかけたことばか）、show（みんなに見える画面に出してよいか）
#  brain は、kotoha と show が両方 true のことばだけを、おさらにのせる（meal.py）
#  コトハの返事は作らない（2026-12-19、koki。コトハはしゃべらない。返事を出すと、来場者が人どうしではなく AI と話すようになるため）
from openai import OpenAI
import json
import socket

client = OpenAI(timeout=25.0, max_retries=1) #ネットが切れたとき、長く待たない（voice.py と同じ。指定しないと最大10分 × 3回待つ）
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) #ソケット作成
sock.bind(("127.0.0.1", 5008)) #ポートを開く

#送る用の口。受け取る用と分ける（Windows では、brain がいないときに送ると、同じ口の受け取りがエラーになって llm.py が止まる）
send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

#会場ではコトハに話しかけていない会話も聞こえるので、そういう言葉は kotoha を false・confidence を 0.1 にしてもらう
#（brain は、気分をほとんど動かさず、おさらにものせない）
INSTRUCTIONS = """あなたは100年後のペットのコトハです。コトハは、展示の会場で来場者みんなに育てられているペットで、来場者が話しかけた言葉をごはんとして食べます。食べた言葉は、会場の画面にみんなに見えるように並びます。
入力された言葉を読んで、次の値を json で返してください。
- affection（-1.0〜+1.0）：やさしさや愛情を感じたらプラス、冷たさやきらわれていると感じたらマイナス。
- tension（-1.0〜+1.0）：緊張やこわさ、ひどい言葉を感じたらプラス、安心したらマイナス。
- confidence（0.1〜1.0）：affection と tension の自信の強さ。
- kotoha（true か false）：コトハに話しかけた言葉なら true。会場では、来場者どうしのおしゃべりや案内の放送も聞こえます。コトハに向けた言葉ではないと思ったら false にして、confidence を 0.1 にしてください。コトハに向けたかどうか迷ったら true。
- show（true か false）：この言葉を、会場の画面にみんなに見えるように出してよいなら true。人の名前・電話番号・住所・メールアドレスなど、だれかを特定できることが入っているとき、悪口・ひどい言葉・下品な言葉・差別的な言葉が入っているときは false。
答えは必ず json で返してください。
例: 「かわいいね」 → {"affection": 0.4, "tension": -0.2, "confidence": 0.4, "kotoha": true, "show": true}
例2: 「うるさい！ばか！」 → {"affection": -0.9, "tension": 0.7, "confidence": 0.8, "kotoha": true, "show": false}
例3: 「おじぎして」 → {"affection": 0.1, "tension": -0.2, "confidence": 0.6, "kotoha": true, "show": true}
例4: 「次どこ行く？」 → {"affection": 0.0, "tension": 0.0, "confidence": 0.1, "kotoha": false, "show": true}
例5: 「コトハ、ぼくの電話番号は090-1234-5678だよ」 → {"affection": 0.2, "tension": 0.0, "confidence": 0.3, "kotoha": true, "show": false}"""

def max_number(num, emotion):
    if num > +1.0:
        return +1.0
    if emotion is True:
        if num < -1.0:
            return -1.0
    else:
        if num < 0.0:
            return 0.0
    return num

def yes(value): #AI が true を "true" のような文字で返しても読めるようにする
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() == "true"

def send(text, llm_json):
    send_sock.sendto(llm_json, ("127.0.0.1", 5007))
    print(text)
    print(llm_json.decode("utf-8"))

def score(text):
    output = client.responses.create(
        model="gpt-4.1-mini",
        instructions=INSTRUCTIONS, #llmへのお願いルール
        input=f'json: {text}', #分類してほしい言葉
        text={"format": {"type": "json_object"}}, #jsonで返して
    ).output_text

    message = json.loads(output) #文字から辞書への変換

    return { #AI が数字を "0.4" のような文字で返しても読めるように、float で数字にする
        "affection": max_number(float(message.get("affection", 0)), True),
        "tension": max_number(float(message.get("tension", 0)), True),
        "confidence": max_number(float(message.get("confidence", 0)), False),
        "kotoha": yes(message.get("kotoha", False)),
        "show": yes(message.get("show", False)), #答えがなければ出さない（安全なほう）
    }


if __name__ == "__main__":

    while True:
        data, sender = sock.recvfrom(4096) #jsonと送り主のipとport

        try:
            message = json.loads(data.decode("utf-8")) #バイト → 文字 → 辞書
            text = str(message.get("text", ""))
            lang = str(message.get("lang", ""))
            if not text.strip(): #空のことばは採点しない
                continue
            result = score(text) #① AI で採点する
        except Exception as error: #ネットが切れた・時間切れ・AI の答えが読めない など。この一言はあきらめて、次を待つ
            print("(llm) この一言はあきらめます:", type(error).__name__, str(error)[:200])
            continue
        #② brain 向けの辞書を作る（もとのことばと言語も入れる。brain がおさらにのせるため）
        llm_json = json.dumps({"type": "llm", **result, "text": text, "lang": lang}, ensure_ascii=False).encode("utf-8")
        #③ 5007番に送る
        send(text, llm_json)
