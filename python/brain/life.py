#コトハの一生の係（2026-12-23）。性格・記憶・経験を受け持つ
#  今の状態（すぐ変わる。機嫌・ストレス・元気・おなか・さみしさ）は variable.py
#  この係が持つのは、次の 4つ
#    短期記憶 self.short … 今いる人たちのことば・手・できごと。食べたとき・いなくなったときに、長期記憶に変わって空になる
#    性格     self.nature … 信頼・人なつっこさ・好奇心・慎重さ（0〜1）。短期記憶が長期記憶に変わるとき（digest）だけ、少し動く
#    経験     self.record … 会った人数・食べたことばの数・知っている言語・初めてのできごと
#    思い出   self.keepsakes … やさしいことば。だれもいなくてさみしいときに思い出す
#  全部 python/messages/kotoha_life.json に保存する。次の人にも、次の日にも引き継ぐ（Git には入れない）
#  新しいコトハから始めたいとき：brain を止めて、このファイルの名前を変える（kotoha_life.json.bak も）
import json
import math
import os
import random
import time
from collections import Counter

from brain import memory

#生まれたときの性格。人への信頼は低めから始まり、みんなの接し方で育つ
BORN = {"trust": 0.3, "sociability": 0.3, "curiosity": 0.4, "caution": 0.5}
FLOOR = 0.1 #性格はこれより下がらない（いたずらで、コトハがこわれないように）

#1組の来場者で、性格がどれだけ動くか（大きいほど早く育つ）
#ことばは 1つごとに、どれか 1つの性格を育てる（AI が選ぶ。llm.py の grow）。やさしい手は、信頼を育てる
WORD_UP = 0.03          #1組のことばと手で育つ量の上限（4つの性格の合計）
WORD_WEIGHT = 0.4       #ことば 1つの重さ。やさしいことばほど、これに足す
WORD_KIND = 0.6
TRUST_DOWN = 0.03
SOCIABILITY_UP = 0.01   #新しく来た人の数・2人以上でいっしょに来た
CURIOSITY_UP = 0.01     #いろいろな手やことばをもらった
CURIOSITY_NEW = 0.04    #生まれて初めての手の形・言語
CAUTION_UP = 0.05
CAUTION_DOWN = 0.008
SOCIABILITY_ALONE = 0.03 #だれもいないと、1時間にこれだけ人なつっこさが下がる
FULL_SECONDS = 60       #性格がいっぱい動けるまでの間隔。続けて何度も「ばいばい」と言っても、一気には変わらない

#信頼の 3段階。反応と、顔の見方が変わる
STAGES = [
    (0.00, "けいかい中", "まだ ひとに なれていない"),
    (0.38, "なれてきた", "ひとに なれてきた"),
    (0.65, "なついている", "ひとが だいすき"),
]

#性格が育ったときに、モニターに出すひとこと
GREW = {
    "trust": "やさしく してもらって、ひとを すこし 信じるようになった",
    "sociability": "たくさん 話しかけてもらって、すこし ひとなつっこく なった",
    "curiosity": "いろいろ してもらって、すこし 知りたがりに なった",
    "caution": "気づかって もらって、すこし しっかりものに なった",
}

VISIT_GAP = 10      #だれもいない時間がこの秒数続いたあとに来た人には、あいさつする
VISIT_END = 17      #だれもいない・何も届かない時間がこの秒数続いたら、短期記憶を長期記憶に変える（ALONE_EAT の 15秒より長く）
WELCOME_HOLD = 0.8  #顔が一瞬見えただけでは、あいさつしない
WELCOME_LIMIT = 12  #眠りから起きるのを待つ秒数

SAME_SECONDS = 60   #同じ手がこの秒数の間に SAME_COUNT 回を超えたら、あきてくる
SAME_COUNT = 2
KIND = 0.12         #採点（愛情 × 自信）がこれより上なら、やさしいことば
HARSH = -0.25       #これより下なら、ひどいことば

KEEPSAKE_MAX = 40   #思い出の数
RECALL_EVERY = 90   #さみしいとき、この秒数ごとに思い出す
RECALL_LONELY = 0.3 #さみしさがこれより上のとき、思い出す
SAVE_EVERY = 5       #この秒数ごとに保存する（止まったとき、消えるのはこの分だけ）
STATE_KEEP = 1800   #止まってからこの秒数以内に起動し直したら、機嫌やおなかも元に戻す
HISTORY_MAX = 400
MILESTONES = (10, 50, 100, 200, 300, 500, 1000)

