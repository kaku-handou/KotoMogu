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
unity.play("greet")

#基準値
state = v.state
visitors = 0
faces = 0
random_was = 0


def find_word(text):
    text = text.lower()
    for action, words in KEYWORDS.items():
        for word in words:
            if word in text:
                return word, action
    return text, None

while True:
    v.update(0.1)
    random_now = time.time()
    awake_bool = (v.state == "awake")

    #random
    if awake_bool and random_now - random_was > 10 and random_now - unity.last_play > 5:
        motion = v.random_motion() #10秒に1回くじ引き
        if motion is not None:
            unity.play(motion)
            print(f'(brain) IDLE: {motion}')
        random_was = random_now

    for event in receiver.poll():

        #Face
        if isinstance(event, Face): #1は2の設計図から作られたもの？
            v.apply("expression", event.expression)

            if awake_bool:
                if event.expression == "smile":
                    unity.play("jumpV1")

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
            word, action = find_word(event.text)
            if action is not None:
                if awake_bool:
                    unity.play(action)
                    print(f'WORD: {word}, ACTION: {action}')
                else:
                    print(f'KOTOHA sleeping')
            else:
                print(f'unknown TEXT: {word}')

        #Llm
        if isinstance(event, Llm):
            confidence = event.llm_confidence
            v.apply("llm", "llm_affection", event.llm_affection*confidence)
            v.apply("llm", "llm_tension", event.llm_tension*confidence)

        #Hand
        if isinstance(event, Hand):
            gesture = event.gesture
            v.apply("hand", gesture)
            if gesture == "Victory":
                unity.play("jumpV3")

    #when status == sleeping, コトハを眠らせる
    if state != v.state:
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)