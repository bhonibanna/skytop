"""Guarded Windows Notepad sandbox. No global input injection."""
import ctypes
from . import accessibility
from ctypes import wintypes as wt
from dataclasses import dataclass, field
import io
import ntpath
import os
import sys
import time


@dataclass(frozen=True)
class Target:
    hwnd: int
    pid: int
    bounds: tuple
    editor: int


@dataclass(frozen=True)
class Context:
    target: Target
    png: bytes = field(repr=False)
    width: int
    height: int
    insertion: int | None = None


def setup():
    if sys.platform != "win32":
        raise RuntimeError("Windows required")
    user = ctypes.windll.user32
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    user.GetThreadDpiAwarenessContext.restype = wt.HANDLE
    if not user.AreDpiAwarenessContextsEqual(
            wt.HANDLE(user.GetThreadDpiAwarenessContext()), ctypes.c_void_p(-4)):
        raise RuntimeError("Per-monitor DPI awareness required")


class ThreadInfo(ctypes.Structure):
    _fields_ = [("size", wt.DWORD), ("flags", wt.DWORD)] + [
        (key, wt.HWND) for key in ("active", "focus", "capture", "menu", "move", "caret")
    ] + [("rect", wt.RECT)]


def client_bounds(gui, hwnd):
    left, top, right, bottom = gui.GetClientRect(hwnd)
    return (*gui.ClientToScreen(hwnd, (left, top)),
            *gui.ClientToScreen(hwnd, (right, bottom)))


def process_name(pid):
    import win32api
    handle = win32api.OpenProcess(0x1000, False, pid)
    try:
        path = ctypes.create_unicode_buffer(32768)
        size = wt.DWORD(len(path))
        if not ctypes.windll.kernel32.QueryFullProcessImageNameW(
                wt.HANDLE(int(handle)), 0, path, ctypes.byref(size)):
            raise RuntimeError("Process unavailable")
        return ntpath.basename(path.value).lower()
    finally:
        handle.Close()


def identify():
    import win32gui as gui
    import win32process
    hwnd = gui.GetForegroundWindow()
    if not hwnd or gui.IsIconic(hwnd) or gui.GetClassName(hwnd).lower() != "notepad":
        raise RuntimeError("Select Notepad")
    thread, pid = win32process.GetWindowThreadProcessId(hwnd)
    if process_name(pid) != "notepad.exe":
        raise RuntimeError("Unsupported process")
    info = ThreadInfo()
    info.size = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetGUIThreadInfo(thread, ctypes.byref(info)):
        raise RuntimeError("Focus unavailable")
    if (info.flags & ~1 or info.active != hwnd or not info.focus or info.capture
            or not gui.IsChild(hwnd, info.focus)
            or gui.GetClassName(info.focus).lower() not in ("edit", "richeditd2dpt", "richedit50w")
            or gui.GetWindowLong(info.focus, -16) & 0x20):
        raise RuntimeError("Focus a plain editor")
    return Target(hwnd, pid, client_bounds(gui, info.focus), info.focus)


def capture(target, *, cache=None):
    from PIL import ImageGrab
    import win32gui as gui
    if identify() != target:
        raise RuntimeError("Target changed")
    l, t, r, b = target.bounds
    if r <= l or b <= t or (r-l)*(b-t) > 20_000_000:
        raise RuntimeError("Unsupported geometry")
    accessibility.check(target)
    if identify() != target:
        raise RuntimeError("Focus changed during accessibility check")
    before = selection(gui, target.editor)
    if os.environ.get("SKYTOP_CAPTURE", "pillow") == "wgc":
        from . import wgc
        image = wgc.grab(target)
    elif os.environ.get("SKYTOP_CAPTURE", "pillow") == "pillow":
        image = ImageGrab.grab(window=target.editor)
    else:
        raise ValueError("Unknown capture backend")
    if image.size != (r-l, b-t) or identify() != target:
        raise RuntimeError("Capture mismatch")
    accessibility.check(target)
    after = selection(gui, target.editor)
    if before != after:
        raise RuntimeError("Selection changed during capture")
    if cache is not None:
        return Context(target, cache.encode(image), *image.size, after)
    buf = io.BytesIO()
    image.save(buf, format="PNG", compress_level=2)
    return Context(target, buf.getvalue(), *image.size, after)


def client_point(ctx, action, gui):
    if not (0 <= action.x < ctx.width and 0 <= action.y < ctx.height):
        raise RuntimeError("Outside image")
    target = ctx.target
    point = target.bounds[0]+action.x, target.bounds[1]+action.y
    if gui.WindowFromPoint(point) != target.editor:
        raise RuntimeError("Outside editor or obstructed")
    x, y = gui.ScreenToClient(target.editor, point)
    if not (0 <= x < 32768 and 0 <= y < 32768):
        raise RuntimeError("Invalid client point")
    return x | (y << 16)


