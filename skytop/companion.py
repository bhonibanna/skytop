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


def listening_orb(root, scale, amplitude, status, stop):
    """Borderless mic indicator. Keep all Tk work on the UI thread."""
    import tkinter as tk
    import win32api
    key = "#010203"
    pop = tk.Toplevel(root, name="voiceorb")
    pop.withdraw()
    pop.overrideredirect(True)
    pop.attributes("-topmost", True)
    pop.attributes("-transparentcolor", key)
    pop.configure(bg=key)
    size = round(96*scale)
    left, top, right, bottom = win32api.GetMonitorInfo(
        win32api.MonitorFromPoint((0, 0), 2))["Work"]
    x = (left+right-size)//2
    y = bottom-size-round(12*scale)
    pop.geometry(f"{size}x{size}+{x}+{y}")
    c = tk.Canvas(pop, bg=key, highlightthickness=0, bd=0, cursor="hand2")
    c.pack(fill="both", expand=True)
    tip = tk.Toplevel(pop)
    tip.withdraw()
    tip.overrideredirect(True)
    tip.attributes("-topmost", True)
    tk.Label(tip, textvariable=status, font=("Segoe UI", 10), bg="#101B31",
             fg="white", padx=12, pady=6, wraplength=330).pack(fill="x")
    tk.Label(tip, text="Click to stop  •  Ctrl+Alt+Esc", font=("Segoe UI", 9),
             bg="#101B31", fg="#79EED5", pady=4).pack(fill="x")

    def hover(_):
        tip.update_idletasks()
        tip.geometry(f"+{(left+right-tip.winfo_reqwidth())//2}+{y-tip.winfo_reqheight()}")
        tip.deiconify()
    c.bind("<Enter>", hover)
    c.bind("<Leave>", lambda _: tip.withdraw())
    c.bind("<Button-1>", lambda _: stop())
    pop.bind("<Escape>", lambda _: stop())
    pop.protocol("WM_DELETE_WINDOW", stop)
    center = size/2
    layers = [c.create_polygon([0,0,1,1,2,0], smooth=True, splinesteps=5,
                               fill=color, outline="") for color in
              ("#101A39", "#333D91", "#8260FA", "#48A6FF", "#40EDD2", "#112748")]
    logo = [c.create_line(0,0,1,1,2,2, fill=color, width=3*scale,
                          capstyle="round", joinstyle="round") for color in ("white","#72FFE6")]
    level = 0.
    previous, changed = "", 0.
    def tick():
        nonlocal level, previous, changed
        now = time.monotonic()
        value, stamp = amplitude()
        message = status.get()
        if message != previous:
            if message.startswith(("Routine •", "Search ", "Local time •", "Today •")):
                hover(None)
            elif previous.startswith(("Routine •", "Search ", "Local time •", "Today •")):
                tip.withdraw()
            previous, changed = message, now
        if message.startswith(("Local time •", "Today •")) and now-changed > 5:
            tip.withdraw()
        color = "#40EDD2"
        if message.startswith(("Starting", "Loading", "Checking")):
            color = "#AF99FF"
        elif now-changed < 1.4:
            if "ms to dispatch" in message:
                color = "#81FF80"
            elif message.startswith(("Heard:", "Audio too", "Speech detected", "Slow response", "Chrome unavailable", "Recognized")):
                color = "#FFB651"
        c.itemconfigure(layers[4], fill=color)
        target = min(1., value*1.65) if now-stamp < .22 else 0.
        level += (target-level)*(.42 if target>level else .15)
        for i, layer in enumerate(layers):
            points = []
            for j in range(24):
                a = j*math.pi/12
                r = (34-i*2.65 + 1.4*math.sin(now*2) + level*6 +
                     (1.4+2*level)*math.sin(3*a+now*2.6+i*.75) +
                     .85*math.cos(5*a-now*2+i))
                points.extend((center+r*scale*math.cos(a), center+r*scale*math.sin(a)))
            c.coords(layer,*points)
        for i, line in enumerate(logo):
            h = center+(i*7-1)*scale
            d = (10+level*2)*scale
            c.coords(line,center-d,h,center,h-6*scale,center+d,h)
        pop.after(24 if level>.04 else 45, tick)
    tick()
    pop.deiconify()
    return pop
