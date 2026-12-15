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

# motion: keywords（声の文字にこのことばが入っていたら、その動きをする）
#英語などは小文字で書く（find_word が小文字にそろえてから探すため）
#上から順に探す。「你好可爱」（とてもかわいい）に「你好」（こんにちは）が入っているので、bow はいちばん下
KEYWORDS = {
    "oui" : [
        "かわいい", "可愛い", "カワイイ",   #日本語
        "cute", "adorable", "元気"                #英語（adorable はフランス語も同じ）
        "mignon",                           #フランス語（mignonne も見つかる）
        "可爱", "可愛",                     #中国語（簡体字・繁体字）
        "tatlı", "sevimli", "şirin",        #トルコ語
    ],
    "fly" : [
        "飛んで", "とんで", "飛べ",         #日本語
        "fly",                              #英語
        "vole", "vol"                          #フランス語（voler, envole-toi も見つかる）
        "飞", "飛吧", "飛起來",             #中国語（簡体字・繁体字）
        "uç",                               #トルコ語
    ],
    "bow" : [
        "こんにちは", "こんにちわ",         #日本語
        "hello", "good afternoon",          #英語
        "bonjour", "salut",                 #フランス語
        "你好", "您好",                     #中国語
        "merhaba", "selam",                 #トルコ語
    ],
}
