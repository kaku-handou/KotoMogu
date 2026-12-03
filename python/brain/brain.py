from brain.variable import Variable
from monitor.server import start_monitor
import time

v = Variable()
start_monitor(v)

while True:
    v.update(0.1)
    time.sleep(0.1)
    #print(v.state, v.sleep_time, v.energy)