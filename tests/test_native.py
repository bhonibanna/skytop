"""Use an owned blank test surface. Never capture a user's foreground window."""
import sys
import unittest
from skytop.desktop import client_bounds


class Coordinates(unittest.TestCase):
    def test_excludes_border(self):
        class Gui:
            def GetClientRect(self, hwnd):
                return 0, 0, 400, 200

            def ClientToScreen(self, hwnd, point):
                return point[0]-500, point[1]+30

        self.assertEqual(client_bounds(Gui(), 4), (-500, 30, -100, 230))

    @unittest.skipUnless(sys.platform == "win32", "Win32 required")
    def test_owned_client(self):
        import tkinter as tk
        import win32gui
        from PIL import ImageGrab
        from skytop.desktop import setup
        setup()
        root = tk.Tk()
        self.addCleanup(root.destroy)
        surface = tk.Frame(root, width=240, height=120, bg="white")
        surface.pack()
        root.update()
        hwnd = surface.winfo_id()
        x, y, r, b = client_bounds(win32gui, hwnd)
        self.assertGreater(r-x, 0)
        self.assertEqual(ImageGrab.grab(window=hwnd).size, (r-x, b-y))
        win32gui.SendMessageTimeout(hwnd, 0, 0, 0, 2, 250)
