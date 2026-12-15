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
