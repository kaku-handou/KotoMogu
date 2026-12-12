import random

EFFECTS = {
    "llm": {
        "llm_affection": {"affection": +0.01},
        "llm_tension": {"tension": +0.01}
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
}

IDLE_MOTIONS = {
    "scratchV1": {"base": 0.5, "affection": 0, "tension": +1.5, "energy": -1.5, "fullness": 0},
    "scratchV2": {"base": 0.5, "affection": 0, "tension": +1.5, "energy": -1.5, "fullness": 0},
    "greet": {"base": 0.5, "affection": +1.5, "tension": -1.2, "energy": 0, "fullness": 0},
    "jumpV1": {"base": 0.5, "affection": 0, "tension": 0, "energy": +1.5, "fullness": +1.5},
    "jumpV2": {"base": 0.5, "affection": 0, "tension": 0, "energy": +1.5, "fullness": +1.5},
    "jumpV3": {"base": 0.5, "affection": 0, "tension": 0, "energy": +1.5, "fullness": +1.5},
    "sitV1": {"base": 0.5, "affection": 0, "tension": 0, "energy": -1.5, "fullness": -1.5},
    "sitV2": {"base": 0.5, "affection": 0, "tension": 0, "energy": -1.5, "fullness": -1.5},
    "sitV3": {"base": 0.5, "affection": 0, "tension": 0, "energy": -1.5, "fullness": -1.5},
    "lieDownStart": {"base": 0.5, "affection": 0, "tension": 0, "energy": -1.5, "fullness": -3},
    "fly": {"base": 0.5, "affection": 0, "tension": 0, "energy": +2, "fullness": +2},
}

variables_list = [
    "affection",
    "tension",
    "energy",
    "fullness"
]

fullness_times = 0.001
energy_times = 0.001
waking_times = 0.2
probability = 0.5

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
        self.energy = 1.0
        self.fullness = 1.0
        self.state = "awake"
        self.sleep_time = 0.0
        self.time = 0.0

    def update(self, dt):
        self.time += dt
        self.fullness = add(self.fullness, -fullness_times * dt)

        if self.state == "awake":
            self.energy = add(self.energy, -energy_times * dt) #add while waking
            if self.energy <= 0:
                self.energy = 0
                self.state = "sleeping"

        elif self.state == "sleeping":
            self.sleep_time += dt
            if self.sleep_time >= 40:
                self.state = "waking"
            
        elif self.state == "waking":
            self.energy = add(self.energy, waking_times * dt)
            if self.energy >= 1.0:
                self.energy = 1.0
                self.sleep_time = 0.0
                self.state = "awake"

    def apply(self, kind, what, times=1):
        if kind in EFFECTS and what in EFFECTS[kind]:
            self.affection = add(self.affection, EFFECTS[kind][what].get("affection", 0)*times)
            self.tension = add(self.tension, EFFECTS[kind][what].get("tension", 0)*times)

        else:
            print(f"unknown EFFECTS: {what}, {kind}")

    def random_motion(self):
        probability_motions = {}
        now = {"affection": self.affection, "tension": self.tension, "energy": self.energy, "fullness": self.fullness}
        for mot, pro in IDLE_MOTIONS.items():
            tmp = 0
            for v in variables_list:
                tmp += pro.get(v, 0) * (now.get(v, 0) - 0.5)
            probability_motions[mot] = max(0.3, pro.get("base", 0.5) + tmp)

        keys = list(probability_motions.keys())
        values = list(probability_motions.values())

        move_bool = random.random() < probability
        if move_bool is False:
            return None
        else:
            motion = random.choices(keys, values)[0]
            print(motion, probability_motions.get(motion, 0))
            return motion