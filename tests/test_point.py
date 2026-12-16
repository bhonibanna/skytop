import sys
import unittest
from unittest.mock import patch, Mock
from skytop import point
from skytop.core import Action


class Point(unittest.TestCase):
    @patch("skytop.point.desktop.capture")
    def test_no_capture_for_stop_or_type(self, capture):
        for action, stop in [(Action("type"), False), (Action("click"), True)]:
            with self.assertRaises(InterruptedError):
                point.indicate(None, action, lambda: stop)
        capture.assert_not_called()

    @patch("skytop.point.ring")
    @patch("skytop.point.desktop.capture")
    def test_drift_never_draws(self, capture, ring):
        with self.assertRaises(RuntimeError):
            point.indicate(Mock(), Action("click"), lambda: False)
        ring.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Windows marker")
    def test_native_marker(self):
        import win32gui as gui
        before = gui.GetForegroundWindow()
        with point.ring(100, 100, 19, True) as hwnd:
            self.assertTrue(gui.IsWindowVisible(hwnd))
            self.assertEqual(gui.GetForegroundWindow(), before)
            self.assertEqual(gui.GetWindowLong(hwnd, -20) & 0x08080020, 0x08080020)
            self.assertNotEqual(gui.WindowFromPoint((100, 100)), hwnd)
        self.assertFalse(gui.IsWindow(hwnd))
