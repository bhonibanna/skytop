"""Bounded, single-flight scene sampling. No input capability."""
import time


def monitor(capture, infer, publish, valid, clock=time.monotonic, sleep=time.sleep):
    deadline = clock() + 60
    sent = 0
    previous = None

    def cancelled():
        return clock() >= deadline or not valid()

    while sent < 12 and not cancelled():
        frame = capture()
        if cancelled():
            break
        if previous != frame.png:
            sent += 1
            reply = infer(frame, cancelled)
            if cancelled():
                break
            publish(sent, reply)
            previous = frame.png
        sleep(1)
    return sent
