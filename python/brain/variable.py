EFFECTS = {
    #--------voice--------
    "kind_word": {"affection": +0.005, "tension": -0.005},
    "angar_word": {"affection": +0.005, "tension": -0.005},
    "loud": {"affection": -0.003, "tension": +0.01},
    #--------hand---------
    "pet": {"affection": +0.005, "tension": -0.005},
    "shake": {"affection": +0.005, "tension": -0.005},
    "good": {"affection": +0.005, "tension": -0.005},
    #--------face---------
    "smile": {"affection": +0.005, "tension": -0.005},
    "wink": {"affection": +0.003, "tension": +0.003},
    "eyes_closed": {"affection": +0.000, "tension": +0.000},
    "mouth_open": {"affection": 0.003, "tension": 0.003},
    "surprised": {"affection": +0.003, "tension": +0.003},
    "kiss": {"affection": +0.009, "tension": -0.005},
    "frown": {"affection": -0.009, "tension": +0.009},
    "returning": {"affection": +0.09, "tension": -0.009}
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
        self.face_position = None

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

    def apply(self, what):
        if what in EFFECTS:
            self.affection = add(self.affection, EFFECTS[what].get("affection", 0))
            self.tension = add(self.tension, EFFECTS[what].get("tension", 0))
        
        else:
            print("unknown EFFECT", what)