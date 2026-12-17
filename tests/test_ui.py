"""Exercise the actual Windows startup path in an isolated interpreter."""
import subprocess
import sys
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows desktop required")
class Startup(unittest.TestCase):
    def test_window_lifecycle(self):
        script = """
from skytop import app
import tkinter as tk
from unittest.mock import patch

original = tk.Tk
completed = []

def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)

def window():
    root = original()
    def verify():
        try:
            controls = {item.cget("text"): item for item in walk(root)
                        if "text" in item.keys() and "command" in item.keys()}
            assert controls["Workspace"].winfo_ismapped()
            assert not controls["Test model"].winfo_ismapped()
            assert controls["Voice"].winfo_ismapped()
            assert controls["Draw"].winfo_ismapped() and controls["Run steps"].winfo_ismapped()
            assert not any(w.winfo_class()=="TCombobox" and w.winfo_ismapped() for w in walk(root))
            controls["Screen"].invoke()
            root.update_idletasks()
            selector = next(w for w in walk(root) if w.winfo_class()=="TCombobox" and w.winfo_ismapped())
            selector.set("Edge")
            selector.event_generate("<<ComboboxSelected>>")
            assert str(controls["Watch"].cget("state")) == "disabled"
            assert str(controls["Voice"].cget("state")) == "normal"
            selector.set("Paint")
            assert str(controls["Voice"].cget("state")) == "normal"
            controls["Workspace"].invoke()
            root.update_idletasks()
            assert controls["Review edit"].instate(["disabled"])
            assert controls["Test model"].winfo_ismapped()
            tabs = next(w for w in walk(root) if w.winfo_class() == "TNotebook")
            for i, button in enumerate(("Inspect", "Gemini Live", "Workflow")):
                tabs.select(i)
                root.update_idletasks()
                assert controls[button].winfo_ismapped()
                assert controls["STOP  Ctrl+Alt+Esc"].winfo_ismapped()
            tabs.select(0)
            root.update_idletasks()
            assert controls["Inspect"].winfo_ismapped()
            assert controls["Calculator"].winfo_ismapped()
            assert controls["Review edit"].winfo_ismapped()
            assert controls["Verify & continue"].instate(["disabled"])
            assert controls["STOP  Ctrl+Alt+Esc"].winfo_ismapped()
            controls["Hide settings"].invoke()
            root.update_idletasks()
            assert controls["Hide settings"].cget("text") == "Show settings"
            controls["Hide settings"].invoke()
            controls["STOP  Ctrl+Alt+Esc"].invoke()
            root.update_idletasks()
            assert any(item.winfo_class() == "Label" and item.cget("text") == "Idle" and item.winfo_ismapped() for item in walk(root))
            assert controls["Review edit"].instate(["disabled"])
            completed.append(True)
        finally:
            root.tk.call(root.protocol("WM_DELETE_WINDOW"))
    scheduled = []
    def mapped(event):
        if event.widget is root and not scheduled:
            scheduled.append(True)
            root.after_idle(lambda: root.after(50, verify))
    root.bind("<Map>", mapped, add="+")
    return root

with patch.object(app.tk, "Tk", window), patch.object(app.messagebox, "showerror") as error:
    app.main()
    assert completed and not error.called
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=20)

    def test_streaming_dock(self):
        script = """
from skytop import app
import tkinter as tk
from unittest.mock import patch
from types import SimpleNamespace
from threading import Event

original = tk.Tk
completed = []
started = Event()
end = Event()

def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)

def window():
    root = original()
    def start():
        next(w for w in walk(root) if w.winfo_class()=="Button" and w.cget("text")=="Workspace").invoke()
        root.update_idletasks()
        entries = [w for w in walk(root) if w.winfo_class() == "TEntry"]
        entries[1].insert(0, "fixture")
        entries[-1].insert(0, "read")
        buttons = {w.cget("text"): w for w in walk(root) if "command" in w.keys() and "text" in w.keys()}
        before = root.winfo_width(), root.winfo_height()
        next(w for w in walk(root) if w.winfo_class()=="TButton" and w.cget("text")=="Watch").invoke()
        def verify():
            if not started.is_set():
                root.after(25, verify)
                return
            def check():
                try:
                    texts = [w for w in walk(root) if w.winfo_class() == "Text" and w.winfo_ismapped()]
                    assert len(texts) == 1 and texts[0].get("1.0","end-1c") == "Fresh answer"
                    assert not buttons["Ask"].winfo_ismapped()
                    assert root.winfo_height() < before[1]
                    import win32gui, win32api
                    hwnd = win32gui.GetAncestor(root.winfo_id(), 2)
                    x, y, right, bottom = win32gui.GetWindowRect(hwnd)
                    l, t, r, b = win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd, 2))["Work"]
                    assert l <= x < right <= r and t <= y < bottom <= b
                    stop = buttons["STOP  Ctrl+Alt+Esc"]
                    assert stop.winfo_ismapped() and stop.winfo_x()+stop.winfo_width() <= root.winfo_width()
                    stop.invoke()
                    root.update_idletasks()
                    assert buttons["Ask"].winfo_ismapped()
                    assert (root.winfo_width(), root.winfo_height()) == before
                    assert buttons["Review edit"].instate(["disabled"])
                    completed.append(True)
                finally:
                    end.set()
                    root.tk.call(root.protocol("WM_DELETE_WINDOW"))
            root.after(250, check)
        root.after(25, verify)
    root.after_idle(lambda: root.after(150, start))
    return root

