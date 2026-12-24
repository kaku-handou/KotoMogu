#コトハが受け取る出来事と、出せる動きの一覧
#入力物 perception->brain : Speech, Hand, Face
#入力物 unity->brain      : Finished
#出力物 brain->unity      : ACTIONS（動きの名前）
#pythonのdataclassで型を作る

import re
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
    text: str = ""          #採点したもとのことば
    lang: str = ""          #ja, en など（voice.py の文字にする AI が返したもの）
    kotoha: bool = False    #コトハに話しかけたことばか
    reply: str = ""         #コトハの短い返事（鳴き声を文字にしたもの。モニターに出す）
    grow: str = ""          #このことばで育つ性格（trust・sociability・curiosity・caution）。羽の色になる
    future: bool = False    #100年後（2127年）の人へのことばか。コトハがあずかって、伝える
    show: bool = False      #みんなに見える画面に出してよいか（名前・電話番号・ひどいことばは False）

@dataclass
class Hand:
    gesture: str



# ===== unity -> brain =====

@dataclass
class Finished:
    motion: str    #終わった動きや動画の名前 "greet" "eat1" など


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
#大文字の名前（EAT など）は、variable.py の COMMAND_MOTIONS["etc"] からくじで1つ選ぶ
#英語などは小文字で書く（find_word が小文字にそろえてから探すため）
#上から順に探す。「你好可爱」（とてもかわいい）に「你好」（こんにちは）が入っているので、GREETED はいちばん下
KEYWORDS = {
    "EAT" : [ #帰るときのことば。おさらのことばを食べる動画を流す（meal.py）
        "ばいばい", "バイバイ", "さようなら", "さよなら", "またね",  #日本語
        "bye", "see you later",             #英語（goodbye, bye bye も見つかる）
        "au revoir", "à bientôt",           #フランス語（salut はあいさつの GREETED にある）
        "再见", "再見", "拜拜",             #中国語（簡体字・繁体字）
        "hoşça kal", "hoşçakal", "görüşürüz", "güle güle", #トルコ語
    ],
    "PRAISED" : [ #ほめることば
        "かわいい", "可愛い", "カワイイ",   #日本語
        "cute", "adorable", "元気",               #英語（adorable はフランス語も同じ）
        "mignon",                           #フランス語（mignonne も見つかる）
        "可爱", "可愛",                     #中国語（簡体字・繁体字）
        "tatlı", "sevimli", "şirin",        #トルコ語
    ],
    "FLYING" : [ #飛んで
        "飛んで", "とんで", "飛べ",         #日本語
        "fly",                              #英語
        "vole", "vol",                      #フランス語（voler, envole-toi も見つかる）
        "飞", "飛吧", "飛起來",             #中国語（簡体字・繁体字）
        "uç",                               #トルコ語
    ],
    "GREETED" : [ #あいさつ
        "こんにちは", "こんにちわ",         #日本語
        "hello", "good afternoon",          #英語
        "bonjour", "salut",                 #フランス語
        "你好", "您好",                     #中国語
        "merhaba", "selam",                 #トルコ語
    ],
}

#さよならだけのことばか（「コトハ、バイバイ」など）。食べ始める合図なので、金の玉・羽・性格には数えない
#「楽しかったよ、バイバイ」のように、ほかのことばも入っていれば False（ふつうのことばとして数える）
WITH_BYE = ["コトハ", "ことは", "ことば", "kotoha", "ちゃん", "くん", "さん", "good", "see you", "じゃあ", "じゃ", "それでは", "では", "ね"] #さよならといっしょに言うことば（「ことば」は、コトハの聞きまちがい）
BYE_WORDS = re.compile("|".join(re.escape(w) for w in sorted(KEYWORDS["EAT"], key=len, reverse=True)))
BYE_REST = re.compile("|".join(re.escape(w) for w in sorted(WITH_BYE, key=len, reverse=True)))

def short(text): #小文字にそろえて、のばす音を取る（「ばいばーい」も「ばいばい」と同じに見つける）
    return re.sub("[ー〜~]", "", text.lower())

def only_bye(text):
    rest, found = BYE_WORDS.subn(" ", short(text))
    return found > 0 and not re.search(r"[^\W_]", BYE_REST.sub(" ", rest))
