"""One live request, one cached frame, bounded screen-sharing consent."""
import time
import ctypes
import sys
from pathlib import Path
from functools import lru_cache


@lru_cache(maxsize=1)
def row_engine():
    path = Path(__file__).resolve().with_name("skytop_vision.dll")
    if sys.platform != "win32" or not path.exists():
        return None
    fn = ctypes.CDLL(str(path), winmode=0x800).skytop_rows
    fn.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t]
    fn.restype = ctypes.c_int64
    return fn



class FrameCache:
    """Watch-only RGB cache. Never used to validate an edit."""
    def __init__(self):
        self.raw = self.size = self.png = None
        self.rows = None

    def encode(self, image):
        from io import BytesIO
        raw = image.tobytes() if image.mode == "RGB" else None
        self.rows = (0, image.height)
        if raw is not None and self.raw is not None and self.size == image.size:
            compare = row_engine()
            if compare and len(raw) == len(self.raw):
                span = compare(self.raw, raw, len(raw), image.width * 3)
                if span < 0:
                    raise ValueError("Invalid frame layout")
                self.rows = (span >> 32, span & 0xffffffff)
            elif raw == self.raw:
                self.rows = (0, 0)
            if self.rows == (0, 0):
                return self.png
        stream = BytesIO()
        image.save(stream, format="PNG", compress_level=2)
        self.raw, self.size = raw, image.size
        self.png = stream.getvalue()
        return self.png


def monitor(capture, infer, publish, valid, clock=time.monotonic, sleep=time.sleep,
            *, activity=None, stopped=lambda: False, discard=lambda n: None, restart=None):
    deadline = clock() + 60
    sent = 0
    previous = None
    stamp = activity() if activity else None
    next_sample = clock()
    earliest = next_sample
    next_validation = next_sample

    def cancelled():
        return stopped() or clock() >= deadline or not valid()

    while sent < 12 and not stopped() and clock() < deadline:
        now = clock()
        if now >= deadline:
            break
        if now >= next_validation:
            if cancelled():
                break
            next_validation = now + .15
        if activity:
            current = activity()
            if current != stamp:
                stamp = current
                # Collapse a burst of typing into one settled sample.
                next_sample = max(earliest, now + .22)
        if now < next_sample:
            sleep(min(.04, next_sample - now, deadline - now))
            continue
        if cancelled():
            break
        frame = capture()
        if cancelled():
            break
        if activity and activity() != stamp:
            continue
        if previous == frame.png:
            next_sample = clock() + .8
            continue
        sent += 1
        # Count time inside inference towards pacing. No queued screenshots.
        earliest = clock() + .5
        next_sample = earliest
        stale = False
        next_check = clock() + .8

        def superseded():
            # Poll on the capture thread so COM ownership never changes.
            nonlocal stale, next_check
            if cancelled() or stale:
                return True
            if restart is not None and clock() >= next_check:
                stale = capture().png != frame.png
                next_check = clock() + .8
                return stale or cancelled()
            return False

        try:
            reply = infer(frame, superseded)
        except InterruptedError:
            if cancelled():
                break
            if not stale:
                raise
        if cancelled():
            break
        if stale:
            discard(sent)
            previous = None
            if sent < 12 and not cancelled():
                restart()
            continue
        # Cursor movement updates last-input too. Compare locally before dropping
        # a reply so harmless movement does not cause another paid request.
        if restart is not None or (activity and activity() != stamp):
            before = activity() if activity else None
            current = capture()
            if cancelled():
                break
            if current.png != frame.png or (activity and activity() != before):
                discard(sent)
                previous = None
                continue
        publish(sent, reply)
        previous = frame.png
    return sent