def monitor(capture, infer, publish, valid, **kwargs):
    infer(None, lambda: False)
    started.set()
    end.wait(4)
    return 1

class FakeTransport:
    def restart(self): raise AssertionError("No stale frames expected")
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def query(self, config, frame, native, cancel, publish):
        publish("Fresh", 10)
        publish("Fresh answer", 10)
        return "Fresh answer"

def emergency(session, events, ready):
    ready.put((True, False))

with patch.object(app.tk, "Tk", window), patch.object(app, "emergency", emergency), \
     patch.object(app.messagebox, "askyesno", return_value=True), \
     patch.object(app.desktop, "identify", return_value="owned"), \
     patch.object(app.desktop, "await_focus", return_value="owned"), \
     patch.object(app, "Transport", FakeTransport), patch.object(app.watch, "monitor", monitor):
    app.main()
    assert completed
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=20)

    def test_talk_switch(self):
        script = """
from skytop import app
import tkinter as tk
from unittest.mock import patch
from threading import Event

original = tk.Tk
resumed = Event()
passed = []

def emergency(session, events, ready):
    global summon
    summon = lambda: events.put(("summon", session.generation, None))
    ready.put((True, True))

def converse(capture, valid, config, native, show, switch, budget, initial):
    if initial is None:
        summon()
        assert switch.wait(4)
        raise app.SwitchToText()
    assert initial == "correct this" and not switch.is_set()
    resumed.set()

def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)

def window():
    root = original()
    def verify():
        if not resumed.is_set():
            root.after(30, verify)
            return
        assert not field.winfo_ismapped()
        assert field.get() == ""
        passed.append(True)
        root.tk.call(root.protocol("WM_DELETE_WINDOW"))
    def correct():
        if not field.winfo_ismapped():
            root.after(30, correct)
            return
        assert any(w.winfo_class() == "Label" and w.cget("text") == "Mic off" for w in walk(root))
        field.insert(0, "correct this")
        field.focus_force()
        field.event_generate("<Return>", when="tail")
        root.after(100, verify)
    def start():
        next(w for w in walk(root) if w.winfo_class()=="Button" and w.cget("text")=="Workspace").invoke()
        root.update_idletasks()
        global field
        field = next(w for w in walk(root) if w.winfo_class() == "Entry")
        [w for w in walk(root) if w.winfo_class() == "TEntry"][1].insert(0, "fixture")
        next(w for w in walk(root) if w.winfo_class() == "TButton" and w.cget("text") == "Talk").invoke()
        root.after(50, correct)
    root.after(200, start)
    root.after(8000, root.destroy)
    return root

with patch.object(app.tk, "Tk", window), patch.object(app, "emergency", emergency), patch.object(app.messagebox, "askyesno", return_value=True), patch.object(app.desktop, "await_focus", return_value="owned"), patch.object(app.desktop, "identify", return_value="owned"), patch.object(app.voice, "converse", converse):
    app.main()
    assert passed
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=20)

    def test_inspect_shares_only_crop(self):
        script = """
from skytop import app
from unittest.mock import patch
from io import BytesIO
from PIL import Image
import tkinter as tk

original = tk.Tk
sent = []
image = Image.new("RGB", (200, 150), "red")
image.paste("white", (20, 30, 120, 110))
buf = BytesIO()
image.save(buf, "PNG")
snapshot = app.inspect_window.Snapshot("Edge", buf.getvalue(), 200, 150)
target = ("Edge", "fixture")

def describe(frame, *args):
    sent.append(frame)
    return "safe"

def walk(widget):
    for w in widget.winfo_children():
        yield w
        yield from walk(w)

def window():
    root = original()
    def verify():
        if not sent:
            root.after(30, verify)
            return
        root.tk.call(root.protocol("WM_DELETE_WINDOW"))
    def crop():
        dialog = next((w for w in root.winfo_children() if isinstance(w, tk.Toplevel)), None)
        if not dialog or not dialog.winfo_ismapped():
            root.after(30, crop)
            return
        canvas = next(w for w in walk(dialog) if isinstance(w, tk.Canvas))
        send = next(w for w in walk(dialog) if isinstance(w, tk.Button) and w.cget("text").startswith("Share"))
        canvas.event_generate("<ButtonPress-1>", x=20, y=30)
        assert str(send.cget("state")) == "disabled"
        canvas.event_generate("<B1-Motion>", x=120, y=110)
        canvas.event_generate("<ButtonRelease-1>", x=120, y=110)
        assert not sent
        send.invoke()
        root.after(100, verify)
    def start():
        for w in walk(root):
            if w.winfo_class() == "TCombobox" and "Edge" in w.cget("values"):
                w.set("Edge")
        entries = [w for w in walk(root) if w.winfo_class() == "TEntry"]
        entries[1].insert(0, "fixture")
        entries[-1].insert(0, "describe")
        next(w for w in walk(root) if w.winfo_class()=="Button" and w.cget("text")=="Send").invoke()
        root.after(100, crop)
    root.after(150, start)
    root.after(8000, root.destroy)
    return root

