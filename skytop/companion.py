"""Local dock helpers. No screen content, titles or audio are stored here."""
import math
import os
import time
from . import desktop, inspect_window


def foreground():
    import win32gui as gui
    import win32process
    hwnd = gui.GetForegroundWindow()
    if not hwnd:
        return None
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    if pid == os.getpid():
        return None
    name, cls = desktop.process_name(pid), gui.GetClassName(hwnd)
    if name == "notepad.exe" and cls.lower() == "notepad":
        return "Notepad"
    return inspect_window.preview_app(name, cls)


def animate(root, canvas, scale, active):
    """Low-rate idle animation. Voice samples come from the recognizer or Live."""
    def tick():
        if not canvas.winfo_ismapped():
            root.after(350, tick)
            return
        now = time.monotonic()
        level, stamp = active()
        level = max(0, min(1, level)) if now-stamp < .35 else 0
        canvas.delete("all")
        for radius, color in ((15, "#22476A"), (12, "#437FC2"), (9, "#64CFC5"), (6, "#BEFFF1")):
            r = (radius + 1.2*math.sin(3*now) + level*2)*scale
            center = 18*scale
            canvas.create_oval(center-r, center-r, center+r, center+r, fill=color, outline="")
        root.after(65 if level else 135, tick)
    tick()


def ink(root, target, stopped, finish):
    """A temporary local canvas blocks input through to the underlying client."""
    import tkinter as tk
    import win32gui as gui
    import win32process
    import win32con
    def valid():
        return (not stopped() and gui.IsWindowVisible(target.hwnd)
                and not gui.IsIconic(target.hwnd)
                and win32process.GetWindowThreadProcessId(target.hwnd)[1] == target.pid
                and desktop.client_bounds(gui, target.editor) == target.bounds)
    if not valid() or gui.GetForegroundWindow() != target.hwnd:
        finish()
        return
    x, y, right, bottom = target.bounds
    overlay = tk.Toplevel(root)
    try:
        overlay.withdraw()
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", .33)
        pad = tk.Canvas(overlay, bg="#102747", highlightthickness=0, cursor="crosshair")
        pad.pack(fill="both", expand=True)
        overlay.geometry(f"{right-x}x{bottom-y}")
        overlay.update_idletasks()
        overlay.deiconify()
        overlay.update_idletasks()
        hwnd = gui.GetAncestor(overlay.winfo_id(), 2)
        gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, x, y, right-x, bottom-y, 0)
        overlay.focus_force()
        pad.create_text(12, 12, text="Drag to highlight   •   Shift + drag to draw   •   Right click clears   •   Esc closes",
                        fill="white", font=("Segoe UI", 13, "bold"), anchor="nw")
        state = []
        def start(event, pen=False):
            if len(pad.find_all()) >= 1500:
                pad.delete("ink")
            state[:] = [event.x, event.y, pen, None]
        def move(event):
            if not state or stopped() or len(pad.find_all()) >= 1500:
                return
            a, b, pen, item = state
            if pen:
                pad.create_line(a, b, event.x, event.y, fill="#00FFFF", width=8,
                                capstyle="round", tags="ink")
                state[:2] = [event.x, event.y]
            else:
                if item:
                    pad.delete(item)
                state[3] = pad.create_rectangle(a, b, event.x, event.y, outline="#FFEC00",
                                                 width=5, fill="#FFF200", tags="ink")
        def close(*_):
            if overlay.winfo_exists():
                overlay.destroy()
                if not stopped():
                    finish()
        deadline = time.monotonic()+45
        def monitor():
            try:
                if valid() and gui.GetForegroundWindow() == hwnd and time.monotonic() < deadline:
                    overlay.after(70, monitor)
                    return
            except Exception:
                pass
            close()
        pad.bind("<Button-1>", start)
        pad.bind("<Shift-Button-1>", lambda e: start(e, True))
        pad.bind("<B1-Motion>", move)
        pad.bind("<Button-3>", lambda _: pad.delete("ink"))
        overlay.bind("<Escape>", close)
        overlay.protocol("WM_DELETE_WINDOW", close)
        overlay.after(120, monitor)
    except Exception:
        overlay.destroy()
        raise
