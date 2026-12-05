from brain.variable import Variable
from monitor.server import start_monitor
from brain.unity_link import UnityLink
import time

v = Variable()
start_monitor(v)
unity = UnityLink()
unity.play("greet")

state = v.state
while True:
    v.update(0.1)

    if state != v.state:
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)