with patch.object(app.tk, "Tk", window), patch.object(app, "emergency", lambda s,e,r:r.put((True, False))), patch.object(app.messagebox, "askokcancel", return_value=True), patch.object(app.desktop, "await_focus", return_value=target), patch.object(app.inspect_window, "identify", return_value=target), patch.object(app.inspect_window, "capture", return_value=snapshot), patch.object(app.inspect_window, "describe", describe):
    app.main()
    assert len(sent) == 1
    with Image.open(BytesIO(sent[0].png)) as result:
        assert result.size == (100, 80)
        assert result.getcolors() == [(8000, (255, 255, 255))]
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=20)

    def test_local_overlay_draws_and_closes(self):
        script = """
import os
import tkinter as tk
from unittest.mock import patch
import win32gui as gui
from skytop import companion, desktop
desktop.setup()
root = tk.Tk()
root.geometry("500x280+30+40")
root.update()
hwnd = gui.GetAncestor(root.winfo_id(), 2)
target = desktop.Target(hwnd, os.getpid(), desktop.client_bounds(gui, hwnd), hwnd)
closed = []
with patch.object(gui, "GetForegroundWindow", return_value=hwnd):
    companion.ink(root, target, lambda: False, lambda: closed.append(True))
overlay = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
root.update()
canvas = overlay.winfo_children()[0]
assert canvas.winfo_ismapped() and canvas.winfo_width() > 110, (overlay.state(), canvas.winfo_geometry())
for shift in (0, 1):
    canvas.event_generate("<Shift-ButtonPress-1>" if shift else "<ButtonPress-1>", x=30, y=60)
    canvas.event_generate("<Shift-B1-Motion>" if shift else "<B1-Motion>", x=110, y=120)
    canvas.event_generate("<ButtonRelease-1>", x=110, y=120)
shapes = [canvas.type(i) for i in canvas.find_withtag("ink")]
assert shapes == ["rectangle", "line"], (shapes, canvas.winfo_ismapped(), canvas.winfo_geometry(), canvas.find_all())
canvas.event_generate("<Button-3>", x=60, y=60)
assert not canvas.find_withtag("ink")
root.tk.call(overlay.protocol("WM_DELETE_WINDOW"))
assert closed and not overlay.winfo_exists()
root.destroy()
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=15)

    def test_saved_login_is_restored(self):
        script = """
from skytop import app
from unittest.mock import patch
import tkinter as tk
seen = []
def check(root):
    def walk(w):
        for child in w.winfo_children():
            yield child
            yield from walk(child)
    seen.extend(w for w in walk(root) if w.winfo_class()=="TButton" and w.cget("text") == "Disconnect")
    root.destroy()
with patch.object(app.free_cloud, "load", return_value="fixture"), patch.object(app, "emergency", lambda s,e,r:r.put((True, False))), patch.object(tk.Tk, "mainloop", check):
    app.main()
assert seen
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=15)

    def test_auto_voice_without_dock_or_second_prompt(self):
        script = """
import tkinter as tk
from unittest.mock import patch
from skytop import app
import time
seen = []
original = tk.Tk.mainloop
def listen(stopped, notify, meter, continuous):
    seen.append(continuous)
    notify("Listening fixture")
    while not stopped():
        time.sleep(.02)
    return "Stopped"
def loop(root):
    def inspect():
        def walk(w):
            for child in w.winfo_children():
                yield child
                yield from walk(child)
        shown = [w.cget("text") for w in walk(root) if w.winfo_ismapped() and "text" in w.keys()]
        pop = root.nametowidget(".voiceorb")
        seen.append(pop.winfo_ismapped() and not root.winfo_ismapped() and "Send" not in shown)
        canvas = next(w for w in pop.winfo_children() if w.winfo_class()=="Canvas")
        canvas.event_generate("<Button-1>", x=40, y=40)
        root.update_idletasks()
        seen.append(not pop.winfo_exists() and root.state() == "normal")
        root.tk.call(root.protocol("WM_DELETE_WINDOW"))
    root.after(500, inspect)
    original(root)
with patch.object(app.handsfree,"voice_on_open",return_value=True), patch.object(app.handsfree,"listen",listen), patch.object(app,"emergency",lambda s,e,r:r.put((True, True))), patch.object(app.messagebox,"askokcancel") as prompt, patch.object(tk.Tk,"mainloop",loop):
    app.main()
    prompt.assert_not_called()
assert seen == [True, True, True], seen
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=15)
