"""Isolate blocking DNS, TLS and response reads in a disposable worker."""
from multiprocessing import get_context
import time
from . import model, review, access
from urllib.error import HTTPError


def serve(pipe):
    try:
        while True:
            native, config, frame, live = pipe.recv()
            try:
                if isinstance(live, tuple):
                    proposal, = live
                    value = review.review(*config, proposal, native)
                elif live:
                    def progress(text, first):
                        pipe.send(("partial", (text, first)))
                    if live == "plan":
                        value = model.stream_plan(*config, frame, native, progress)
                    else:
                        value = model.describe(*config, frame, native, lambda: False, progress)
                else:
                    value = model.ask(*config, frame.png, frame.width, frame.height, native)
                pipe.send(("result", value))
            except HTTPError as exc:
                pipe.send(("limit" if exc.code in (402, 429) else "error", None))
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

    def restart(self):
        """A cancelled query may still write to its pipe. Never read it again."""
        replacement = Transport()
        self.pipe, replacement.pipe = replacement.pipe, self.pipe
        self.process, replacement.process = replacement.process, self.process
        replacement.close()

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

    def query(self, config, frame, native, cancelled, progress=None, timeout=35, *, proposal=None, plan=False):
        if len(config) >= 3 and (config[0] == access.BASE or isinstance(config[2], access.Plan)):
            return access.query(config, frame, native, cancelled, progress, timeout, proposal, plan)
        deadline = time.monotonic() + timeout

        def check():
            if cancelled():
                raise InterruptedError()
            if time.monotonic() >= deadline:
                raise TimeoutError()

        check()
        mode = progress is not None
        if plan:
            if progress is None or proposal is not None:
                raise ValueError("Missing structured stream handler")
            mode = "plan"
        if proposal is not None:
            if progress is not None or frame is not None:
                raise ValueError("Advisory review accepts text only")
            mode = (proposal,)
        self.pipe.send((native, config, frame, mode))
        while True:
            check()
            if not self.pipe.poll(.04):
                continue
            kind, payload = self.pipe.recv()
            check()
            if kind == "limit":
                raise access.Unavailable("Provider limit reached. Try later. Local commands still work.")
            if kind == "result":
                return payload
            if kind != "partial" or progress is None:
                raise RuntimeError("Provider failed")
            progress(*payload)
