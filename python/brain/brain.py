"""Run the team's Python state monitor and forward camera events to Unity."""

import argparse
import time

from brain.events import Face, FacePos
from brain.receiver import Receiver
from brain.unity_link import UnityLink
from brain.variable import Variable
from monitor.server import start_monitor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-sleep", action="store_true",
                        help="Send sleep/wake commands for the Python state experiment")
    args = parser.parse_args()

    state = Variable()
    receiver = Receiver()
    unity = UnityLink()
    monitor = None
    try:
        monitor = start_monitor(state)
        previous_state = state.state
        previous_time = time.monotonic()
        print("Camera UDP 5007 -> Unity UDP 5005", flush=True)
        while True:
            now = time.monotonic()
            state.update(now - previous_time)
            previous_time = now
            for event in receiver.poll():
                if isinstance(event, Face):
                    state.apply(event.expression)
                    unity.face(event.expression)
                elif isinstance(event, FacePos):
                    state.face_position = event

            if args.control_sleep and previous_state != state.state:
                if state.state == "sleeping":
                    unity.set_bool("sleeping", True)
                    unity.play("sleepV1")
                elif state.state == "waking":
                    unity.set_bool("sleeping", False)
            previous_state = state.state
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        receiver.sock.close()
        unity.sock.close()
        if monitor is not None:
            monitor.shutdown()
            monitor.server_close()


if __name__ == "__main__":
    main()
