"""Exercise the real provider adapters with a randomized synthetic color card."""
import io
import secrets
from types import SimpleNamespace
from .transport import Transport

COLORS = ("red", "blue", "yellow", "green", "black", "white")


def card():
    from PIL import Image, ImageColor
    left, right = secrets.SystemRandom().sample(COLORS, 2)
    image = Image.new("RGB", (320, 160), left)
    image.paste(ImageColor.getrgb(right), (160, 0, 320, 160))
    data = io.BytesIO()
    image.save(data, format="PNG")
    return SimpleNamespace(width=320, height=160, png=data.getvalue()), f"{left} {right}"


def check(endpoint, selected, key, native, cancelled, *, streaming=False):
    frame, expected = card()
    prompt = ("Name the left and right halves of this image using only two color words "
              "in order, separated by one space. Choose from red blue yellow green black white.")
    config = endpoint, selected, key
    samples = []
    with Transport() as transport:
        from . import free_cloud
        if (endpoint, selected) == (free_cloud.BASE, free_cloud.MODEL) and not native:
            import re
            text = transport.query((*config, prompt), frame, native, cancelled,
                                   lambda *_: None)
            colors = [w for w in re.findall("[a-z]+", text.lower()) if w in COLORS]
            if colors == expected.split():
                return "Free AI vision passed. Try Inspect."
            return "Connected, but the model missed the colors. Try again later."
        plan = (*config, prompt + " Put the words in reply and set action to null.")
        if streaming:
            answer, action = transport.query(plan, frame, native, cancelled, lambda *_: None, plan=True)
        else:
            answer, action = transport.query(plan, frame, native, cancelled)
        if action is not None or answer.strip().lower() != expected:
            return "Vision or structured answer failed. Check the model."
        if cancelled():
            raise InterruptedError()
        text = transport.query((*config, prompt), frame, native, cancelled,
                               lambda _, first: samples.append(first))
        if not samples or text.strip().lower() != expected:
            return "Ask passed. Watch did not return the expected colors."
        return f"Vision, Ask and Watch passed. First streamed text in {samples[0]:.0f} ms."


class LiveCard:
    """Only a pre-rendered synthetic card can be sampled during this check."""
    def __init__(self, frame):
        self.frame = frame

    def probe(self):
        import win32gui
        return win32gui.GetForegroundWindow()

    def sample(self, target, cancelled):
        if cancelled() or self.probe() != target:
            raise InterruptedError()
        return self.frame


class Evidence:
    def __init__(self, expected):
        self.expected = expected.split()
        self.connected = self.mic = self.output = False
        self.caption = ""

    def observe(self, event, payload):
        if event == "ready":
            self.connected = True
        elif event == "levels":
            self.mic |= payload[0] >= 120
            self.output |= payload[1] >= 120
        elif event == "caption":
            self.caption = (self.caption + payload)[-2000:]

    def report(self):
        import re
        colors = [word for word in re.findall("[a-z]+", self.caption.lower()) if word in COLORS]
        matched = colors == self.expected
        return "   •   ".join(label + (" detected" if value else " unverified") for label, value in [
            ("Connection", self.connected), ("Mic signal", self.mic),
            ("Output signal", self.output), ("Color match", matched)])
