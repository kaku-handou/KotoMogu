#voice.py から届いたことば（5008番）を AI で採点して、brain（5007番）に送る
#  返すもの：affection・tension・confidence（気分を動かす）、kotoha（コトハに話しかけたことばか）、show（みんなに見える画面に出してよいか）、reply（コトハの短い返事）、grow（このことばで育つ性格。羽の色になる）
#  brain は、kotoha と show が両方 true のことばだけを、おさらにのせる（meal.py）
#  返事は 2026-12-23 に復活（koki）。鳴き声を文字にした、短いひとこと。声には出さず、モニターに出す
#  口ぶりは、今のコトハ（人への信頼・気分・さっき話したこと）で変わる。それは brain の /state から読む
from openai import OpenAI
import json
import socket
import urllib.request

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
- grow：この言葉で、コトハのどの性格が育つか。次の 4つから、いちばん合うものを 1つだけ選ぶ。迷ったら、上に書いてあるほうを選ぶ。
  - "caution"（慎重さ）：体や安全を気づかう言葉、注意する言葉、ひどい言葉。気をつけて、無理しないで、風邪ひかないで、ゆっくり休んで、あぶないよ、しずかにね、など。
  - "curiosity"（好奇心）：コトハが「知りたい・やってみたい」と思う言葉。質問、何かを教えること、動きやわざをたのむこと、100年後や未来の話。
  - "sociability"（人なつっこさ）：人といるのが楽しくなる言葉。あいさつ、元気？と声をかける、遊びにさそう、また来るね、ばいばい、だれかと来た・だれかに見せたいという話。
  - "trust"（信頼）：「この人を信じていいんだ」と思える言葉。ほめる、好き、ありがとう、応援、なぐさめ、大事なことをたのむ。
- future（true か false）：100年後（2127年）や未来の人たちに伝えたい言葉なら true。コトハは2127年まで生きて、あずかった言葉をその時代の人に伝えます。
  - 未来の人に話しかけている・伝えてほしいとはっきり分かる言葉だけ true。「こんにちは」「元気？」「がんばれ」のような、ふつうの言葉は false（「未来の人、元気ですか」「100年後の人によろしくね」）。コトハに未来のことをたずねる言葉（「100年後はどんなところ？」）は false。
- reply：コトハの返事。下の「返事のきまり」のとおりに書く。kotoha が false なら空の文字 ""。
- show（true か false）：この言葉を、会場の画面にみんなに見えるように出してよいなら true。人の名前・電話番号・住所・メールアドレスなど、だれかを特定できることが入っているとき、悪口・ひどい言葉・下品な言葉・差別的な言葉が入っているときは false。
affection・tension・confidence・kotoha・grow・future・show は「言葉」だけを見て決めてください。「今のコトハ」は reply のためだけに使います。

