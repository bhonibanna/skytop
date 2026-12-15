"""Windows foreground-window capture and narrowly scoped input."""
import ctypes
import io
import sys
import time
from dataclasses import dataclass

@dataclass(frozen=True)
class Context:
    hwnd: int
    bounds: tuple
    png: bytes
    width: int
    height: int

def setup():
    if sys.platform != "win32":
        raise RuntimeError("Desktop control requires Windows")
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

def capture():
    import win32gui
    from PIL import ImageGrab
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd or win32gui.IsIconic(hwnd):
        raise RuntimeError("No visible foreground window")
    l,t,r,b = win32gui.GetWindowRect(hwnd)
    if r <= l or b <= t or (r-l)*(b-t) > 20_000_000:
        raise RuntimeError("Unsupported window geometry")
    image = ImageGrab.grab(bbox=(l,t,r,b), all_screens=True)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return Context(hwnd,(l,t,r,b),buf.getvalue(),image.width,image.height)

def execute(action, context, cancelled):
    import win32gui
    import pyautogui
    pyautogui.FAILSAFE = True
    if cancelled() or win32gui.GetForegroundWindow() != context.hwnd:
        raise RuntimeError("Target changed or interrupted")
    if tuple(win32gui.GetWindowRect(context.hwnd)) != context.bounds:
        raise RuntimeError("Window moved; ask again")
    current = capture()
    if current.png != context.png or current.hwnd != context.hwnd:
        raise RuntimeError("Screen changed; ask again")
    if cancelled():
        raise RuntimeError("Interrupted")
    if action.kind == "click":
        x,y = context.bounds[0]+action.x, context.bounds[1]+action.y
        if not pyautogui.onScreen(x,y):
            raise RuntimeError("Prototype supports primary monitor input only")
        if win32gui.GetAncestor(win32gui.WindowFromPoint((x,y)), 2) != context.hwnd:
            raise RuntimeError("Target is obscured")
        if not cancelled():
            pyautogui.click(x,y)
    elif action.kind == "type":
        for char in action.text:
            if cancelled() or win32gui.GetForegroundWindow() != context.hwnd:
                raise RuntimeError("Typing interrupted")
            pyautogui.write(char, interval=0)
            time.sleep(.03)
    else:
        raise RuntimeError("Unsupported action")
