import math
import random

EFFECTS = {
    "llm": { #LLM の採点（-1〜+1）× 自信（0.1〜1）にかける。「かわいいね」で約 +0.06、手の形 1回と同じくらい
        "llm_affection": {"affection": +0.1},
        "llm_tension": {"tension": +0.1}
    },

    "hand": {
        "Closed_Fist": {"affection": -0.08, "tension": +0.1},
        "Open_Palm": {"affection": +0.05, "tension": -0.05},
        "Pointing_Up": {"affection": +0.00, "tension": +0.05},
        "Thumb_Down": {"affection": -0.1, "tension": +0.1},
        "Thumb_Up": {"affection": +0.05, "tension": +0.05},
        "Victory": {"affection": +0.05, "tension": -0.05},
        "ILoveYou": {"affection": +0.1, "tension": -0.01},
    },

    "expression": {
        "smile": {"affection": +0.05, "tension": -0.05},
        "wink": {"affection": +0.03, "tension": +0.03},
        "eyes_closed": {"affection": +0.00, "tension": +0.00},
        "surprised": {"affection": +0.03, "tension": +0.03},
        "kiss": {"affection": +0.09, "tension": -0.05},
        "frown": {"affection": -0.09, "tension": +0.09},
        "returning": {"affection": +0.09, "tension": -0.09}
    },

    "visitors": {
        "changes": {"affection": +0.05, "tension": +0.05},
    },

    "faces": {
        "changes": {"affection": +0.01, "tension": +0.01},
    },

    "together": { #2人以上でいっしょに来てくれた（brain.py の TOGETHER_HOLD）。コトハがいちばん喜ぶ
        "start": {"affection": +0.15, "tension": -0.1},
    },
}

#反応のくじ。重み = base + Σ 係数 ×（今の値 − 0.5）。マイナスになったら 0
#  今の状態（affection など）だけでなく、性格（trust 信頼・sociability 人なつっこさ・curiosity 好奇心・caution 慎重さ）でも変わる
#  wary は、ひどいことばを聞いたばかりのとき 1.0（ふだんは 0.5）
SHY = {"base": 0.6, "trust": -5, "caution": +1, "wary": +4}                 #人になれていないほど、ひかえめ
JOY = {"base": 0.8, "affection": +1, "tension": -0.2, "energy": +1, "fullness": +0.5, "trust": +3, "wary": -2} #なつくほど、跳んで喜ぶ
HELLO = {"base": 1, "affection": +0.5, "tension": -0.2, "energy": +0.5, "sociability": +1}
YES = {"base": 1}                                                          #たのまれたこと。だいたいやってくれる
NOPE = {"base": 0.4, "trust": -2, "energy": -1, "wary": +2}                  #なついていない・眠い・ひどいことばのあとは、たまに首をふる
NO = {"base": 0, "affection": -2, "tension": +0.5, "energy": -0.5, "fullness": -0.5, "trust": -1}

