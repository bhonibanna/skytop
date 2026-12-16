"""Bounded conversation on one COM thread. Only final phrases can start requests."""
import json
import re
import time
from .transport import Transport


class SwitchToText(Exception):
    """Unwind playback and dictation before transferring focus to the dock."""


class Budget:
    def __init__(self, clock=time.monotonic):
        self.deadline = clock() + 120
        self.history = []
        self.count = 0


class Input:
    def __init__(self, show):
        self.show = show
        self.version = 0
        self.pending = None
        self.stop = False

    def onset(self):
        self.version += 1
        self.pending = None

    def partial(self, text):
        self.onset()
        self.show("Listening", text)

    def final(self, text):
        self.onset()
        text = text[:2000].strip()
        if text.casefold().rstrip(".!?") in {"stop", "stop listening", "stop skytop"}:
            self.stop = True
        elif text:
            self.pending = text


def run(source, pump, speaker, capture, valid, config, native, show,
        transport=Transport, clock=time.monotonic, sleep=time.sleep, budget=None):
    budget = budget or Budget(clock)

    def active():
        pump()
        return not source.stop and clock() < budget.deadline and valid()

    while budget.count < 8 and active():
        show("Listening", "Ask about this window or say “stop listening”.")
        while source.pending is None and active():
            sleep(.015)
        if not active():
            break
        phrase, source.pending = source.pending, None
        if phrase.casefold().startswith("plan edit ") and phrase[10:].strip():
            return phrase[10:].strip()
        version = source.version

        def interrupted():
            return not active() or version != source.version

        show("Thinking", phrase)
        frame = capture()
        if interrupted():
            continue
        prompt = json.dumps({"task": "Answer the current question briefly for spoken playback. "
                             "Use prior exchanges only as context. Never perform edits.",
                             "history": budget.history, "question": phrase})
        budget.count += 1
        spoken = 0

        def progress(text, _, final=False):
            nonlocal spoken
            if interrupted():
                raise InterruptedError()
            show("Answering", text)
            # Only enqueue complete sentences until the stream closes.
            ends = list(re.finditer(r'[.!?](?=\s)', text[spoken:]))
            end = len(text) if final else spoken + ends[-1].end() if ends else spoken
            chunk = text[spoken:end].strip()
            if chunk:
                speaker.Speak(chunk, 1 | 16)
            spoken = end

        # Purge audio before waiting for a blocked provider process to exit.
        with transport() as worker:
            finished = False
            try:
                reply = worker.query((*config, prompt), frame, native, interrupted, progress)
                progress(reply, None, True)
                while not interrupted():
                    if speaker.WaitUntilDone(15):
                        finished = not interrupted()
                        break
                if finished:
                    budget.history = (budget.history + [(phrase, reply)])[-3:]
                    show("Complete", reply)
            except InterruptedError:
                if source.version == version and active():
                    raise
            finally:
                if not finished:
                    speaker.Speak("", 1 | 2 | 16)
    return None
