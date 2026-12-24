#鳴き声を選ぶ係。反応に合った鳴き声の種類を決めて、Unity に「鳴いて」と頼む
#  音を流すのと、口を動かすのは Unity（VoicePlayer.cs）。口の形も、種類ごとに Unity が決めている
#    happy うれしい・楽しい（Dの形）　sad かなしい・howl 遠吠え（Oの形）　cold そっけない（Vの形）
#    idle ひとりごと・sleep 寝息（口は動かない。どちらも、近くにだれもいないときだけ）
#  鳴いている間は耳（voice.py）が休んで、来場者の声を聞けない。だから、鳴きすぎないように間をあける
#  音の足し方：unity/Kotomogu/Assets/StreamingAssets/voices に happy_1.wav のように入れるだけ
#    今の声は、KotoMogu/voice の録音を tools/cut_voices.py で短く切ったもの

import random

CRY_WAIT = 4        #一度鳴いたら、この秒数は鳴かない（手を次々変えられても、耳がふさがり続けないように）

#遠吠え：だれもいなくて、さみしいときだけ（近くに人がいるときに長く鳴くと、その人の声を聞けない）
HOWL_LONELY = 0.25  #さみしさがこれより上のとき（life.py の RECALL_LONELY より少し下。遠吠えしてから、もらったことばを思い出す）
HOWL_ALONE = 20     #だれもいない時間が、この秒数より長いとき
HOWL_WAIT = 180     #一度遠吠えしたら、この秒数はしない

#ひとりごと：近くにだれもいないとき、ときどき鳴いて、通りかかった人に気づいてもらう（人の前で鳴くと、その人の話が途切れる）
IDLE_ALONE = 20       #だれもいない時間が、この秒数より長いとき
IDLE_WAIT = (45, 75)  #最後に鳴いてから、この秒数（この間でくじ）あける

HAPPY = {"DO_JUMP", "DO_FLAP", "DO_DANCE", "DO_PLAY"} #たのまれて、うれしい声を出すもの（variable.py の COMMAND_MOTIONS）

SLEEP_WAIT = (4, 7)   #眠っている間、この秒数（この間でくじ）おきに寝息をたてる。人が来たら、次は鳴らさない

class Cry:
    def __init__(self, v, unity, life):
        self.v = v
        self.unity = unity
        self.life = life
        self.last = 0.0      #最後に鳴いた時刻
        self.last_howl = 0.0
        self.idle_wait = random.uniform(*IDLE_WAIT)
        self.next_breath = None #次の寝息の時刻。起きている間は None

    def kind(self, route, motion): #反応のくじの道すじ（例：("Victory", "JUMP")）から、鳴き声の種類を決める。鳴かないときは None
        if "HURT" in route: #ひどいことばを言われた
            return "sad"
        if "SHY" in route: #はずかしがっているだけ。鳴かない（V の口だと、冷たく見える）
            return None
        if "REJECT" in route or "BORED" in route or motion == "non": #いやがる・あきた
            return "cold"
        if "JUMP" in route or "PRAISED" in route or "WARMED" in route or "FLYING" in route or any(r in HAPPY for r in route): #喜ぶ・ほめられた・楽しいことをたのまれた
            return "happy"
        if "SALUT" in route and self.life.stage() == 2: #あいさつ。なついている人にだけ鳴く
            return "happy"
        return None

    def react(self, route, motion, now): #反応の動きをした
        kind = self.kind(route, motion)
        if kind is not None and now - self.last >= CRY_WAIT:
            self.go(kind, now)

    def update(self, now, free): #0.1秒ごと。free は、動画の途中でも食べている途中でもないとき
        v = self.v
        if v.state == "sleeping" and not v.near:
            if self.next_breath is None: #眠り始めた。体が寝ころぶまで少し待つ
                self.next_breath = now + SLEEP_WAIT[0]
            elif now >= self.next_breath: #self.last は変えない（起きてすぐ、あいさつの声が出せるように）
                self.next_breath = now + random.uniform(*SLEEP_WAIT)
                self.unity.cry("sleep")
            return
        self.next_breath = None

        if (free and v.state == "awake" and not v.near and v.alone_time >= HOWL_ALONE and v.loneliness >= HOWL_LONELY
                and now - self.last_howl >= HOWL_WAIT and now - self.last >= CRY_WAIT):
            self.last_howl = now
            self.go("howl", now)
        elif (free and v.state == "awake" and not v.near and v.alone_time >= IDLE_ALONE
                and now - self.last >= self.idle_wait):
            self.idle_wait = random.uniform(*IDLE_WAIT)
            self.go("idle", now)

    def go(self, kind, now):
        self.last = now
        self.unity.cry(kind)
        print(f"(cry) 鳴く：{kind}")
