#コトハのからだ（今日食べたことば）と、今日来てくれた人の数を覚える係
#コトハが食べたことばを、1つ1行でファイルに書いておく
#brain が起動し直しても、今日の数とことばが消えないように、起動したときに読みこみ直す
#  python/messages/2027-01-10.jsonl（日付ごと。Git には入れない。展示が終わったら消す）
#  1行の中身：{"no": 12, "time": "14:02", "text": "...", "lang": "ja", "feel": 0.3, "grow": "trust"}（feel は、やさしさの点数。grow は、このことばで育った性格＝羽の色。100年後の人へのことばには "future": true も付く）
#  python/messages/2027-01-10_people.txt（今日来てくれた人の数。数字が 1つだけ）
#  python/messages/nukumori.txt（羽を押して、ことばに「ぬくもり」がとどいた記録。1行が 1回。ことばそのものは書かず、しるしだけ）
#文字だけを残す。声・顔・手は残さない
import hashlib
import json
import time
from pathlib import Path

from brain.events import only_bye

#つばさ（モニター）：全部の日のことばから、羽 1枚に 1つずつのせる。羽の数は index.html の PANELS の枚数の合計とそろえる
WING_MAX = 88
WING_NEW = 12     #新しいことばは、この数だけは必ず残す（来たばかりの人の羽が、すぐ消えないように）

WARM_AGAIN = 60   #同じ羽を続けて押しても、この秒数の間は 1人と数える（だれが押したかは分からないので、人数はおよそ）

FOLDER = Path(__file__).resolve().parent.parent / "messages"

#来てくれた人の数え方（会場で変えてよい）
VISIT_GAP = 10    #近くにだれもいない時間がこの秒数続いたら、次に見えた人は「新しく来た人」
PEOPLE_HOLD = 1.0 #人の数がこの秒数続いたら数える（顔が一瞬だけ多く見えたのを数えないため）