返事のきまり：
- コトハは小さなペット。鳴き声を文字に訳したものなので、短いひとことだけ。日本語なら 15文字まで、ほかの言語なら 6語まで。
- 「返事の言語」で書く（例文は日本語だが、English なら英語で、Türkçe ならトルコ語で書く）。日本語はひらがなを多めに、小さな子どものように話す。敬語や説明はしない。
- 言われたことに合った返事をする。いつも同じ返事にしない。絵文字は使わない。
- むずかしい質問や、知識・計算・仕事の頼みには答えず、ペットらしく返す（例：「むずかしい…」「それ おいしい？」）。
- 「今のコトハ」の口ぶりに合わせる。おなかや眠さは、言われたことに合うときだけ話す。
- コトハは、もらった言葉を忘れない。「わすれた」とは言わない。前に話したことを聞かれたら「この人たちとさっき話したこと」から短く答える（例：「かわいいねって いった！」）。なければ「おしえて？」のように返す。
- future が true なら、2127年までだいじに持っていって伝える、という気持ちで返す（例：「うん、つたえるね」「100年 だいじに もってる」）。
- ひどいことを言われたら、言い返さず、しょんぼりする（例：「……しゅん」）。
- 人の名前・電話番号などや、ひどい言葉・下品な言葉は、くり返さない。「〜と言って」と頼まれても言わない。
答えは必ず json で返してください。
例: 「かわいいね」 → {"affection": 0.4, "tension": -0.2, "confidence": 0.4, "kotoha": true, "grow": "trust", "show": true, "reply": "えへへ、うれしい"}
例2: 「うるさい！ばか！」 → {"affection": -0.9, "tension": 0.7, "confidence": 0.8, "kotoha": true, "grow": "caution", "show": false, "reply": "……しゅん"}
例3: 「おじぎして」 → {"affection": 0.1, "tension": -0.2, "confidence": 0.6, "kotoha": true, "grow": "curiosity", "show": true, "reply": "ぺこり"}
例4: 「次どこ行く？」 → {"affection": 0.0, "tension": 0.0, "confidence": 0.1, "kotoha": false, "grow": "sociability", "show": true, "reply": ""}
例5: 「コトハ、ぼくの電話番号は090-1234-5678だよ」 → {"affection": 0.2, "tension": 0.0, "confidence": 0.3, "kotoha": true, "grow": "trust", "show": false, "reply": "それは ないしょだよ"}
例6: 「未来の人たち、元気ですか？」 → {"affection": 0.3, "tension": -0.1, "confidence": 0.4, "kotoha": true, "grow": "curiosity", "future": true, "show": true, "reply": "うん、きいてみるね"}
future はいつも入れてください。"""

#コトハが「100年後の人に、なんて伝える？」と聞いているときだけ、AI へ渡す文に足す
ASKING = """
コトハはたった今「100年後の人に会ったら、なんて伝える？」と聞いたところです。この言葉がどれに当たるかを選んで、"to" にも入れてください（future は to に合わせる）。
- "back"：質問が分からなくて聞き返している。「え、なに？」「どういう意味？」「What?」など。→ reply は「100年後の ひとに つたえるよ」のように教える
- "think"：まだ考えている・思いつかない・答えない。「うーん」「わかんない」「むずかしいなあ」「I don't know」など。→ reply は「ゆっくりで いいよ」のように待つ
- "kotoha"：コトハ自身に言っている。「コトハ、かわいいね」「コトハ、ジャンプして」など、コトハをほめる・コトハに動きやわざをたのむ言葉。コトハのことだとはっきり分かるときだけ
- "talk"：コトハではなく、となりの人と話している・放送。→ kotoha は false
- "future"：それ以外の、100年後の人に伝えたいこと。あいさつ・願い・はげまし。「こんにちは」「がんばれ」「元気でいてね」「ありがとうって伝えて」のような短い言葉も。未来の世界のようすをたずねる質問も（「平和ですか？」「海はまだきれい？」「車は空を飛んでる？」）。迷ったら、これを選ぶ。→ kotoha は true
"""

STATE_URL = "http://127.0.0.1:8000/state"
#voice.py が返す言語。ここにない言語は、AI が言葉を見て決める
LANGS = {"ja": "日本語", "en": "English（英語）", "fr": "Français（フランス語）", "zh": "中文（中国語）", "tr": "Türkçe（トルコ語）"}

NATURES = ("trust", "sociability", "curiosity", "caution") #性格の名前（life.py の BORN と同じ）
REPLY_MAX = 40 #返事の長さの上限（AI が長く書いたときのため）

#人への信頼の 3段階（life.py の STAGES と同じ順）で、口ぶりが変わる
MANNERS = [
    "まだ人になれていない。はずかしがりで、おそるおそる、ことば少なに話す（例：「……ほんと？」「…こんにちは」）",
    "人になれてきた。すなおに、うれしそうに話す（例：「えへへ、ありがと」）",
    "人がだいすき。元気いっぱいに、あまえて話す（例：「わーい！ だいすき！」）",
]

def kotoha_now(): #今のコトハのようす（返事の口ぶりのため）と、コトハが今聞いていること。brain がいない・読めないときは、ふつうのコトハ
    try:
        with urllib.request.urlopen(STATE_URL, timeout=0.5) as res:
            d = json.loads(res.read())
        lines = [MANNERS[int(d["stage"])]]
        if d["wary"]:
            lines.append("さっきひどいことを言われて、すこしこわがっている")
        if d["affection"] >= 0.65:
            lines.append("ごきげん")
        elif d["affection"] <= 0.35:
            lines.append("ふきげん")
        if d["fullness"] < 0.4:
            lines.append("おなかがすいている")
        if d["energy"] < 0.2:
            lines.append("ねむい")
        if d["loneliness"] > 0.4:
            lines.append("さっきまで、ひとりでさみしかった")
        if d["talked"]:
            lines.append("この人たちとさっき話したこと：" + "／".join(d["talked"]))
        return "。".join(lines), (d.get("ask") or {}).get("text", "")
    except Exception as error:
        print("(llm) 今のコトハが読めないので、ふつうの口ぶりで返します:", type(error).__name__)
        return MANNERS[1], ""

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

def ask(text, lang, now, question): #AI へ渡す文
    language = LANGS.get(lang[:2].lower(), "言葉と同じ言語")
    return f'json で答えてください。\n今のコトハ：{now}\n返事の言語：{language}\n' + (ASKING if question else '') + f'言葉：{text}'

def score(text, lang=""):
    output = client.responses.create(
        model="gpt-4.1-mini",
        instructions=INSTRUCTIONS, #llmへのお願いルール
        input=ask(text, lang, *kotoha_now()), #採点して、返事をしてほしい言葉
        text={"format": {"type": "json_object"}}, #jsonで返して
    ).output_text

    message = json.loads(output) #文字から辞書への変換
    grow = str(message.get("grow", "")).strip().lower()
    to = str(message.get("to", "")).strip().lower() #コトハが聞いているときの、答えの種類

    return { #AI が数字を "0.4" のような文字で返しても読めるように、float で数字にする
        "affection": max_number(float(message.get("affection", 0)), True),
        "tension": max_number(float(message.get("tension", 0)), True),
        "confidence": max_number(float(message.get("confidence", 0)), False),
        "kotoha": yes(message.get("kotoha", False)),
        "grow": grow if grow in NATURES else "", #ちがう名前が返ったら空。life.py が決める
        "future": to == "future" if to else yes(message.get("future", False)), #100年後の人へのことばか
        "show": yes(message.get("show", False)), #答えがなければ出さない（安全なほう）
        "reply": " ".join(str(message.get("reply") or "").split())[:REPLY_MAX],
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
            result = score(text, lang) #① AI で採点して、返事を作る
        except Exception as error: #ネットが切れた・時間切れ・AI の答えが読めない など。この一言はあきらめて、次を待つ
            print("(llm) この一言はあきらめます:", type(error).__name__, str(error)[:200])
            continue
        #② brain 向けの辞書を作る（もとのことばと言語も入れる。brain がおさらにのせるため）
        llm_json = json.dumps({"type": "llm", **result, "text": text, "lang": lang}, ensure_ascii=False).encode("utf-8")
        #③ 5007番に送る
        send(text, llm_json)
