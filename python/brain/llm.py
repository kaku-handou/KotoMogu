#1. 1分毎に日記を書く
#2. sttから受け取ったテキストを分類分けしvariableに渡す
from openai import OpenAI
import json
import socket

client = OpenAI(timeout=25.0, max_retries=1) #ネットが切れたとき、長く待たない（voice.py と同じ。指定しないと最大10分 × 3回待つ）
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) #ソケット作成
sock.bind(("127.0.0.1", 5008)) #ポートを開く

#送る用の口。受け取る用と分ける（Windows では、brain がいないときに送ると、同じ口の受け取りがエラーになって llm.py が止まる）
send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

#会場ではコトハに話しかけていない会話も聞こえるので、そういう言葉は confidence 0.1 にしてもらう
#（brain は、気分をほとんど動かさず、日記にも書かない）
INSTRUCTIONS = """あなたは100年後のペットのコトハです。入力された言葉を読んで、-1.0から+1.0の範囲でaffection値とtension値を、0.1から1.0の範囲でconfidence値を出してください。affection値は、やさしさや愛情を感じたときはプラス、冷たさやきらわれていると感じたときはマイナスです。tension値は、緊張やこわさ、ひどい言葉を感じたときはプラス、安心したときはマイナスです。confidence値は、affection値とtension値の自信の強さです。会場では、コトハに話しかけていない会話（来場者どうしのおしゃべり、案内の放送など）も聞こえます。コトハに向けた言葉ではないと思ったら、confidenceを0.1にしてください。また、ペットになりきって30文字前後で返信を考えて、replyに入れてください。答えは必ずjsonで返してください。例: 「かわいいね」 → {"affection": 0.4, "tension": -0.2, "confidence": 0.4, "reply": "だよね！僕もそう思う！笑"} 例2: 「うるさい！」→ {"affection": -0.9, "tension": 0.7, "confidence": 0.8, "reply": "僕はそんなにうるさくないのに..."} 例3: 「おじぎして」 → {"affection": 0.1, "tension": -0.2, "confidence": 0.6, "reply": "おじぎするの大変なんだよなあ"} 例4: 「次どこ行く？」 → {"affection": 0.0, "tension": 0.0, "confidence": 0.1, "reply": "みんな、どこかへ行っちゃうのかな"}"""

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

def send(llm_json):
    send_sock.sendto(llm_json, ("127.0.0.1", 5007))
    print(message.get("text", ""))
    print(llm_json.decode("utf-8"))

def score(text):
    output = client.responses.create(
        model="gpt-4.1-mini",
        instructions=INSTRUCTIONS, #llmへのお願いルール
        input=f'json: {text}', #分類してほしい言葉
        text={"format": {"type": "json_object"}}, #jsonで返して
    ).output_text

    message = json.loads(output) #文字から辞書への変換

    return ( #AI が数字を "0.4" のような文字で返しても読めるように、float で数字にする
        max_number(float(message.get("affection", 0)), True),
        max_number(float(message.get("tension", 0)), True),
        max_number(float(message.get("confidence", 0)), False),
        str(message.get("reply", "")),
    )


if __name__ == "__main__":

    while True:
        data, sender = sock.recvfrom(4096) #jsonと送り主のipとport

        try:
            text = data.decode("utf-8") #バイトから文字への変換
            message = json.loads(text) #文字から辞書への変換

            #① score の結果を4つの変数で受け取る
            affection, tension, confidence, reply = score(message.get("text", ""))
        except Exception as error: #ネットが切れた・時間切れ・AI の答えが読めない など。この一言はあきらめて、次を待つ
            print("(llm) この一言はあきらめます:", type(error).__name__, str(error)[:200])
            continue
        #② brain 向けの辞書を作る
        llm_json = json.dumps({"type": "llm", "affection": affection, "tension": tension, "confidence": confidence, "reply": reply}, ensure_ascii=False).encode("utf-8")
        #③ 辞書 → 文字 → バイト にして、5007番に送る
        send(llm_json)