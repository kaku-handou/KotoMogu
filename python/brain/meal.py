#おさらとごはんの係（2026-12-19、新しい企画「みんなで育てるペット」）
#  コトハに話しかけたことばは、まず「おさら」にのる（まだ食べていないごはん）
#  次のときに、コトハがおさらのことばを食べる（eat1 の動画）
#    ・近くに人がいるときの「ばいばい」など（events.py の KEYWORDS["EAT"]）
#    ・近くにだれもいなくなって ALONE_EAT 秒たったとき（「ばいばい」を言わずに帰る人もいるため）
#    ・おさらが PLATE_MAX こでいっぱいになったとき
#  食べ終わると、ことばは「コトハのからだ」（memory.py の今日のことば）に加わって、ずっと残る
#  場面は normal（ふだん）→ eat（食べる）→ normal。brain.py は、届いたものをこの係に渡すだけ
import time

#秒数・数（会場で変えてよい）
EAT_MAX = 30        #食べる：Unity から「終わったよ」が来なくても、この秒数で食べ終わったことにする
LATE_JOIN = 6       #食べ始めてこの秒数の間に届いたことばも、いっしょに食べる（「かわいいね、ばいばい」の「かわいいね」は、AI の採点が少し遅れて届くため）
ALONE_EAT = 15      #近くにだれもいなくなって、この秒数たったら、おさらに残ったことばを食べる
PLATE_MAX = 8       #おさらにのる数。いっぱいになったら食べる（モニターのおさらの席も 8つ）
HEARD_SECONDS = 10  #聞こえたことばを、モニターに何秒出すか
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
        self.heard = []         #聞こえたことば（新しい順）{"text", "lang", "at"}
        self.last_near = time.time() #最後に近くに人が見えた時刻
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

    def note(self, text, lang, now): #聞こえたことばを覚える（モニターの「聞こえたよ」）
        self.heard = ([{"text": text, "lang": lang, "at": now}] + self.heard)[:HEARD_MAX]

    def offer(self, text, lang, feel, now): #コトハに向けたことば（AI が選んだもの）が届いた。おさらにのせる
        word = {"id": self.next_id, "text": text, "lang": lang, "feel": feel}
        self.next_id += 1
        if self.busy() and now - self.scene_start < LATE_JOIN:
            self.eating.append(word) #食べ始めたばかりなら、いっしょに食べる
            print(f"(meal) いっしょに食べる：{text}")
            return
        self.plate.append(word)
        print(f"(meal) おさらに のった（{len(self.plate)}こ）：{text}")
        if len(self.plate) >= PLATE_MAX:
            self.eat(now, "おさらが いっぱい")

    def eat(self, now, reason): #おさらのことばを食べ始める。ふだんで、眠っていないときだけ
        if self.busy() or self.v.state == "sleeping":
            return False
        print(f"(meal) 食べる：{reason}（{len(self.plate)}こ）")
        self.eating = self.plate
        self.plate = []
        self.motion = self.v.random_command_motion("etc", "EAT") or "eat1" #食べる動画（何本かあればくじ）
        self.unity.play(self.motion)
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
            self.memory.add(word["text"], word["lang"], word["feel"])
        self.life.ate(self.eating, now) #短期記憶が、長期記憶（性格・思い出）に変わる
        print(f"(meal) 食べ終わった：{len(self.eating)}こ（からだは今日 {len(self.memory.messages)}こ）")
        self.eating = []
        self.go("normal", now)

    #----- 時間で進む -----

    def update(self, now): #0.1秒ごと
        t = now - self.scene_start
        if self.scene == "eat":
            if t >= EAT_MAX:
                print(f"(meal) Unity から返事がない：{self.motion}")
                self.ate(now)
        elif self.plate and now - self.last_near >= ALONE_EAT:
            self.eat(now, "だれもいなくなった")

    #----- モニターへ -----

    def state(self, now): #/state に入れるもの
        return {
            "scene": self.scene,
            "scene_time": round(now - self.scene_start, 1), #その場面になってからの秒数
            "scene_limit": EAT_MAX if self.busy() else None,
            "near": self.is_near(now),
            "plate": list(self.plate),    #おさらのことば（古い順）
            "eating": list(self.eating),  #今食べていることば
            "plate_max": PLATE_MAX,
            "heard": [{"text": h["text"], "lang": h["lang"], "ago": round(now - h["at"], 1)}
                      for h in self.heard if now - h["at"] < HEARD_SECONDS],
        }
