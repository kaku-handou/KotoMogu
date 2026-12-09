from brain.variable import Variable
from monitor.server import start_monitor
from brain.unity_link import UnityLink
from brain.receiver import Receiver
from brain.events import Face, FacePos, Speech, ACTIONS, KEYWORDS
from brain.llm import Llm
import time
import socket

v = Variable()
receiver = Receiver()
llm = Llm()
start_monitor(v)
unity = UnityLink()
unity.play("greet")

#基準値
state = v.state
visitors = 0
faces = 0


def find_word(text):
    text = text.lower()
    for action, words in KEYWORDS.items():
        for word in words:
            if word in text:
                return word, action
    return text, None

while True:
    v.update(0.1)

    awake_bool = (v.state != "sleeping")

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

    for emotion in llm.emotions_poll():
        affection = emotion.affection
        tension = emotion.tension
        confidence = emotion.llm_confidence

        
        v.apply("Speech", "llm_affection", emotion.llm_affection*confidence),
        v.apply("Speech", "llm_tension", emotion.llm_tension*confidence)
          


    #when status == sleeping, コトハを眠らせる
    if state != v.state:
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)