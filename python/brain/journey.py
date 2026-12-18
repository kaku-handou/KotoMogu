#旅立ちの係（来場者のことばを、100年後へ運ぶ流れ）
#場面は次の順に進む。brain.py は、届いたものをこの係に渡すだけ
#  normal（ふだん）→ listen（聞く）→ confirm（確かめる）→ eat（食べる）→ future（未来へ）→ return（戻る）→ normal
#  聞く・確かめるの間は、やめてふだんに戻ることがある。食べるから先は、最後まで続ける
import time

#秒数（会場で変えてよい）
INVITE_AFTER = 30   #近くに人がいてこの秒数たったら、1回だけ誘う（同じ人には1回だけ）
LISTEN_WAIT = 20    #聞く：この秒数話さなければ、やめる
CONFIRM_WAIT = 30   #確かめる：この秒数何もしなければ、やめる
GONE_WAIT = 5       #聞く・確かめるの間に、近くの人が見えなくなってこの秒数たったら、やめる
EAT_MAX = 30        #食べる：Unity から「終わったよ」が来なくても、この秒数で次へ
FUTURE_SECONDS = 25 #未来へ：モニターで玉がのぼる（7秒）→ 研究所の動画 → 群れに加わる（3秒）。本物の動画が届いたら「7 ＋ 動画の長さ ＋ 3」にする（今は 15秒の動画のつもりの仮の値）
RETURN_SECONDS = 5  #戻る：その人の玉を「あなたのことば」として光らせる
GREET_AFTER = 1.2   #戻る：コトハが舞台にぽんと現れて（Unity の Departure、0.8秒）この秒数たったら、あいさつの動き
GREET_MOTION = "greet"
FLY_MOTION = "fly1"  #未来へ：羽ばたいて飛び立つ AI 動画（Unity の videos/fly1.mp4）。なければ、コトハが小さくなって消える
LEAVE_SECONDS = 10  #近くの人がこの秒数いなかったら、次に来るのは別の人とみなす（また誘ってよい）
HEARD_SECONDS = 10  #聞こえたことばを、モニターに何秒出すか
HEARD_MAX = 5       #聞こえたことばを、いくつまで覚えるか

BUSY = ("eat", "future", "return") #旅立ちの途中。ほかの働きかけは受けない


