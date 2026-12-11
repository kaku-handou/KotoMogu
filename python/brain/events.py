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
    expression: str

@dataclass
class FacePos:
    x: float
    y: float
    visitors: int
    faces: int

@dataclass
class Llm:
    llm_affection: float
    llm_tension: float
    llm_confidence: float
    llm_reply: str

@dataclass
class Hand:
    gesture: str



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

# motion: keywords
KEYWORDS = {
    "bow" : ["こんにちは", "こんにちわ", "hello"]
}
