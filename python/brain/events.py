#コトハが受け取る出来事と、出せる動きの一覧
#入力物 perception->brain : Speech, Hand, Face
#入力物 unity->brain      : Finished
#出力物 brain->unity      : ACTIONS（動きの名前）
#pythonのdataclassで型を作る

from dataclasses import dataclass


# ===== perception -> brain =====

@dataclass
class Speech:
    text: str      #認識されたtext
    lang: str = "" #ja, enなど


@dataclass
class Hand:
    gesture: str   #手の形 "open", "fist" など


@dataclass
class Face:
    x: float                    #画面の左右の位置 0.0(左)〜1.0(右)
    y: float                    #画面の上下の位置 0.0(上)〜1.0(下)
    expression: str = "neutral" #表情 "smile", "angry", "surprised" など


# ===== unity -> brain =====

@dataclass
class Finished:
    action: str    #終わった動きの名前 "greet" など


# ===== brain -> unity =====

#Animator にある動きの名前（Kotomogu.controller のステート名と同じにする）
ACTIONS = {
    "idle",
    "greet",
    "bow",
    "oui",
    "non",
    "fly",
    "jumpV1", "jumpV2", "jumpV3",
    "sitV1", "sitV2", "sitV3",
    "lieDownStart",
    "sleepV1", "sleepV2",
    "scratchV1", "scratchV2",
    "die", "dieJump",
}
