#おさらとごはんの係（2026-12-19、新しい企画「みんなで育てるペット」）
#  コトハに話しかけたことばは、まず「おさら」にのる（まだ食べていないごはん）
#  次のときに、コトハがおさらのことばを食べる（eat1 の動画）
#    ・近くに人がいるときの「ばいばい」など（events.py の KEYWORDS["EAT"]）。さよならだけのことばは、おさらにのせない
#      食べるものが 1つもなければ、食べずにあいさつする
#    ・モニターでコトバのごはんをつかんで、コトハにわたしたとき（Leap。server.py の POST /command）
#    ・近くにだれもいなくなって ALONE_EAT 秒たったとき（「ばいばい」を言わずに帰る人もいるため）
#    ・おさらが PLATE_MAX こでいっぱいになったとき
#  食べ終わると、ことばは「コトハのからだ」（memory.py の今日のことば）に加わって、ずっと残る
#  100年後へのひとこと（2026-12-24）：ことばが ASK_AFTER こ のったら、コトハが 1回だけ「100年後の ひとに あったら、なんて つたえる？」と聞く
#    ふだんのことばは、コトハへのことば（おぼえている）。これは 2127年の人へのことば（あずかって、伝える）
#    100年後へのことばかどうかは AI が決める（llm.py の future）。答えなくても、聞かれる前に自分から言ってもよい
#  場面は normal（ふだん）→ eat（食べる）→ normal。brain.py は、届いたものをこの係に渡すだけ
import json
import socket
import time

from brain.events import only_bye

#秒数・数（会場で変えてよい）
EAT_MAX = 30        #食べる：Unity から「終わったよ」が来なくても、この秒数で食べ終わったことにする
LATE_JOIN = 6       #食べ始めてこの秒数の間に届いたことばも、いっしょに食べる（「かわいいね、ばいばい」の「かわいいね」は、AI の採点が少し遅れて届くため）
ALONE_EAT = 15      #近くにだれもいなくなって、この秒数たったら、おさらに残ったことばを食べる
BYE_WAIT = 6        #「ばいばい」のとき、ことばの採点がまだなら、この秒数まで待ってから食べる
PLATE_MAX = 8       #おさらにのる数。いっぱいになったら食べる（モニターのおさらの席も 8つ）
HEARD_SECONDS = 10  #聞こえたことばを、返事がまだのとき、モニターに何秒出すか（これより遅く届いた返事は出さない）
REPLY_SECONDS = 12  #コトハの返事を、モニターに何秒出すか
ASK_AFTER = 2       #ことばがこの数だけおさらにのったら、コトハが 100年後へのひとことを聞く
ASK_QUIET = 4       #最後の返事が出てからこの秒数、だれも話していないときに聞く（話のじゃまをしない）
ASK_SECONDS = 25    #聞いてから、この秒数だけ答えを待つ
ASK_GONE = 10       #近くにだれもいない時間がこの秒数続いたら、次の人にはまた聞く
ASKS = {            #聞くことば。最後に話した人の言語で出す（ここにない言語は英語）
    "ja": "ねえ、100年後の ひとに あったら、なんて つたえる？",
    "en": "When I meet people 100 years from now, what should I tell them?",
    "fr": "Quand je verrai les gens dans 100 ans, je leur dis quoi ?",
    "zh": "100年后见到那时的人，我该替你说什么？",
    "tr": "100 yıl sonraki insanlarla tanışınca onlara ne söyleyeyim?",
}
SOUND = 0.8         #モニターで 2027→2127年と進むときの音の大きさ（0 で鳴らさない。耳も休まない）
SOUND_FROM = 3.2    #食べ始めてから、音が鳴り始めるまでの秒数（index.html の TRIP_FROM とそろえる）
SOUND_SECONDS = 10  #鳴っている間、耳を休ませる秒数（この音は「人の声」とまちがえられるため。voice.py の CRYING_MAX 15 より短く）
EARS = ("127.0.0.1", 5009) #耳（voice.py）に「今は聞かないで」と知らせる口。コトハの鳴き声と同じ
HEARD_MAX = 5       #聞こえたことばを、いくつまで覚えるか


