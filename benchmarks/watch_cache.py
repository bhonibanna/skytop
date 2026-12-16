"""Compare PNG encoding with exact reuse on unchanged synthetic RGB frames."""
from statistics import median
from time import perf_counter
from PIL import Image, ImageDraw
from skytop.watch import FrameCache


def measure():
    a = Image.new("RGB", (1920, 1080), "white")
    pen = ImageDraw.Draw(a)
    for y in range(10, 1040, 18):
        pen.text((10, y), f"Skytop {y}  " * 18, fill="black")
    b = a.copy()
    cache = FrameCache()
    expected = cache.encode(a)
    samples = {"fresh": [], "reused": []}
    for i in range(30):
        for name in (("fresh", "reused") if i % 2 else ("reused", "fresh")):
            encoder = cache if name == "reused" else FrameCache()
            start = perf_counter()
            result = encoder.encode(b)
            samples[name].append(1000*(perf_counter()-start))
            if expected != result:
                raise AssertionError("Encoded frame mismatch")
    return {label: round(median(times), 2) for label, times in samples.items()}


if __name__ == "__main__":
    print("WATCH_ENCODE_MEDIAN_MS", measure())
