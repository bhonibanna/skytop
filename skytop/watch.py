"""One live request, one cached frame, bounded screen-sharing consent."""
import time


class FrameCache:
    """Watch-only RGB cache. Never used to validate an edit."""
    def __init__(self):
        self.image = None
        self.png = None

    def encode(self, image):
        from PIL import ImageChops
        from io import BytesIO
        previous = self.image
        if (image.mode == "RGB" and previous is not None and previous.size == image.size
                and ImageChops.difference(image, previous).getbbox() is None):
            return self.png
        stream = BytesIO()
        image.save(stream, format="PNG", compress_level=2)
        self.image = image if image.mode == "RGB" else None
        self.png = stream.getvalue()
        return self.png


def monitor(capture, infer, publish, valid, clock=time.monotonic, sleep=time.sleep,
            *, activity=None, stopped=lambda: False, discard=lambda n: None):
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
        try:
            reply = infer(frame, cancelled)
        except InterruptedError:
            if cancelled():
                break
            raise
        if cancelled():
            break
        # Cursor movement updates last-input too. Compare locally before dropping
        # a reply so harmless movement does not cause another paid request.
        if activity and activity() != stamp:
            before = activity()
            current = capture()
            if cancelled():
                break
            if current.png != frame.png or activity() != before:
                discard(sent)
                previous = None
                continue
        publish(sent, reply)
        previous = frame.png
    return sent
