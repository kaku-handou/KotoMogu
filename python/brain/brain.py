from brain.variable import Variable
from monitor.server import start_monitor
from brain.unity_link import UnityLink
from brain.receiver import Receiver
from brain.events import Face, FacePos
import time

v = Variable()
receiver = Receiver()
start_monitor(v)
unity = UnityLink()
unity.play("greet")

state = v.state
while True:
    v.update(0.1)

    awake_bool = (v.state != "sleeping")

    for event in receiver.poll():

        #Face
        if isinstance(event, Face): #1は2の設計図から作られたもの？
            v.apply(event.expression)

            if awake_bool:
                if event.expression == "smile":
                    unity.play("jumpV1")

        #Face_pos
        if isinstance(event, FacePos):
            v.apply(event.visitors)
            v.apply(event.faces)



    #when status == sleeping, コトハを眠らせる
    if state != v.state:
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)