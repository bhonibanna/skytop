"""Measure only a self-owned color grid. Never target an arbitrary foreground app."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import statistics
import sys
import time

from skytop import desktop, wgc

COLORS = ("#e03820", "#227d42", "#3156ca", "#feca41")


def assert_grid(image):
    w, h = image.size
    for index, color in enumerate(COLORS):
        x = (1 + 2*(index % 2))*w//4
        y = (1 + 2*(index // 2))*h//4
        expected = bytes.fromhex(color[1:])
        if max(abs(a-b) for a, b in zip(expected, image.getpixel((x, y)))) > 12:
            raise AssertionError("Unexpected crop, color or orientation")


def measure(count=10):
    import tkinter as tk
    import win32gui as gui
    from PIL import ImageGrab
    desktop.setup()
    root = tk.Tk()
    root.title("Skytop • private capture test")
    try:
        outer = tk.Frame(root, bg="#211e34", padx=23, pady=19)
        outer.pack()
        grid = tk.Canvas(outer, width=400, height=260, highlightthickness=0, borderwidth=0)
        grid.pack()
        for i, color in enumerate(COLORS):
            x, y = i % 2 * 200, i // 2 * 130
            grid.create_rectangle(x, y, x+200, y+130, fill=color, outline="")
        root.update()
        child = grid.winfo_id()
        window = gui.GetAncestor(child, 2)
        target = desktop.Target(window, os.getpid(), desktop.client_bounds(gui, child), child)
        result = {}
        with ThreadPoolExecutor(1) as pool:
            for label, capture in (("pillow", lambda: ImageGrab.grab(window=child)),
                                   ("wgc", lambda: wgc.grab(target))):
                samples = []
                for _ in range(count):
                    root.update()
                    if gui.GetForegroundWindow() != window:
                        result[label] = {"status": "unverified", "reason": "no foreground"}
                        break
                    start = time.perf_counter()
                    future = pool.submit(capture)
                    while not future.done():
                        root.update()
                        time.sleep(.002)
                    try:
                        image = future.result()
                    except wgc.Unavailable as exc:
                        result[label] = {"status": "unverified", "reason": str(exc)}
                        break
                    samples.append((time.perf_counter() - start)*1000)
                    if image.size != (400, 260):
                        raise AssertionError("Wrong client dimensions")
                    assert_grid(image)
                else:
                    result[label] = {"status": "pass", "frames": count, "cold_ms": round(samples[0], 2),
                                     "p50_ms": round(statistics.median(samples), 2),
                                     "p95_ms": round(statistics.quantiles(samples, n=100,
                                                     method="inclusive")[94], 2)}
        return result
    finally:
        root.destroy()


if __name__ == "__main__":
    report = measure()
    print("CAPTURE_RESULT", json.dumps(report))
    if "--strict" in sys.argv and any(item["status"] != "pass" for item in report.values()):
        raise SystemExit(1)