class Journey:
    def __init__(self, v, unity, memory):
        self.v = v              #コトハの気分（variable.py）
        self.unity = unity      #Unity に動きを送る係
        self.memory = memory    #今日のことばを覚える係
        self.scene = "normal"
        self.scene_start = time.time()
        self.draft = None       #確かめ中の文 {"text": "...", "lang": "ja"}
        self.sent = None        #いちばん最近送ったことば（memory.py の1行と同じ形）
        self.eating = None      #今流している食べる動画の名前
        self.heard = []         #聞こえたことば（新しい順）{"text", "lang", "at"}
        self.near_since = None  #今の人が近くに来た時刻
        self.last_near = 0.0    #最後に近くに人が見えた時刻
        self.invited = False    #今の人を、もう誘ったか（自分から始めたときも含む）
        self.greeted = False    #戻ったあいさつを、もうしたか

    def go(self, scene, now):
        self.scene = scene
        self.scene_start = now
        print(f"(journey) 場面：{scene}")
        if scene == "future":
            self.unity.play(FLY_MOTION)          #羽ばたいて 2127年へ飛び立つ動画
            self.unity.set_bool("away", True)   #動画のあと、舞台にコトハがいないようにする
        elif scene == "return":
            self.unity.set_bool("away", False)  #コトハが舞台にぽんと戻る
            self.greeted = False

    def busy(self): #食べる・未来へ・戻るの途中
        return self.scene in BUSY

    def is_near(self, now): #今、近くに人が見えているか（顔の位置は 0.1秒ごとに届く）
        return now - self.last_near < 1.0

    #----- 届いたもの -----

    def see(self, visitors, now): #顔の位置が届いた。visitors は近くにいる人の数
        if visitors <= 0:
            return
        if self.near_since is None or now - self.last_near >= LEAVE_SECONDS:
            self.near_since = now #新しい人が来た
            self.invited = False
        self.last_near = now

    def note(self, text, lang, now): #聞こえたことばを覚える（モニターの「聞こえたよ」）
        self.heard = ([{"text": text, "lang": lang, "at": now}] + self.heard)[:HEARD_MAX]

    def start(self, now, reason): #聞く場面を始める。ふだんのときだけ
        if self.scene != "normal":
            return False
        self.invited = True
        self.draft = None
        print(f"(journey) 始める：{reason}")
        self.go("listen", now)
        return True

    def hear(self, text, lang, now): #聞く・確かめるの間に話したことばは、メッセージの下書きになる（言い直すと置きかわる）
        if self.scene not in ("listen", "confirm"):
            return False
        self.draft = {"text": text, "lang": lang}
        print(f"(journey) 下書き：{text}（{lang}）")
        self.go("confirm", now) #待ち時間も数え直す
        return True

    def send(self, now): #確かめる場面で、手のひら・モニターのボタン。ことばを覚えて、食べる
        if self.scene != "confirm" or self.draft is None:
            return False
        self.sent = self.memory.add(self.draft["text"], self.draft["lang"])
        print(f"(journey) 送った：今日{self.sent['no']}こ目「{self.sent['text']}」")
        self.draft = None
        self.eating = self.v.random_command_motion("etc", "EAT") or "eat1" #食べる動画（何本かあればくじ）
        self.unity.play(self.eating)
        self.go("eat", now)
        return True

    def cancel(self, now, reason): #聞く・確かめるをやめて、ふだんに戻る
        if self.scene not in ("listen", "confirm"):
            return False
        print(f"(journey) やめる：{reason}")
        self.draft = None
        self.go("normal", now)
        return True

    def finished(self, motion, now): #Unity から「終わったよ」。食べる動画のものなら True
        if self.scene != "eat" or motion != self.eating:
            return False
        self.ate(now)
        return True

    def ate(self, now): #食べ終わった。満腹度などを変えて、未来へ
        self.v.finish_video(self.eating)
        self.go("future", now)

    #----- 時間で進む -----

    def update(self, now, ready): #0.1秒ごと。ready：誘ってよいか（動画の途中・眠っているときは誘わない）
        t = now - self.scene_start
        if self.scene == "normal":
            if (ready and not self.invited and self.is_near(now)
                    and self.near_since is not None and now - self.near_since >= INVITE_AFTER):
                self.start(now, f"近くに {INVITE_AFTER}秒いた")

        elif self.scene in ("listen", "confirm"):
            wait = LISTEN_WAIT if self.scene == "listen" else CONFIRM_WAIT
            if t >= wait:
                self.cancel(now, "時間切れ")
            elif now - max(self.last_near, self.scene_start) >= GONE_WAIT: #話している間は、いるものとする
                self.cancel(now, "近くの人が見えなくなった")

        elif self.scene == "eat":
            if t >= EAT_MAX:
                print(f"(journey) Unity から返事がない：{self.eating}")
                self.ate(now)

        elif self.scene == "future":
            if t >= FUTURE_SECONDS:
                self.go("return", now)

        elif self.scene == "return":
            if t >= GREET_AFTER and not self.greeted:
                self.greeted = True
                self.unity.play(GREET_MOTION)  #「ただいま」のあいさつ
            if t >= RETURN_SECONDS:
                self.go("normal", now)

    #----- モニターへ -----

    def limit(self): #今の場面が最長で何秒か
        return {"listen": LISTEN_WAIT, "confirm": CONFIRM_WAIT, "eat": EAT_MAX,
                "future": FUTURE_SECONDS, "return": RETURN_SECONDS}.get(self.scene)

    def state(self, now): #/state に入れるもの
        return {
            "scene": self.scene,
            "scene_time": round(now - self.scene_start, 1), #その場面になってからの秒数
            "scene_limit": self.limit(), #その場面の長さ（モニターの残り時間の線に使う）。ふだんは None
            "draft": self.draft,
            "sent": self.sent,
            "near": self.is_near(now),
            "heard": [{"text": h["text"], "lang": h["lang"], "ago": round(now - h["at"], 1)}
                      for h in self.heard if now - h["at"] < HEARD_SECONDS],
        }