LANG_NAMES = {"ja": "日本語", "en": "英語", "fr": "フランス語", "zh": "中国語", "tr": "トルコ語", "ko": "韓国語",
              "es": "スペイン語", "de": "ドイツ語", "it": "イタリア語", "pt": "ポルトガル語", "vi": "ベトナム語"}
GESTURE_NAMES = {"Closed_Fist": "グー", "Open_Palm": "ひらいた手", "Pointing_Up": "ゆびさし", "Thumb_Down": "👎",
                 "Thumb_Up": "👍", "Victory": "ピース", "ILoveYou": "ILoveYou の手"}


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


class ShortMemory: #短期記憶：今いる人たちのこと
    def __init__(self):
        self.words = 0          #コトハに向けたことばの数
        self.kind = 0           #やさしいことばの数
        self.harsh = 0          #ひどいことばの数
        self.grow = Counter()   #どの性格を育てることばを、どれだけもらったか（やさしい手は信頼に入れる）
        self.langs = set()      #生まれて初めて聞いた言語（まだ食べていない）
        self.cold = 0.0         #つめたさの合計（ことば・手。信頼が下がる）
        self.fright = 0.0       #こわさの合計
        self.gestures = Counter()
        self.people = 0         #新しく来た人の数
        self.together = False   #2人以上でいっしょに来た
        self.news = 0           #生まれて初めてのできごとの数
        self.talked = []        #さっき話したこと（画面に出してよいことばだけ。新しい 3つ。llm.py が返事を作るときに見る）

    def empty(self):
        return not (self.words or self.gestures or self.people or self.together)


