"""Isolate blocking DNS, TLS and response reads in a disposable worker."""
from multiprocessing import get_context
import time
from . import model


def serve(pipe):
    try:
        while True:
            native, config, frame, live = pipe.recv()
            try:
                if live:
                    def progress(text, first):
                        pipe.send(("partial", (text, first)))
                    value = model.describe(*config, frame, native, lambda: False, progress)
                else:
                    value = model.ask(*config, frame.png, frame.width, frame.height, native)
                pipe.send(("result", value))
            except Exception:
                pipe.send(("error", None))
    except (EOFError, OSError):
        pass
    finally:
        pipe.close()


class Transport:
    def __init__(self, worker=serve):
        ctx = get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=worker, args=(child,), daemon=True)
        self.process.start()
        child.close()

    def close(self):
        self.pipe.close()
        if self.process.is_alive():
            self.process.terminate()
        self.process.join(1)
        if self.process.is_alive():
            self.process.kill()
            self.process.join(1)
        if not self.process.is_alive():
            self.process.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def query(self, config, frame, native, cancelled, progress=None, timeout=35):
        deadline = time.monotonic() + timeout

        def check():
            if cancelled():
                raise InterruptedError()
            if time.monotonic() >= deadline:
                raise TimeoutError()

        check()
        self.pipe.send((native, config, frame, progress is not None))
        while True:
            check()
            if not self.pipe.poll(.04):
                continue
            kind, payload = self.pipe.recv()
            check()
            if kind == "result":
                return payload
            if kind != "partial" or progress is None:
                raise RuntimeError("Provider failed")
            progress(*payload)