COMMAND_MOTIONS = {
    "hand": {
        "Closed_Fist": {
            "REJECT": {}
        },
        "Thumb_Down": {
            "REJECT": {}
        },
        "Open_Palm": {"SALUT": HELLO, "JUMP": JOY, "SHY": SHY, "REJECT": NO},
        "Thumb_Up": {"SALUT": HELLO, "JUMP": JOY, "SHY": SHY, "REJECT": NO},
        "Victory": {"SALUT": HELLO, "JUMP": JOY, "SHY": SHY, "REJECT": NO},
        "ILoveYou": {"SALUT": HELLO, "JUMP": JOY, "SHY": SHY},
        "Pointing_Up": {"CURIOUS": {"base": 1, "curiosity": +3, "energy": +0.5}, "JUMP": JOY, "SHY": SHY, "REJECT": NO},
    },

    "etc": {

        #--- ことば（events.py の KEYWORDS と、AI の採点）---
        "PRAISED": {"oui": {"base": 1, "trust": +1}, "LISTEN": {"base": 0.8, "trust": +1}, "JUMP": JOY, "SHY": SHY},      #かわいい・やさしいことば
        "WARMED": {"LISTEN": {"base": 1}, "JUMP": JOY},                             #羽を押して、ことばに ぬくもりをおくってくれた（モニター）
        "GREETED": {"SALUT": HELLO, "LISTEN": {"base": 0.5, "curiosity": +1}, "JUMP": JOY, "SHY": SHY},                       #こんにちは
        "FLYING": {                                                                 #飛んで
            "fly": {"base": 1.2, "trust": +2, "energy": +1, "curiosity": +1},
            "jumpV3": {"base": 0.5},
            "non": {"base": 0, "trust": -2, "energy": -1, "wary": +2},
        },
        "HURT": {"non": {}, "SHY": {}, "lieDownStart": {}},                         #ひどいことば

        #--- たのまれたこと（events.py の KEYWORDS。YES は、足して 3 くらいになるようにそろえる）---
        "DO_JUMP": {"jumpV1": YES, "jumpV2": YES, "jumpV3": YES, "non": NOPE},
        "DO_FLAP": {"flap": {"base": 3}, "non": NOPE},
        "DO_DANCE": {"danceLittle": {"base": 1.5}, "danceGroovy": {"base": 1.5}, "non": NOPE},
        "DO_SIT": {"sitV1": YES, "sitV2": YES, "sitV3": YES, "non": NOPE},
        "DO_LIE": {"lieDownStart": {"base": 3}, "non": NOPE},
        "DO_ROLL": {"rollBack": {"base": 3}, "non": NOPE},
        "DO_DEAD": {"die": {"base": 1.5}, "dieJump": {"base": 1.5}},
        "DO_BOW": {"bow": {}},
        "DO_TAIL": {"tailBiteV1": {"base": 1.5}, "tailBiteV2": {"base": 1.5}, "non": NOPE},
        "DO_SNIFF": {"sniffWing": {}},
        "DO_SCRATCH": {"scratchV1": {}, "scratchV2": {}},
        "DO_YES": {"oui": {}},
        "DO_NO": {"non": {}},
        "DO_SULK": {"sulkV1": {}, "sulkV2": {}},
        "DO_PLAY": {"waku": {"base": 2}, "flap": {"base": 0.5}, "danceLittle": {"base": 0.5}, "non": NOPE},
        "DO_LISTEN": {"happyEar": {}, "listen": {}},

        #--- できごと ---
        "WELCOME": {                                                                #人が来た
            "SALUT": HELLO,
            "JUMP": {"base": 0.3, "trust": +3, "loneliness": +1.5, "energy": +0.5},
            "SHY": SHY,
        },
        "BORED": {"scratchV1": {}, "scratchV2": {}, "sitV2": {}, "non": {}},        #同じ手ばかりで、あきた
        "RECALL": {"oui": {}, "greet": {}, "sitV1": {}},                            #もらったことばを思い出した

        #--- 気持ち ---
        "SHY": {"scratchV1": {}, "sitV3": {}, "bow": {}},
        "CURIOUS": {"oui": {}, "jumpV3": {}, "tailBiteV1": {}, "tailBiteV2": {}, "sniffWing": {}},
        "LISTEN": {"happyEar": {}, "listen": {}},                                   #うれしそうに聞く

        "REJECT": {
            "non": {},
            "SCRATCH": {},
            "lieDownStart": {},
            "MEURS": {},
            "SULK": {}
        },

        "JUMP": {
            "jumpV1": {},
            "jumpV2": {},
            "jumpV3": {},
            "fly": {"energy": +0.5, "trust": +1},
            "danceLittle": {},
            "danceGroovy": {"energy": +0.5, "trust": +1},
            "waku": {},
            "flap": {}
        },

        "SALUT": {
            "greet": {},
            "bow": {"energy": -0.5, "trust": -0.5}
        },

        "SULK": { #後ろを向いて、すねる（約17秒。途中で話しかけたり手を出したりすれば、そちらに反応する）
            "sulkV1": {},
            "sulkV2": {}
        },

        "MEURS": { #死んだふり（笑ってもらうため）
            "die": {},
            "dieJump": {}
        },

        "SCRATCH": {
            "scratchV1": {},
            "scratchV2": {}
        },

        "EAT": { #食べる動画。増やしたら、ここと VIDEOS に足す
            "eat1": {}
        }
    }
}


