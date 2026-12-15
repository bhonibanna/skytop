import unittest
from unittest.mock import Mock, patch
from skytop import desktop as d
from skytop.core import Action


class Guards(unittest.TestCase):
    def setUp(self):
        self.target = d.Target(1, 2, (-900, -5, -100, 595), 3)
        self.ctx = d.Context(self.target, b"pixels", 800, 600)
        self.gui = Mock()
        self.gui.WindowFromPoint.return_value = 3
        self.gui.ScreenToClient.return_value = (7, 10)
        api = Mock()
        api.GetAsyncKeyState.return_value = 0
        self.enterContext(patch.dict("sys.modules", win32gui=self.gui, win32api=api))
        self.focus = self.enterContext(patch.object(d, "identify", return_value=self.target))
        self.snap = self.enterContext(patch.object(d, "capture", return_value=self.ctx))
        self.enterContext(patch.object(d.time, "sleep"))

    def test_negative_origin(self):
        self.assertFalse(d.execute(Action("click", 20, 40), self.ctx, lambda: False))
        self.gui.WindowFromPoint.assert_called_once_with((-880, 35))
        self.assertEqual(self.gui.SendMessageTimeout.call_count, 2)

    def test_obscured(self):
        self.gui.WindowFromPoint.return_value = 99
        self.blocked()

    def blocked(self):
        with self.assertRaises(RuntimeError):
            d.execute(Action("click"), self.ctx, lambda: False)
        self.gui.SendMessageTimeout.assert_not_called()

    def test_moved(self):
        self.focus.return_value = None
        self.blocked()

    def test_stale(self):
        self.snap.return_value = None
        self.blocked()

    def test_takeover(self):
        self.gui.GetCursorPos.side_effect = [(1, 1), (2, 2)]
        self.blocked()

    def test_cancel_between_chars(self):
        sent = self.gui.SendMessageTimeout
        with self.assertRaises(RuntimeError):
            d.execute(Action("type", text="abc"), self.ctx, lambda: sent.called)
        sent.assert_called_once()