def selection(gui, editor):
    # EM_GETSEL packs two 16-bit positions. Refuse ambiguous large offsets.
    _, packed = gui.SendMessageTimeout(editor, 0xB0, 0, 0, 2, 250)
    packed &= 0xFFFFFFFF
    start, end = packed & 0xFFFF, packed >> 16
    if packed == 0xFFFFFFFF or start != end:
        return None
    return start


def caret(gui, editor):
    pos = selection(gui, editor)
    if pos is None:
        raise RuntimeError("Clear the selection or choose a shorter document")
    return pos


def insert(gui, editor, text, guard, expected=None):
    guard()
    pos = caret(gui, editor)
    if expected is not None and expected != pos:
        raise RuntimeError("Caret no longer matches approved frame")
    if pos + len(text) >= 65535:
        raise RuntimeError("Unsupported caret range")
    for char in text:
        guard()
        if caret(gui, editor) != pos:
            raise RuntimeError("Insertion point moved")
        guard()
        gui.SendMessageTimeout(editor, 0x102, ord(char), 0, 2, 250)
        pos += 1
        if caret(gui, editor) != pos:
            raise RuntimeError("Unverified insertion")
        time.sleep(.015)


class LastInput(ctypes.Structure):
    _fields_ = [("size", wt.UINT), ("timestamp", wt.DWORD)]


def last_input():
    info = LastInput()
    info.size = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        raise RuntimeError("Cannot detect user takeover")
    return info.timestamp


def execute(action, context, cancelled):
    if type(context) is not Context or context.target.editor == context.target.hwnd:
        raise RuntimeError("Read-only surface")
    import win32gui as gui
    import win32api
    target = context.target
    stamp = last_input()
    pointer = gui.GetCursorPos()

    def guard():
        if (cancelled() or identify() != target or gui.GetCursorPos() != pointer
                or last_input() != stamp
                or any(win32api.GetAsyncKeyState(k) & 0x8000 for k in (1, 2, 4, 16, 17, 18, 91, 92))
                or cancelled()):
            raise RuntimeError("Interrupted")

    guard()
    if capture(target) != context:
        raise RuntimeError("Stale frame")
    guard()
    if action.kind == "click":
        point = client_point(context, action, gui)
        guard()
        try:
            gui.SendMessageTimeout(target.editor, 0x201, 1, point, 2, 250)
        finally:
            # Even a timed-out down message may have reached its recipient.
            gui.SendMessageTimeout(target.editor, 0x202, 0, point, 2, 250)
    elif action.kind == "type":
        if context.insertion is None:
            raise RuntimeError("No verified insertion point")
        insert(gui, target.editor, action.text, guard, context.insertion)
    else:
        raise RuntimeError("Unsupported action")
    time.sleep(.15)
    guard()
    return capture(target) != context


def await_focus(probe, cancelled, expected=None, *, clock=time.monotonic, sleep=time.sleep,
                activity=last_input, timeout=8.0, settle=.30):
    """Bind only after the same target and input timestamp have settled."""
    deadline = clock() + timeout
    candidate = None
    since = None
    while clock() < deadline:
        if cancelled():
            raise InterruptedError()
        try:
            target = probe()
            stamp = activity()
        except (RuntimeError, OSError):
            candidate = None
        else:
            if target is None or (expected is not None and target != expected):
                candidate = None
            elif candidate != (target, stamp):
                candidate, since = (target, stamp), clock()
            elif clock() - since >= settle:
                if cancelled() or clock() >= deadline:
                    raise InterruptedError()
                return target
        sleep(.04)
    raise TimeoutError("No stable target")


def dock_corner(work, size, pointer, avoid=None, gap=14):
    """Choose a visible corner, favoring the user's workspace and pointer."""
    left, top, right, bottom = work
    width, height = size
    x, y = pointer
    if width <= 0 or height <= 0 or width > right-left or height > bottom-top:
        return None
    dx = min(gap, (right-left-width)//2)
    dy = min(gap, (bottom-top-height)//2)

    def score(point):
        a, b = point
        overlap = 0
        if avoid:
            l, t, r, d = avoid
            overlap = max(0, min(r, a+width)-max(l, a))*max(0, min(d, b+height)-max(t, b))
        near = a-24 <= x <= a+width+24 and b-24 <= y <= b+height+24
        return near, overlap

    return min(((a, b) for a in (right-width-dx, left+dx)
                for b in (bottom-height-dy, top+dy)), key=score)


def position_dock(widget, avoid=None, pointer=None):
    import win32api
    import win32gui
    hwnd = win32gui.GetAncestor(widget.winfo_id(), 2)
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    work = win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd, 2))["Work"]
    pos = dock_corner(work, (r-l, b-t), pointer or win32gui.GetCursorPos(), avoid)
    if pos is not None:
        # Do not steal target focus or reorder other applications.
        win32gui.SetWindowPos(hwnd, 0, *pos, 0, 0, 0x01 | 0x04 | 0x10)
