"""Exercise UI Automation against our own native Windows button only."""
import os
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor


@unittest.skipUnless(sys.platform == "win32", "Native UI Automation")
class OwnedButton(unittest.TestCase):
    def test_single_invoke(self):
        import pythoncom
        import win32gui as gui
        import win32api
        import win32con as con
        from skytop import accessibility, calculator, desktop
        presses = []

        def command(hwnd, message, wp, lp):
            if wp == 107 and lp == button:
                presses.append(lp)
            return 0

        wc = gui.WNDCLASS()
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.lpszClassName = f"SkytopButtonFixture{os.getpid()}"
        wc.lpfnWndProc = {con.WM_COMMAND: command}
        atom = gui.RegisterClass(wc)
        self.addCleanup(gui.UnregisterClass, wc.lpszClassName, wc.hInstance)
        window = gui.CreateWindowEx(0, atom, "Skytop button test", con.WS_OVERLAPPEDWINDOW,
                                    30, 30, 300, 180, 0, 0, wc.hInstance, None)
        self.addCleanup(gui.DestroyWindow, window)
        button = gui.CreateWindowEx(0, "BUTTON", "Test", con.WS_VISIBLE | con.WS_CHILD,
                                    16, 16, 110, 40, window, 107, wc.hInstance, None)
        gui.ShowWindow(window, con.SW_SHOWNOACTIVATE)
        gui.UpdateWindow(window)
        target = desktop.Target(window, os.getpid(), gui.GetWindowRect(window), window)

        def inspect_and_press():
            automation = accessibility.client()
            root = automation.ElementFromHandle(window)
            node = calculator.element(root, automation, target, "107")
            self.assertEqual(node.CurrentNativeWindowHandle, button)
            self.assertTrue(tuple(node.GetRuntimeId()))
            with self.assertRaises(InterruptedError):
                calculator.invoke(node, lambda: False)
            calculator.invoke(node, lambda: True)

        def work():
            pythoncom.CoInitialize()
            try:
                inspect_and_press()
            finally:
                accessibility.clear_client()
                pythoncom.CoUninitialize()

        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(work)
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                gui.PumpWaitingMessages()
                if future.done() and (future.exception() or presses):
                    break
                time.sleep(.01)
            future.result(timeout=1)
        gui.PumpWaitingMessages()
        self.assertEqual(presses, [button])
