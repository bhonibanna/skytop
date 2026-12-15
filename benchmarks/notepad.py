"""Interactive, local-only Windows preflight. No network, edits, files or microphone."""
import ctypes
import json
import os
import statistics
import sys
import time

from skytop import accessibility, desktop


def sample(count=10, expected=None):
    target = desktop.identify()
    if expected is not None and target != expected:
        raise RuntimeError("Different editor")
    elapsed = []
    for _ in range(count):
        start = time.perf_counter()
        context = desktop.capture(target)
        elapsed.append((time.perf_counter()-start)*1000)
        if context.insertion is None:
            raise RuntimeError("No safe caret")
        del context
    user = ctypes.windll.user32
    return {"os_build": sys.getwindowsversion().build,
            "monitor_count": user.GetSystemMetrics(80),
            "dpi": user.GetDpiForWindow(ctypes.c_void_p(target.hwnd)),
            "backend": os.environ.get("SKYTOP_CAPTURE", "pillow"),
            "captures": len(elapsed),
            "capture_encode_p50_ms": round(statistics.median(elapsed), 2),
            "capture_encode_p95_ms": round(statistics.quantiles(
                elapsed, n=100, method="inclusive")[94], 2)}


def main():
    desktop.setup()
    import pythoncom
    if input("Use a blank disposable Notepad. Type CHECK for 10 local captures: ") != "CHECK":
        return 2
    print("Focus the blank editor in 5 seconds. Keep it stationary. Switch away to stop.")
    time.sleep(5)
    pythoncom.CoInitialize()
    try:
        print(json.dumps(sample()))
        return 0
    except Exception as exc:
        print("Preflight could not verify the editor.", type(exc).__name__)
        return 1
    finally:
        accessibility.clear_client()
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    raise SystemExit(main())
