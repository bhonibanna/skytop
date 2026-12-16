"""Synthetic focus + worker + SSE timing. No real screens or inference."""
from contextlib import ExitStack
import json
from statistics import median
import time

from .loopback import Fixture, fixture
from skytop import desktop, diagnostics
from skytop.transport import Transport


class Stream(Fixture):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for part in ('{"reply":"One', ' moment","action":null}'):
            chunk = {"choices": [{"delta": {"content": part}}]}
            self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
            self.wfile.flush()
            if part.startswith("{"):
                time.sleep(.12)
        self.wfile.write(b"data: [DONE]\n\n")


def trial(url, frame, prewarm):
    first = []
    def progress(text, _):
        if not first:
            first.append(time.perf_counter())
    with ExitStack() as resources:
        start = time.perf_counter()
        if prewarm:
            agent = resources.enter_context(Transport())
        desktop.await_focus(lambda: 1, lambda: False, activity=lambda: 0)
        ready = time.perf_counter()
        if not prewarm:
            agent = resources.enter_context(Transport())
        answer, action = agent.query((url, "fixture", "", "describe"), frame, False,
                                     lambda: False, progress, plan=True)
        finish = time.perf_counter()
        if answer != "One moment" or action is not None or not first:
            raise AssertionError("Missing streaming response")
        return [(t-start)*1000 for t in (ready, first[0], finish)]


def main():
    frame, _ = diagnostics.card()
    samples = {True: [], False: []}
    with fixture(Stream) as (url, _):
        for i in range(6):
            for warm in (bool(i % 2), not bool(i % 2)):
                samples[warm].append(trial(url, frame, warm))
    for warm, group in samples.items():
        stats = [round(median(column), 2) for column in zip(*group)]
        print("HANDOFF_MEDIAN_MS", {"overlap": warm, "stable": stats[0],
                                    "draft": stats[1], "final": stats[2]})


if __name__ == "__main__":
    main()