#動画の名前と、流し終わったときの変化
#動画は unity/Kotomogu/Assets/StreamingAssets/videos の MP4（ファイル名から .mp4 を取ったものが名前）
VIDEOS = {
    "eat1": {"fullness": +1.0, "energy": +1.0}, #ことばを食べると、おなかも元気もいっぱいになる（人が多い日ほど元気）
}

IDLE_MOTIONS = {
    "scratchV1": {"base": 0.5, "tension": +1.5, "energy": -1.5, "caution": +1},
    "scratchV2": {"base": 0.5, "tension": +1.5, "energy": -1.5, "caution": +1},
    "greet": {"base": 0.5, "affection": +1.5, "tension": -1.2, "sociability": +2},
    "jumpV1": {"base": 0.5, "energy": +1.5, "fullness": +1.5, "loneliness": -1},
    "jumpV2": {"base": 0.5, "energy": +1.5, "fullness": +1.5, "loneliness": -1},
    "jumpV3": {"base": 0.5, "energy": +1.5, "fullness": +1.5, "curiosity": +2},
    "sitV1": {"base": 0.5, "energy": -1.5, "fullness": -1.5, "loneliness": +1},
    "sitV2": {"base": 0.5, "energy": -1.5, "fullness": -1.5, "loneliness": +1},
    "sitV3": {"base": 0.5, "energy": -1.5, "fullness": -1.5, "loneliness": +1},
    "lieDownStart": {"base": 0.5, "energy": -1.5, "fullness": -3, "loneliness": +2},
    "fly": {"base": 0.5, "energy": +2, "fullness": +2, "curiosity": +2},
    "tailBiteV1": {"base": 0.3, "energy": +1, "curiosity": +2},
    "tailBiteV2": {"base": 0.3, "energy": +1, "curiosity": +2},
    "sniffWing": {"base": 0.3, "curiosity": +2, "caution": +1},
    "inspectWing": {"base": 1.5, "curiosity": +2, "caution": +1},
    "rollBack": {"base": 1.5, "energy": -0.5, "tension": -1.5, "loneliness": +1},
}

#長いので、近くにだれもいないときだけする動き（約17秒と約21秒）
ALONE_MOTIONS = {"inspectWing", "rollBack"}

#くじの重みに使う値（今の状態 5つ・性格 4つ・wary）
variables_list = [
    "affection", "tension", "energy", "fullness", "loneliness",
    "trust", "sociability", "curiosity", "caution",
    "wary",
]

#さみしさ：だれもいないと上がり、人が来ると下がる。人なつっこいほど、早くさみしくなる
LONELY_UP = 1 / 400   #1秒に上がる量（× 0.5〜1.5）。ふつうは 7〜8分でいっぱい
LONELY_DOWN = 1 / 20  #人がいるとき、1秒に下がる量

#性格が「ふだんの気分」を決める：気分の戻り先が、0.5 から最大 ±0.15 ずれる
HOME = {"affection": ("trust", 0.3), "tension": ("caution", 0.3)}

fullness_times = 0.001
energy_times = 0.001
waking_times = 0.2
probability = 0.5

#眠り方：エネルギーが 0 になっても（眠くても）、近くに人がいる間は起きている
#だれもいない時間が SLEEP_ALONE 秒続いたら眠る。眠っている間に人が来たら起きる（来たら気づく）
SLEEP_ALONE = 60   #だれもいない時間がこの秒数続いたら眠る
SLEEP_SECONDS = 40 #だれも来なければ、この秒数眠って起きる

