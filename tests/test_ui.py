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
            assert controls["Review edit"].instate(["disabled"])
            assert controls["Test model"].winfo_ismapped()
            assert controls["Inspect"].winfo_ismapped()
            controls["STOP  Ctrl+Alt+Esc"].invoke()
            root.update_idletasks()
            assert controls["Review edit"].instate(["disabled"])
            completed.append(True)
        finally:
            root.tk.call(root.protocol("WM_DELETE_WINDOW"))
    root.after(250, verify)
    return root

with patch.object(app.tk, "Tk", window), patch.object(app.messagebox, "showerror") as error:
    app.main()
    assert completed and not error.called
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=20)