class Life:
    def __init__(self, v):
        self.v = v
        self.path = memory.FOLDER / "kotoha_life.json"
        self.nature = dict(BORN)
        self.record = {"born": time.strftime("%Y-%m-%d %H:%M"), "people": 0, "words": 0, "kind": 0, "meals": 0,
                       "touches": 0, "together": 0, "recalls": 0, "langs": [], "gestures": [], "days": []}
        self.firsts = []        #初めてのできごと（古い順）{"at", "text"}
        self.keepsakes = []     #思い出 {"text", "lang", "feel", "at"}
        self.history = []       #性格の育ち [時刻, 信頼, 人なつっこさ, 好奇心, 慎重さ]
        self.short = ShortMemory()
        self.recent = []        #最近の手 [(時刻, 形)]（あきたかを見る）
        self.wary_until = 0.0   #ひどいことばのあと、この時刻までは用心する
        self.last_near = 0.0
        self.last_event = 0.0
        self.near_since = None
        self.new_visit = False  #しばらくだれもいなかったあとに、人が来た
        self.last_digest = 0.0
        self.last_recall = 0.0
        self.last_save = 0.0
        self.notice = None      #モニターに出すおしらせ {"id", "kind", "label", "text", "at"}
        self.notice_id = 0
        self.load()
        v.nature = self.nature  #くじ（variable.py）が、いつも同じ性格を見る
        self.today()
        if not self.history:
            self.mark(time.time())
        self.snapshot = {}
        self.refresh(time.time())
        print(f"(life) 性格：{ {k: round(x, 2) for k, x in self.nature.items()} }（{self.stage_name()}）会った人 {self.record['people']}人・食べたことば {self.record['words']}こ")

    #----- 保存・読みこみ -----

    def load(self):
        for path in (self.path, self.path.with_suffix(".json.bak")): #こわれていたら、1つ前のものを使う
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                nature = {k: clamp(float(data["nature"].get(k, BORN[k]))) for k in BORN}
                record = {k: data["record"].get(k, x) for k, x in self.record.items()}
                firsts, keepsakes, history = list(data["firsts"]), list(data["keepsakes"]), list(data["history"])
                state, saved = dict(data["state"]), float(data["saved"])
            except FileNotFoundError:
                continue
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                print(f"(life) {path.name} が読めません:", error)
                continue
            self.nature, self.record = nature, record
            self.firsts, self.keepsakes, self.history = firsts, keepsakes, history
            if 0 <= time.time() - saved < STATE_KEEP:
                self.v.restore(state)
            return

    def save(self, now):
        self.last_save = now
        data = {"saved": now, "nature": self.nature, "record": self.record, "firsts": self.firsts,
                "keepsakes": self.keepsakes, "history": self.history, "state": self.v.to_save()}
        try: #別の名前で書いてから入れかえる（書いている途中で止まっても、こわれない）
            memory.FOLDER.mkdir(exist_ok=True)
            new = self.path.with_suffix(".json.new")
            new.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            if self.path.exists():
                os.replace(self.path, self.path.with_suffix(".json.bak"))
            os.replace(new, self.path)
        except OSError as error: #書けなくても brain は止めない
            print("(life) 保存できませんでした:", error)

    #----- 今のコトハ -----

    def stage(self): #0：けいかい中　1：なれてきた　2：なついている
        return max(i for i, s in enumerate(STAGES) if self.nature["trust"] >= s[0])

    def stage_name(self):
        return STAGES[self.stage()][1]

    def wary(self, now): #ひどいことばを聞いたばかりか
        return now < self.wary_until

    def look(self, x, y, now): #顔の見方。けいかい中は、ちらちらと少しだけ見る
        stage = self.stage()
        if self.wary(now):
            stage = 0
        amount = (0.5, 0.85, 1.0)[stage]
        on = stage > 0 or now % 6 < 4 #4秒見て、2秒そらす
        return 0.5 + (x - 0.5) * amount, 0.5 + (y - 0.5) * amount, on

    #----- 短期記憶に入れる -----

    def see(self, visitors, now): #顔の位置が届いた（0.1秒ごと）
        if visitors <= 0:
            self.near_since = None
            return
        if now - self.last_near > VISIT_GAP:
            self.new_visit = True
        if self.near_since is None:
            self.near_since = now
        self.last_near = now

    def arrived(self, now): #人が来たことに気づいたか（1回だけ True）
        if not self.new_visit:
            return False
        if now - self.last_near > 2: #あいさつの前に、いなくなった
            self.new_visit = False
            return False
        if self.near_since is None or now - self.near_since < WELCOME_HOLD:
            return False
        if self.v.state != "awake": #起きるのを待つ
            if now - self.near_since > WELCOME_LIMIT:
                self.new_visit = False
            return False
        self.new_visit = False
        return True

    def met(self, count, now): #新しく来た人（memory.py が数えた分）
        if count <= 0:
            return
        before = self.record["people"]
        self.record["people"] += count
        self.short.people += count
        self.last_event = now
        self.milestone(before, self.record["people"], "人目の ひとに あった", now)

    def together(self, now):
        self.short.together = True
        self.record["together"] += 1
        self.last_event = now
        if self.record["together"] == 1:
            self.first("いっしょに 来てくれた ひとたちに あった", now)

    def gesture(self, name, affection, now): #手。あきるくらい同じ手が続いているなら True
        self.last_event = now
        self.record["touches"] += 1
        self.short.gestures[name] += 1
        if self.short.gestures[name] <= 3: #同じ手を何度しても、性格に効くのは 3回まで
            if affection > 0:
                self.short.grow["trust"] += affection * 3
            else:
                self.short.cold -= affection * 3
        if name not in self.record["gestures"]:
            self.record["gestures"].append(name)
            self.short.news += 1
            self.first(f"{GESTURE_NAMES.get(name, name)}を 見た", now)
        self.recent = [(t, g) for t, g in self.recent if now - t < SAME_SECONDS] + [(now, name)]
        same = sum(1 for _, g in self.recent if g == name) - SAME_COUNT
        #好奇心が強いほど、早くあきる
        return same > 0 and random.random() < min(0.8, same * (0.15 + 0.3 * self.nature["curiosity"]))

    def word(self, feel, tension, show, text, lang, grow, now): #コトハに向けたことばの採点。feel は 愛情 × 自信。このことばで育つ性格を返す
        self.last_event = now
        self.short.words += 1
        lang = str(lang or "")[:2].lower()
        if feel < HARSH: #ひどいことばで育つのは、慎重さだけ（下の fright）
            grow = "caution"
        elif lang and lang not in self.record["langs"] and lang not in self.short.langs:
            self.short.langs.add(lang)
            grow = "curiosity" #生まれて初めての言語。いちばん育つのは好奇心（digest の CURIOSITY_NEW）
        elif grow not in BORN: #AI が選べなかったとき
            grow = "trust" if feel > KIND else "sociability"
        if feel >= HARSH:
            self.short.grow[grow] += WORD_WEIGHT + WORD_KIND * clamp(feel)
        self.short.cold += clamp(-feel * 2)
        if show:
            self.short.talked = (self.short.talked + [text])[-3:]
        if feel > KIND:
            self.short.kind += 1
            self.record["kind"] += 1
            self.wary_until -= 15 #やさしいことばで、早く安心する
        elif feel < HARSH:
            self.short.harsh += 1
            self.short.fright += clamp(-feel + max(0, tension))
            self.wary_until = now + 20 + 40 * self.nature["caution"]
        return grow

    #----- 短期記憶 → 長期記憶 -----

    def ate(self, words, now): #ことばを食べ終わった。words はおさらのことば
        self.record["meals"] += 1
        before = self.record["words"]
        self.record["words"] += len(words)
        for w in words:
            lang = str(w.get("lang") or "")[:2].lower()
            if lang and lang not in self.record["langs"]:
                self.record["langs"].append(lang)
                self.short.news += 1
                self.first(f"{LANG_NAMES.get(lang, lang)}の ことばを たべた", now)
            if w.get("feel", 0) > KIND and all(k["text"] != w["text"] for k in self.keepsakes):
                self.keepsakes.append({"text": w["text"], "lang": w["lang"], "feel": round(w["feel"], 2),
                                       "at": time.strftime("%m/%d %H:%M", time.localtime(now))})
        if len(self.keepsakes) > KEEPSAKE_MAX: #いちばん心に残らなかったものから忘れる（新しいものは残りやすい）
            old = self.keepsakes[:-5]
            self.keepsakes.remove(min(old, key=lambda k: k["feel"]))
            self.keepsakes = self.keepsakes[-KEEPSAKE_MAX:]
        self.milestone(before, self.record["words"], "こ目の ことばを たべた", now)
        self.digest(now)

    def digest(self, now): #短期記憶を、性格に変えて、空にする
        s = self.short
        self.short = ShortMemory()
        if s.empty():
            return
        power = clamp((now - self.last_digest) / FULL_SECONDS)
        self.last_digest = now
        n = self.nature
        before, stage = dict(n), self.stage()

        cold = s.cold - s.grow["trust"] #やさしさと、つめたさは、打ち消し合う
        s.grow["trust"] = max(0.0, -cold)
        total = sum(s.grow.values())
        if total: #ことばと手で育つ分。たくさん話しても、1組の分には上限がある
            for key, amount in s.grow.items():
                self.move(key, WORD_UP * math.tanh(total) * amount / total * power)
        if cold > 0:
            self.move("trust", -TRUST_DOWN * math.tanh(cold) * power)
        self.move("sociability", SOCIABILITY_UP * (min(1, s.people / 2) + (1 if s.together else 0)) * power)
        kinds = len(s.gestures) + min(1, s.words) #手の種類と、話したか
        if s.news:
            self.move("curiosity", CURIOSITY_NEW * min(2, s.news)) #初めてのことは、続いてもそのまま効く
        if kinds >= 3:
            self.move("curiosity", CURIOSITY_UP * power)
        elif sum(s.gestures.values()) >= 5: #同じことばかり
            self.move("curiosity", -CURIOSITY_UP * 0.5 * power)
        if s.fright:
            self.move("caution", CAUTION_UP * min(1, s.fright) * power)
        elif not s.grow["caution"]: #おだやかなとき。気づかいのことばで育ったときは下げない
            self.move("caution", -CAUTION_DOWN * power)

        self.mark(now)
        self.tell(s, before, stage, now)
        self.save(now)
        print(f"(life) 長期記憶になった：{ {k: round(x, 2) for k, x in s.grow.items()} } → " + "・".join(f"{k} {n[k]:.3f}({n[k] - before[k]:+.3f})" for k in n))

    def move(self, key, amount): #端に近いほど動きにくい（はりつかない）
        x = self.nature[key]
        room = (1 - x) if amount > 0 else (x - FLOOR)
        self.nature[key] = clamp(x + amount * max(0, room), FLOOR, 1)

    def tell(self, s, before, stage, now): #性格がどう変わったかを、モニターに出す
        n = self.nature
        if self.stage() > stage:
            self.say("grew", "コトハが そだった", f"みんなの おかげで、{STAGES[self.stage()][2]}", now)
        elif s.harsh and n["trust"] < before["trust"]:
            self.say("grew", "コトハの こころ", "すこし びっくりしたみたい。やさしく 話しかけてあげてね", now)
        elif n[(top := max(s.grow, key=s.grow.get))] - before[top] > 0.002: #ことばや手で、いちばん育った性格
            self.say("grew", "コトハが すこし そだった", GREW[top], now)
        elif s.together:
            self.say("grew", "コトハが すこし そだった", "いっしょに 来てくれて、すこし ひとなつっこく なった", now)
        elif n["curiosity"] - before["curiosity"] > 0.005:
            self.say("grew", "コトハが すこし そだった", GREW["curiosity"], now)

    def say(self, kind, label, text, now, **more):
        self.notice_id += 1
        self.notice = {"id": self.notice_id, "kind": kind, "label": label, "text": text, "at": now, **more}

    def first(self, text, now):
        self.firsts.append({"at": time.strftime("%m/%d %H:%M", time.localtime(now)), "text": "はじめて " + text})
        self.firsts = self.firsts[-60:]

    def milestone(self, before, after, text, now):
        for m in MILESTONES:
            if before < m <= after:
                self.firsts.append({"at": time.strftime("%m/%d %H:%M", time.localtime(now)), "text": f"{m}{text}"})

    def mark(self, now): #育ちの記録
        self.history.append([round(now)] + [round(self.nature[k], 4) for k in BORN])
        if len(self.history) > HISTORY_MAX: #多くなったら、最初と最後を残して 1つおきに間引く
            self.history = self.history[:-1:2] + self.history[-1:]

    def today(self):
        day = time.strftime("%Y-%m-%d")
        if day not in self.record["days"]:
            self.record["days"].append(day)

    #----- 時間で進む -----

    def update(self, dt, now, busy): #0.1秒ごと。busy は、食べている途中か、おさらにことばが残っているとき
        if self.v.alone_time > 600:
            self.move("sociability", -SOCIABILITY_ALONE * dt / 3600)
        if not busy and not self.short.empty() and now - max(self.last_near, self.last_event) > VISIT_END:
            self.digest(now)
        if now - self.last_save > SAVE_EVERY:
            self.save(now)
        self.refresh(now)

    def recall(self, now): #だれもいなくてさみしいとき、もらったことばを思い出す。思い出したら True
        if (not self.keepsakes or self.v.near or self.v.state != "awake" or self.v.loneliness < RECALL_LONELY
                or now - self.last_recall < RECALL_EVERY):
            return False
        self.last_recall = now
        k = random.choices(self.keepsakes, [x["feel"] for x in self.keepsakes])[0]
        self.record["recalls"] += 1
        self.v.feel(affection=+0.05, tension=-0.03, loneliness=-0.2)
        self.say("recall", "コトハが 思い出している ことば", k["text"], now, lang=k["lang"], when=k["at"])
        print(f"(life) 思い出した：{k['text']}")
        return True

    #----- モニターへ -----

    def refresh(self, now): #/state に入れるもの。サーバーは別の流れで読むので、ここで作って丸ごと入れかえる
        v = self.v
        if v.state == "sleeping":
            need = "コトハは ねている。ちかづくと 目を さますよ"
        elif self.wary(now):
            need = "すこし びっくりしているみたい。やさしく 話しかけてみて"
        elif v.fullness < 0.4:
            need = "おなかが すいてきたみたい。ことばを たべさせてあげて"
        elif v.loneliness > 0.5:
            need = "コトハが さみしそう。話しかけてみて"
        else:
            need = "コトハに 話しかけてみて"
        notice = self.notice
        self.snapshot = {
            "loneliness": round(v.loneliness, 3),
            "wary": self.wary(now),
            "need": need,
            "nature": {k: round(x, 4) for k, x in self.nature.items()},
            "stage": self.stage(),
            "met": self.record["people"], #生まれてから会った人の数
            "talked": list(self.short.talked),
            "notice": {**{k: x for k, x in notice.items() if k != "at"}, "ago": round(now - notice["at"], 1)} if notice else None,
        }
