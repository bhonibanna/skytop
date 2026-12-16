"""Verify the COM scroll pattern against a list box owned by this process."""
import os
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor


@unittest.skipUnless(sys.platform == "win32", "Windows UIA")
class Scroll(unittest.TestCase):
    def test_move_list(self):
        import pythoncom
        import win32gui as gui
        import win32api
        import win32con as con
        from skytop import accessibility
        instance = win32api.GetModuleHandle(None)
        parent = gui.CreateWindowEx(0, "STATIC", "Skytop navigation fixture",
                                    con.WS_OVERLAPPEDWINDOW, 50, 60, 320, 260,
                                    0, 0, instance, None)
        self.addCleanup(gui.DestroyWindow, parent)
        child = gui.CreateWindowEx(0, "LISTBOX", "", con.WS_CHILD | con.WS_VISIBLE |
                                   con.WS_VSCROLL | con.LBS_HASSTRINGS,
                                   5, 5, 260, 160, parent, 42, instance, None)
        edit = gui.CreateWindowEx(0, "EDIT", "", con.WS_CHILD | con.WS_VISIBLE | con.WS_BORDER,
                                  5, 172, 250, 26, parent, 43, instance, None)
        for i in range(100):
            gui.SendMessage(child, con.LB_ADDSTRING, 0, f"Item {i}")
        gui.ShowWindow(parent, con.SW_SHOWNOACTIVATE)
        gui.UpdateWindow(parent)

        def scroll():
            pythoncom.CoInitialize()
            try:
                automation = accessibility.client()
                from comtypes.gen.UIAutomationClient import IUIAutomationScrollPattern
                node = automation.ElementFromHandle(child)
                self.assertEqual(node.CurrentProcessId, os.getpid())
                pattern = node.GetCurrentPattern(10004).QueryInterface(IUIAutomationScrollPattern)
                self.assertTrue(pattern.CurrentVerticallyScrollable)
                before = pattern.CurrentVerticalScrollPercent
                pattern.Scroll(2, 3)
                self.assertGreater(pattern.CurrentVerticalScrollPercent, before)
                pattern.Scroll(2, 0)
                self.assertEqual(pattern.CurrentVerticalScrollPercent, before)
                from comtypes.gen.UIAutomationClient import IUIAutomationValuePattern
                node = automation.ElementFromHandle(edit)
                self.assertEqual(node.CurrentProcessId, os.getpid())
                value = node.GetCurrentPattern(10002).QueryInterface(IUIAutomationValuePattern)
                self.assertFalse(value.CurrentIsReadOnly)
                self.assertEqual(value.CurrentValue, "")
                value.SetValue("Skytop draft")
                self.assertEqual(value.CurrentValue, "Skytop draft")
            finally:
                accessibility.clear_client()
                pythoncom.CoUninitialize()

        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(scroll)
            deadline = time.monotonic()+8
            while not future.done() and time.monotonic() < deadline:
                gui.PumpWaitingMessages()
                time.sleep(.01)
            future.result(timeout=1)
        self.assertEqual(gui.GetWindowText(edit), "Skytop draft")
