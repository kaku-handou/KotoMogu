EFFECTS = {
    "speech": {
        "kind_word": {"affection": +0.005, "tension": -0.005},
        "angry_word": {"affection": -0.005, "tension": +0.005},
        "loud": {"affection": -0.003, "tension": +0.01}
    },

    "hand": {
        "pet": {"affection": +0.005, "tension": -0.005},
        "shake": {"affection": +0.005, "tension": -0.005},
        "good": {"affection": +0.005, "tension": -0.005},
    },

    "expression": {
        "smile": {"affection": +0.005, "tension": -0.005},
        "wink": {"affection": +0.003, "tension": +0.003},
        "eyes_closed": {"affection": +0.000, "tension": +0.000},
        "surprised": {"affection": +0.003, "tension": +0.003},
        "kiss": {"affection": +0.009, "tension": -0.005},
        "frown": {"affection": -0.009, "tension": +0.009},
        "returning": {"affection": +0.09, "tension": -0.009}
    },

    "visitors": {
        "changes": {"affection": +0.005, "tension": +0.005},
    },

    "faces": {
        "changes": {"affection": +0.001, "tension": +0.001},
    },
}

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
        self.fullness = add(self.fullness, -0.001 * dt)

        if self.state == "awake":
            self.energy = add(self.energy, -0.01 * dt) #add while waking
            if self.energy <= 0:
                self.energy = 0
                self.state = "sleeping"

        elif self.state == "sleeping":
            self.sleep_time += dt
            if self.sleep_time >= 40:
                self.state = "waking"
            
        elif self.state == "waking":
            self.energy = add(self.energy, 0.1 * dt)
            if self.energy >= 1.0:
                self.energy = 1.0
                self.sleep_time = 0.0
                self.state = "awake"

    def apply(self, kind, what, times=1):
        if kind in EFFECTS and what in EFFECTS[kind]:
            self.affection = add(self.affection, EFFECTS[kind][what].get("affection", 0)*times)
            self.tension = add(self.tension, EFFECTS[kind][what].get("tension", 0)*times)
        
        else:
            print(f"unknown EFFECT: {kind}, {what}")