#気分の波（だれもいなくても、愛情と緊張がゆっくり揺れる）
#来場者の働きかけは「気分の中心」を動かし、本当の値は中心のまわりを波で回る
#大きさは来場者1回分（0.05〜0.1）と同じくらい。大きくしすぎると、働きかけが波に埋もれる
MOOD_WAVE = {
    "affection": {"size": 0.08, "period": 30}, #size：中心から何まで揺れるか　period：1周の秒数
    "tension": {"size": 0.08, "period": 45},   #愛情とずらして、同じ輪をくり返さないようにする
}

#気分の中心は、だれも働きかけなければ、ゆっくり 0.5（ふつう）に戻る。この秒数で半分戻る
#戻らないと、良いことが積み重なるだけで、愛情が 10分ほどで端（1.0）にはりついて動かなくなる
#短いほど元気に動くが、早く忘れる（コトハの気分は「最近の人たちの接し方」で決まる）
MOOD_RETURN = 180

def add(value, amount):
    value += amount
    if value > 1:
        value = 1
    if value < 0:
        value = 0
    return value

class Variable: #KOTOHAのステータスの設計図
    def __init__(self): #コンストラクタ
        self.affection = 0.5
        self.tension = 0.5
        self.center = {"affection": 0.5, "tension": 0.5} #気分の中心（来場者の働きかけで動く）
        self.energy = 1.0
        self.fullness = 1.0
        self.state = "awake"
        self.sleep_time = 0.0
        self.time = 0.0
        self.near = False      #近くに人がいるか（brain が顔の位置から決める）
        self.alone_time = 0.0  #だれもいない時間が何秒続いているか
        self.loneliness = 0.0
        self.nature = {"trust": 0.5, "sociability": 0.5, "curiosity": 0.5, "caution": 0.5} #性格。life.py が本物に入れかえる
        self.route = ()        #最後の反応のくじの道すじ（例：("Victory", "JUMP")）。鳴き声を選ぶのに使う（cry.py）
        self.wary = 0.5        #ひどいことばを聞いたばかりのとき 1.0（brain が決める）

    def wave(self): #中心に波を足して、本当の値を決める
        for key, w in MOOD_WAVE.items():
            value = add(self.center[key], w["size"] * math.sin(2 * math.pi * self.time / w["period"]))
            setattr(self, key, value)

    def now(self): #くじに使う、今の値の全部
        return {"affection": self.affection, "tension": self.tension, "energy": self.energy, "fullness": self.fullness,
                "loneliness": self.loneliness, "wary": self.wary, **self.nature}

    def feel(self, affection=0.0, tension=0.0, loneliness=0.0): #気分を直接動かす（思い出したとき）
        self.center["affection"] = add(self.center["affection"], affection)
        self.center["tension"] = add(self.center["tension"], tension)
        self.loneliness = add(self.loneliness, loneliness)
        self.wave()

    def to_save(self): #life.py が保存する、今の状態
        return {"affection": self.center["affection"], "tension": self.center["tension"], "energy": self.energy,
                "fullness": self.fullness, "loneliness": self.loneliness}

    def restore(self, state): #brain が止まって起動し直したとき、元の状態に戻す
        value = lambda key, x: add(float(state.get(key, x)), 0)
        self.center = {"affection": value("affection", 0.5), "tension": value("tension", 0.5)}
        self.energy, self.fullness = value("energy", 1), value("fullness", 1)
        self.loneliness = value("loneliness", 0)
        self.wave()

    def update(self, dt):
        self.time += dt
        back = 1 - 0.5 ** (dt / MOOD_RETURN) #この dt の間に、0.5 までの残りの何割を戻すか
        for key in self.center:
            nature, size = HOME[key]
            home = 0.5 + (self.nature[nature] - 0.5) * size #性格で決まる「ふだんの気分」
            self.center[key] += (home - self.center[key]) * back
        self.wave()
        self.fullness = add(self.fullness, -fullness_times * dt)
        self.alone_time = 0.0 if self.near else self.alone_time + dt
        if self.near:
            self.loneliness = add(self.loneliness, -LONELY_DOWN * dt)
        elif self.state == "awake":
            self.loneliness = add(self.loneliness, LONELY_UP * (0.5 + self.nature["sociability"]) * dt)

        if self.state == "awake":
            self.energy = add(self.energy, -energy_times * dt) #add while waking
            if self.energy <= 0 and self.alone_time >= SLEEP_ALONE: #眠いだけでは眠らない。だれもいない時間が続いたら眠る
                self.state = "sleeping"

        elif self.state == "sleeping":
            self.sleep_time += dt
            if self.near or self.sleep_time >= SLEEP_SECONDS: #人が来たら起きる
                self.state = "waking"
            
        elif self.state == "waking":
            self.energy = add(self.energy, waking_times * dt)
            if self.energy >= 1.0:
                self.energy = 1.0
                self.sleep_time = 0.0
                self.state = "awake"

    def apply(self, kind, what, times=1):
        if kind in EFFECTS and what in EFFECTS[kind]:
            for key in MOOD_WAVE: #動かすのは中心。波はそのまま続く
                amount = EFFECTS[kind][what].get(key, 0) * times
                if key == "affection" and amount > 0: #人を信じているほど、やさしさがよく届く
                    amount *= 0.7 + 0.6 * self.nature["trust"]
                if key == "tension" and amount > 0:   #慎重なほど、こわがる
                    amount *= 0.7 + 0.6 * self.nature["caution"]
                self.center[key] = add(self.center[key], amount)
            self.wave()

        else:
            print(f"(variable) unknown EFFECTS: {what}, {kind}")

    def finish_video(self, name): #動画を流し終わったときの変化
        for key, amount in VIDEOS[name].items():
            if key in MOOD_WAVE: #愛情・緊張は中心を動かす
                self.center[key] = add(self.center[key], amount)
            else:
                setattr(self, key, add(getattr(self, key), amount))
        self.wave()

    def random_idle_motion(self):
        tmp_dict = {}
        now = self.now()
        for mot, pro in IDLE_MOTIONS.items():
            if self.near and mot in ALONE_MOTIONS:
                continue
            tmp = 0
            for v in variables_list:
                tmp += pro.get(v, 0) * (now[v] - 0.5)
            tmp_dict[mot] = max(0.3, pro.get("base", 0.5) + tmp)

        keys = list(tmp_dict.keys())
        values = list(tmp_dict.values())

        move_bool = random.random() < probability
        if move_bool is False:
            return None
        else:
            motion = random.choices(keys, values)[0]
            print(f'(variable) IDLE: {motion}, {tmp_dict.get(motion, 0)}')
            return motion


    def random_command_motion(self, kind, what, route=()):
        self.route = route + (what,)
        if kind in COMMAND_MOTIONS and what in COMMAND_MOTIONS[kind]:
            tmp_dict = {}
            now = self.now()
            for mot, pro in COMMAND_MOTIONS[kind][what].items():
                tmp = 0
                for v in variables_list:
                    tmp += pro.get(v, 0) * (now[v] - 0.5)

                tmp_dict[mot] = max(0, pro.get("base", 0.5) + tmp)

            keys = list(tmp_dict.keys())
            values = list(tmp_dict.values())

            #どの動きの重みも 0 のときは、何もしない（くじを引くとエラーで brain が止まる）
            #例：眠くて・おなかがすいて・愛情が低いときの ILoveYou
            if sum(values) <= 0:
                print(f'(variable) COMMAND: {what} はどの動きも重み 0 なので、何もしない')
                return None

            motion = random.choices(keys, values)[0]

            if motion.isupper():
                motion = self.random_command_motion("etc", motion, self.route)

            print(f'(variable) COMMAND: {motion}, {tmp_dict.get(motion, 0)}')
            return motion


        else:
            print(f"(variable) unknown EFFECTS: {what}, {kind}")
