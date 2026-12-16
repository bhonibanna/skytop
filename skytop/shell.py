"""Optional Windows 11 nonclient styling. Preserve system defaults in high contrast."""
import ctypes as c
from ctypes import wintypes as w


def decorate(root):
    try:
        class Contrast(c.Structure):
            _fields_ = [("size", w.UINT), ("flags", w.DWORD), ("scheme", w.LPWSTR)]
        config = Contrast()
        config.size = c.sizeof(config)
        if not c.windll.user32.SystemParametersInfoW(0x42, config.size, c.byref(config), 0) or config.flags & 1:
            return
        parent = c.windll.user32.GetAncestor
        parent.argtypes, parent.restype = [w.HWND, w.UINT], w.HWND
        hwnd = parent(root.winfo_id(), 2)
        attribute = c.windll.dwmapi.DwmSetWindowAttribute
        attribute.argtypes = [w.HWND, w.DWORD, c.c_void_p, w.DWORD]
        for key, val in ((33, 2), (35, 0x362212), (36, 0xffffff)):
            attribute(hwnd, key, c.byref(w.DWORD(val)), 4)
    except (AttributeError, OSError):
        return
