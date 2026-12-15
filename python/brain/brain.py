from brain.variable import Variable
from monitor.server import start_monitor
from brain.unity_link import UnityLink
from brain.receiver import Receiver
from brain.events import Face, FacePos, Speech, Llm, Hand, ACTIONS, KEYWORDS
import time
import socket

v = Variable()
receiver = Receiver()
start_monitor(v)
unity = UnityLink()

#基準値
state = v.state
visitors = 0
faces = 0
was = 0


def find_word(text):
    text = text.lower()
    for action, words in KEYWORDS.items():
        for word in words:
            if word in text:
                return word, action
    return text, None

def judge_play(motion, now, command_bool):
    if (v.state != "sleeping") and (motion != None):
        if command_bool:
            unity.play(motion)
        else:
            if (now - unity.last_play > 10):
                unity.play(motion)

while True:
    v.update(0.1)
    now = time.time()
    awake_bool = (v.state != "sleeping")

    #random
    if now - was > 10:
        motion = v.random_idle_motion() #10秒に1回くじ引き
        if motion is not None:
            judge_play(motion, now, False)
        was = now

    for event in receiver.poll():

        #Face
        if isinstance(event, Face): #1は2の設計図から作られたもの？
            v.apply("expression", event.expression)
            motion = v.random_command_motion("expression", event.expression)
            judge_play(motion, now, True)

        #Face_pos
        if isinstance(event, FacePos):
            if visitors != event.visitors:
                v.apply("visitors", "changes", event.visitors - visitors)
                visitors = event.visitors

            if faces != event.faces:
                v.apply("faces", "changes", event.faces - faces)
                faces = event.faces

        #Speech
        if isinstance(event, Speech):
            word, motion = find_word(event.text)
            if motion is not None:
                if awake_bool:
                    judge_play(motion, now, True)
                    print(f'WORD: {word}, MOTION: {motion}')
                else:
                    print(f'KOTOHA sleeping')
            else:
                print(f'unknown TEXT: {word}')

        #Llm
        if isinstance(event, Llm):
            confidence = event.llm_confidence
            v.apply("llm", "llm_affection", event.llm_affection*confidence)
            v.apply("llm", "llm_tension", event.llm_tension*confidence)
            if event.llm_reply: #返事を日記に書く
                v.write_diary(event.llm_reply)

        #Hand
        if isinstance(event, Hand):
            gesture = event.gesture
            v.apply("hand", gesture)
            motion = v.random_command_motion("hand", event.gesture)
            judge_play(motion, now, True)

    #when status == sleeping, コトハを眠らせる
    if state != v.state:
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)