class Meal:
    def __init__(self, v, unity, memory, life):
        self.v = v              #コトハの気分（variable.py）
        self.unity = unity      #Unity に動きを送る係
        self.memory = memory    #コトハのからだ（今日のことば）を覚える係
        self.life = life        #性格・記憶・経験の係（life.py）
        self.scene = "normal"
        self.scene_start = time.time()
        self.plate = []         #おさらのことば（古い順）{"id", "text", "lang"}
        self.eating = []        #今食べていることば（同じ形）
        self.motion = None      #今流している食べる動画の名前
        self.heard = []         #聞こえたことばと、コトハの返事（新しい順）{"id", "text", "lang", "at", "show", "reply", "reply_at"}
        self.heard_id = 0
        self.last_near = time.time() #最後に近くに人が見えた時刻
        self.bye_at = None      #「ばいばい」と言われて、採点を待ち始めた時刻
        self.given = False      #モニターで、玉を手でわたされた（server.py が True にする）
        self.said = 0           #今の人たちが、おさらにのせたことばの数
        self.asked = False      #今の人たちに、もう聞いたか（自分から 100年後へのことばを言ったときも True）
        self.ask = None         #今聞いていること {"text", "at", "after"}（after は、聞いたときの会話の番号）
        self.hushed = True      #この回の音の間、耳を休ませるように、もう知らせたか
        self.ears = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.next_id = 1        #おさらのことばの番号（モニターが玉を見分けるため。brain を起動し直すと 1 から）

    def go(self, scene, now):
        self.scene = scene
        self.scene_start = now
        print(f"(meal) 場面：{scene}")

    def busy(self): #食べている途中。ほかの動きはしない
        return self.scene == "eat"

    def is_near(self, now): #今、近くに人が見えているか（顔の位置は 0.1秒ごとに届く）
        return now - self.last_near < 1.0

    #----- 届いたもの -----

    def see(self, visitors, now): #顔の位置が届いた。visitors は近くにいる人の数
        if visitors > 0:
            self.last_near = now

    def note(self, text, lang, now): #聞こえたことばを覚える（モニターの会話）
        self.heard_id += 1
        self.heard = ([{"id": self.heard_id, "text": text, "lang": lang, "at": now, "show": True, "reply": None, "reply_at": 0.0}]
                      + self.heard)[:HEARD_MAX]

    def answer(self, text, kotoha, show, reply, now): #AI の答えが届いた。コトハに向けたことばなら返事を出し、ちがえば会話から消す
        for h in reversed(self.heard): #同じことばが 2つあれば、古いほうから
            if h["reply"] is None and h["text"] == text:
                break
        else:
            return
        if not kotoha: #来場者どうしのおしゃべり・放送
            self.heard = [x for x in self.heard if x is not h]
            return
        h["show"] = show #名前・電話番号・ひどいことばは、返事だけ出して、文は消す
        h["reply"] = reply.strip() or "……"
        h["reply_at"] = now

    def offer(self, text, lang, feel, grow, now, future=False): #コトハに向けたことば（AI が選んだもの）が届いた。おさらにのせる
        word = {"id": self.next_id, "text": text, "lang": lang, "feel": feel, "grow": grow, "future": future} #grow は、このことばで育つ性格（羽の色）
        self.next_id += 1
        self.said += 1
        if future: #100年後へのことばを、もうあずかった
            self.asked = True
            self.ask = None
            print(f"(meal) 100年後へ あずかった：{text}")
        if self.busy() and now - self.scene_start < LATE_JOIN:
            self.eating.append(word) #食べ始めたばかりなら、いっしょに食べる
            print(f"(meal) いっしょに食べる：{text}")
            return
        self.plate.append(word)
        print(f"(meal) おさらに のった（{len(self.plate)}こ）：{text}")
        if len(self.plate) >= PLATE_MAX:
            self.eat(now, "おさらが いっぱい")

    def next_people(self): #次の人たちには、また聞く
        self.said = 0
        self.asked = False
        self.ask = None

    def update_ask(self, now): #100年後へのひとことを聞く・聞くのをやめる
        if now - self.last_near >= ASK_GONE:
            self.next_people()
        elif self.ask is not None:
            if now - self.ask["at"] >= ASK_SECONDS or self.bye_at is not None:
                self.ask = None
        elif (not self.asked and self.said >= ASK_AFTER and self.bye_at is None and self.is_near(now)
              and self.v.state != "sleeping" and self.heard
              and all(now - (h["at"] if h["reply"] is None else h["reply_at"]) >= ASK_QUIET for h in self.heard)
              and not self.pending(now)):
            lang = self.heard[0]["lang"][:2].lower()
            self.ask = {"text": ASKS.get(lang, ASKS["en"]), "at": now, "after": self.heard_id}
            self.asked = True
            print("(meal) 100年後へのひとことを聞く")

    def pending(self, now): #ごはんになるかもしれないことばの、採点を待っているか
        return any(h["reply"] is None and now - h["at"] < BYE_WAIT and not only_bye(h["text"]) for h in self.heard)

    def bye(self, now): #「ばいばい」と言われた。食べ始めるか、採点を少し待つ。食べるものがなければ False（あいさつだけする）
        if self.busy() or self.bye_at is not None:
            return True
        if self.plate:
            self.eat(now, "ばいばい")
            return True
        if self.pending(now):
            self.bye_at = now
            return True
        return False

    def eat(self, now, reason): #おさらのことばを食べ始める。ふだんで、眠っていないときだけ
        if self.busy() or self.v.state == "sleeping":
            return False
        print(f"(meal) 食べる：{reason}（{len(self.plate)}こ）")
        self.bye_at = None
        self.ask = None
        self.eating = self.plate
        self.plate = []
        self.motion = self.v.random_command_motion("etc", "EAT") or "eat1" #食べる動画（何本かあればくじ）
        self.unity.play(self.motion)
        self.hushed = False
        self.go("eat", now)
        return True

    def finished(self, motion, now): #Unity から「終わったよ」。食べる動画のものなら True
        if not self.busy() or motion != self.motion:
            return False
        self.ate(now)
        return True

    def ate(self, now): #食べ終わった。おなかと元気が戻り、ことばはコトハのからだに加わる
        self.v.finish_video(self.motion)
        for word in self.eating:
            self.memory.add(word["text"], word["lang"], word["feel"], word["grow"], word["future"])
        self.life.ate(self.eating, now) #短期記憶が、長期記憶（性格・思い出）に変わる
        print(f"(meal) 食べ終わった：{len(self.eating)}こ（からだは今日 {len(self.memory.messages)}こ）")
        self.eating = []
        self.next_people()
        self.go("normal", now)

    #----- 時間で進む -----

    def update(self, now): #0.1秒ごと。「ばいばい」のあと、食べるものがないと分かったら True（あいさつする）
        if self.given: #玉を手でわたされた
            self.given = False
            if self.plate:
                self.eat(now, "手で わたしてくれた")
        t = now - self.scene_start #食べ始めたあとで数える（前の場面の秒数で数えると、すぐ「食べ終わった」になる）
        if not self.busy():
            self.update_ask(now)
        if self.scene == "eat":
            if SOUND and not self.hushed and t >= SOUND_FROM:
                self.hush(now)
            if t >= EAT_MAX:
                print(f"(meal) Unity から返事がない：{self.motion}")
                self.ate(now)
        elif self.bye_at is not None:
            if self.plate:
                self.eat(now, "ばいばい")
            elif not self.pending(now) or now - self.bye_at >= BYE_WAIT:
                self.bye_at = None
                return True
        elif self.plate and now - self.last_near >= ALONE_EAT:
            self.eat(now, "だれもいなくなった")
        return False

    def hush(self, now): #年が進む音の間、耳を休ませる
        self.hushed = True
        message = {"type": "crying", "until": now + SOUND_SECONDS}
        try:
            self.ears.sendto(json.dumps(message).encode("utf-8"), EARS)
        except OSError: #耳がいなくても、食べるのは止めない
            pass

    #----- モニターへ -----

    def state(self, now): #/state に入れるもの
        return {
            "scene": self.scene,
            "scene_time": round(now - self.scene_start, 1), #その場面になってからの秒数
            "sound": SOUND, #年が進むときの音の大きさ
            "scene_limit": EAT_MAX if self.busy() else None,
            "near": self.is_near(now),
            "plate": list(self.plate),    #おさらのことば（古い順）
            "eating": list(self.eating),  #今食べていることば
            "plate_max": PLATE_MAX,
            "ask": {"text": self.ask["text"], "after": self.ask["after"]} if self.ask else None, #コトハが今聞いていること
            "asked": self.asked and self.ask is None, #100年後へのひとことを聞き終わった（玉をわたしてほしいとき）
            "heard": [{"id": h["id"], "text": h["text"] if h["show"] else "", "lang": h["lang"], "reply": h["reply"],
                       "reply_ago": round(now - h["reply_at"], 1)}
                      for h in self.heard
                      if (now - h["at"] < HEARD_SECONDS if h["reply"] is None else now - h["reply_at"] < REPLY_SECONDS)],
        }
