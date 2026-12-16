"""Temporary, click-through guidance. No cursor or input APIs."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
import time
from . import desktop


@contextmanager
def ring(x, y, radius, black=False):
    user = c.WinDLL("user32", use_last_error=True)
    gdi = c.WinDLL("gdi32", use_last_error=True)
    create = user.CreateWindowExW
    create.restype = w.HWND
    create.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int,
                       c.c_int, c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]
    user.DestroyWindow.argtypes = [w.HWND]
    user.SetWindowRgn.argtypes = [w.HWND, w.HANDLE, w.BOOL]
    user.SetLayeredWindowAttributes.argtypes = [w.HWND, w.DWORD, c.c_ubyte, w.DWORD]
    user.ShowWindow.argtypes = [w.HWND, c.c_int]
    gdi.CreateEllipticRgn.restype = w.HANDLE
    gdi.CombineRgn.argtypes = [w.HANDLE, w.HANDLE, w.HANDLE, c.c_int]
    gdi.DeleteObject.argtypes = [w.HANDLE]
    size = 2 * radius + 1
    # NOACTIVATE | LAYERED | TOOLWINDOW | TRANSPARENT | TOPMOST
    hwnd = create(0x080800A8, "STATIC", "", 0x80000000 | (4 if black else 6),
                  x-radius, y-radius, size, size, None, None, None, None)
    if not hwnd:
        raise c.WinError(c.get_last_error())
    outer = inner = None
    try:
        outer = gdi.CreateEllipticRgn(0, 0, size, size)
        inner = gdi.CreateEllipticRgn(3, 3, size-3, size-3)
        if not outer or not inner or gdi.CombineRgn(outer, outer, inner, 4) <= 1:
            raise RuntimeError("Cannot create marker")
        if not user.SetWindowRgn(hwnd, outer, False):
            raise RuntimeError("Cannot shape marker")
        outer = None  # Windows owns this region after success.
        if not user.SetLayeredWindowAttributes(hwnd, 0, 245, 2):
            raise RuntimeError("Layered windows unavailable")
        user.ShowWindow(hwnd, 4)
        yield hwnd
    finally:
        user.DestroyWindow(hwnd)
        for handle in (inner, outer):
            if handle:
                gdi.DeleteObject(handle)


def indicate(ctx, action, stopped):
    if action.kind != "click" or stopped():
        raise InterruptedError()
    if desktop.capture(ctx.target) != ctx or stopped():
        raise RuntimeError("View changed")
    import win32gui as gui
    import pythoncom
    desktop.client_point(ctx, action, gui)
    x = ctx.target.bounds[0] + action.x
    y = ctx.target.bounds[1] + action.y
    if stopped():
        return
    with ring(x, y, 19, True), ring(x, y, 16):
        until = time.monotonic() + 3
        while not stopped() and time.monotonic() < until:
            pythoncom.PumpWaitingMessages()
            if desktop.identify() != ctx.target or gui.WindowFromPoint((x, y)) != ctx.target.editor:
                break
            time.sleep(.025)
