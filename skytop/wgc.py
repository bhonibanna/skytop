"""Opt-in capture binding. Never substitute desktop pixels on errors."""
import ctypes as c
from ctypes import wintypes as w
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def binding():
    # Absolute path. Resolve dependencies from System32 only.
    dll = c.WinDLL(str(Path(__file__).with_name("skytop_capture.dll").resolve()), winmode=0x800)
    capture = dll.SkytopCapture
    capture.argtypes = [w.HWND, w.HWND, w.DWORD, c.POINTER(w.RECT), c.c_void_p, c.c_size_t]
    capture.restype = c.c_int32
    return capture


class Unavailable(RuntimeError):
    """Capture failed before returning pixels."""


def grab(target):
    from PIL import Image
    l, t, r, b = target.bounds
    width, height = r-l, b-t
    if min(width, height) <= 0 or width * height > 20_000_000:
        raise ValueError("Invalid editor area")
    data = bytearray(width * height * 4)
    view = (c.c_ubyte * len(data)).from_buffer(data)
    code = binding()(target.hwnd, target.editor, target.pid, c.byref(w.RECT(l, t, r, b)),
                     view, len(data))
    if code != 0:
        raise Unavailable(f"Capture HRESULT 0x{code & 0xffffffff:08X}")
    return Image.frombytes("RGB", (width, height), bytes(data), "raw", "BGRX")
