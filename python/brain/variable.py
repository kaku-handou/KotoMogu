def increase(value, amount):
    value += amount
    if value > 1:
        value = 1
    return value

def decrease(value, amount):
    value -= amount
    if value < 0:
        value = 0
    return value

class Variable: #KOTOHAのステータスの設計図
    def __init__(self): #コンストラクタ
        self.fullness = 0.5
        self.affection = 0.5
        self.energy = 1.0
        self.state = "awake"
        self.sleep_time = 0.0
        self.time = 0.0

    def update(self, dt):
        self.time += dt
        self.fullness = decrease(self.fullness, 0.001 * dt)

        if self.state == "awake":
            if self.energy > 0.5:
                speed = 0.01
            else:
                speed = 0.03

            self.energy = decrease(self.energy, speed * dt) #decrease while waking
            if self.energy <= 0:
                self.energy = 0
                self.sleep_time = 0
                self.state = "sleeping"

        elif self.state == "sleeping":
            self.sleep_time += dt
            if self.sleep_time >= 20:
                self.state = "waking"
            
        elif self.state == "waking":
            self.energy = increase(self.energy, 0.1 * dt)
            if self.energy >= 1.0:
                self.energy = 1.0
                self.state = "awake"

v = Variable()

while v.time < 600:
    v.update(1)
    print(v.sleep_time, v.energy, v.state)