class Memory:
    def __init__(self):
        day = time.strftime('%Y-%m-%d')
        self.path = FOLDER / f"{day}.jsonl"
        self.people_path = FOLDER / f"{day}_people.txt"
        self.day = day
        self.messages = self.load(self.path) #今日のことば（古い順）
        self.wing = [None] * WING_MAX #つばさの羽。何番目の羽に、どのことばがのっているか
        self.order = []               #つばさのことば（古い順）
        self.warm_path = FOLDER / "nukumori.txt"
        self.warmth = self.load_warmth() #ことばのしるし → とどいた、ぬくもりの数
        self.pressed = []             #モニターで押された羽の id（server.py が入れる）
        self.pressed_at = {}          #その羽が最後に押された時刻
        for path in sorted(FOLDER.glob("????-??-??.jsonl")): #昔の日から順にのせる（何度起動しても、同じつばさになる）
            for no, message in enumerate(self.load(path), 1):
                self.put(path.stem, no, message)
        self.people = self.load_people()
        print(f"(memory) 今日のことば：{len(self.messages)}こ・来てくれた人：{self.people}人（{self.path}）")
        #来てくれた人を数えるための覚え書き
        self.last_near = 0.0    #最後に近くに人が見えた時刻
        self.counted = 0        #今の「ひとかたまり」（続けて近くにいる人たち）で、もう数えた人数
        self.seen = 0           #今見えている人数
        self.seen_at = 0.0      #その人数になった時刻

    #----- コトハのからだ（今日のことば） -----

    def load(self, path):
        if not path.exists():
            return []
        messages = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    message = json.loads(line)
                except ValueError: #書いている途中で止まった行などは読み飛ばす
                    print("(memory) 読めない行を飛ばしました:", line[:100])
                    continue
                if isinstance(message, dict) and message.get("text"):
                    messages.append(message)
        return messages

    def add(self, text, lang, feel=0.0, grow="", future=False): #食べたことばを覚えて、ファイルに書く。何こ目かを付けて返す
        message = {"no": len(self.messages) + 1, "time": time.strftime("%H:%M"), "text": text, "lang": lang, "feel": round(feel, 2), "grow": grow}
        if future: #100年後の人へのことば
            message["future"] = True
        self.messages.append(message)
        self.put(self.day, message["no"], message)
        try:
            FOLDER.mkdir(exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(message, ensure_ascii=False) + "\n")
        except OSError as error: #書けなくても brain は止めない（今日の数は覚えたまま）
            print("(memory) ファイルに書けませんでした:", error)
        return message

    #----- つばさ（いろいろな日のことば） -----

    def put(self, day, no, message): #ことばを羽にのせる。羽が足りなくなったら、時期がかたよらないように 1枚入れかえる
        if only_bye(message["text"]): #さよならだけのことばは、羽にしない（昔の日のものも。ファイルには残っている）
            return
        time_text = str(message.get("time", ""))
        try:
            at = time.mktime(time.strptime(f"{day} {time_text}", "%Y-%m-%d %H:%M"))
        except ValueError:
            at = self.order[-1]["at"] if self.order else 0.0
        word = {"id": f"{day}-{no}", "day": day, "time": time_text, "text": message["text"], "lang": message.get("lang", ""), "grow": message.get("grow", ""), "future": message.get("future") is True, "at": at}
        word["mark"] = hashlib.sha1(f"{day} {time_text} {message['text']}".encode("utf-8")).hexdigest()[:12] #番号で覚えると、記録から 1行消したときに、ほかのことばへずれる
        word["warm"] = self.warmth.get(word["mark"], 0)
        if None in self.wing:
            word["slot"] = self.wing.index(None)
        else:
            old = self.fade()
            self.order.remove(old)
            word["slot"] = old["slot"]
        self.order.append(word)
        wing = list(self.wing) #作り直して入れかえる（サーバーが読んでいる途中でもこわれない）
        wing[word["slot"]] = word
        self.wing = wing

    def fade(self): #つばさから外すことばを選ぶ（ファイルには残る）。同じことばから先に、前後の時間が近いものを
        texts = [w["text"] for w in self.order]
        old = range(len(self.order) - WING_NEW)
        weak = [i for i in old if texts[i] in texts[i + 1:]]
        def gap(i): #このことばがなくなると、どれだけ時間があくか。小さいほど、なくなっても困らない
            return self.order[i + 1]["at"] - (self.order[i - 1]["at"] if i else float("-inf"))
        return self.order[min(weak or old, key=gap)]

    #----- ぬくもり（羽を押すと、前の人のことばにとどく） -----

    def load_warmth(self):
        warmth = {}
        try:
            for line in self.warm_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    mark = line.split()[0]
                    warmth[mark] = warmth.get(mark, 0) + 1
        except (OSError, ValueError): #まだない・読めないときは 0 から
            pass
        return warmth

    def warm(self, now): #0.1秒ごと。押された羽に、ぬくもりを足す。1つでも足したら True
        added = False
        while self.pressed:
            id = self.pressed.pop(0)
            word = next((w for w in self.wing if w and w["id"] == id), None)
            if word is None: #押している間に、羽が入れかわった
                continue
            again = now - self.pressed_at.get(id, 0) < WARM_AGAIN
            self.pressed_at[id] = now
            if again:
                continue
            word["warm"] += 1
            self.warmth[word["mark"]] = word["warm"]
            added = True
            print(f"(memory) ぬくもりが とどいた（{word['warm']}人）：{word['text']}")
            try:
                FOLDER.mkdir(exist_ok=True)
                with open(self.warm_path, "a", encoding="utf-8") as f:
                    f.write(f"{word['mark']} {time.strftime('%Y-%m-%d %H:%M')}\n")
            except OSError as error: #書けなくても brain は止めない
                print("(memory) ぬくもりをファイルに書けませんでした:", error)
        return added

    #----- 今日来てくれた人の数 -----

    def load_people(self):
        try:
            return int(self.people_path.read_text(encoding="utf-8").strip() or 0)
        except (OSError, ValueError): #まだない・読めないときは 0 から
            return 0

    def see(self, visitors, now): #顔の位置が届いた（0.1秒ごと）。visitors は近くにいる人の数。新しく来た人の数を返す
        if visitors <= 0:
            return 0
        if now - self.last_near > VISIT_GAP: #しばらくだれもいなかった。新しく来た人たち
            self.counted = 0
        self.last_near = now
        if visitors != self.seen:
            self.seen = visitors
            self.seen_at = now
        if self.seen > self.counted and now - self.seen_at >= PEOPLE_HOLD:
            added = self.seen - self.counted #ふえた分だけ数える（同じ人を 2回数えない）
            self.people += added
            self.counted = self.seen
            print(f"(memory) 来てくれた人：今日 {self.people}人")
            self.save_people()
            return added
        return 0

    def save_people(self):
        try:
            FOLDER.mkdir(exist_ok=True)
            self.people_path.write_text(str(self.people), encoding="utf-8")
        except OSError as error: #書けなくても brain は止めない
            print("(memory) 人数をファイルに書けませんでした:", error)
