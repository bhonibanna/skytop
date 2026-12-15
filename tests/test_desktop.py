import unittest
from unittest.mock import Mock, patch
from skytop import desktop as d
from skytop.core import Action


class Guards(unittest.TestCase):
    def setUp(self):
        self.target = d.Target(1, 2, (-900, -5, -100, 595), 3)
        self.ctx = d.Context(self.target, b"pixels", 800, 600, 0)
        self.gui = Mock()
        self.gui.WindowFromPoint.return_value = 3
        self.gui.ScreenToClient.return_value = (7, 10)
        api = Mock()
        api.GetAsyncKeyState.return_value = 0
        self.enterContext(patch.dict("sys.modules", win32gui=self.gui, win32api=api))
        self.input = self.enterContext(patch.object(d, "last_input", return_value=101))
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
        sent.side_effect = [(1, 0), (1, 0), (1, 0), (1, 65537)]
        with self.assertRaises(RuntimeError):
            d.execute(Action("type", text="abc"), self.ctx, lambda: sent.call_count >= 4)
        self.assertEqual([c.args[2] for c in sent.call_args_list if c.args[1] == 0x102], [97])

    def test_no_overwrite_or_overflow(self):
        for selection in (65536, 0xFFFFFFFF, 0xFFFEFFFE):
            self.gui.SendMessageTimeout.return_value = (1, selection)
            with self.assertRaises(RuntimeError):
                d.insert(self.gui, 3, "abc", lambda: None)
        self.assertTrue(all(c.args[1] == 0xB0 for c in self.gui.SendMessageTimeout.call_args_list))

    def test_rejected_keystroke_stops_sequence(self):
        self.gui.SendMessageTimeout.return_value = (1, 0)
        with self.assertRaises(RuntimeError):
            d.insert(self.gui, 3, "abc", lambda: None)
        self.assertEqual(sum(c.args[1] == 0x102 for c in self.gui.SendMessageTimeout.call_args_list), 1)

    def test_user_input_without_mouse_displacement(self):
        self.input.side_effect = [102, 103]
        self.blocked()

    def test_release_after_timeout(self):
        send = self.gui.SendMessageTimeout
        send.side_effect = [TimeoutError(), (1, 0)]
        with self.assertRaises(TimeoutError):
            d.execute(Action("click"), self.ctx, lambda: False)
        self.assertEqual([c.args[1] for c in send.call_args_list], [0x201, 0x202])

    def test_changed_insertion_point(self):
        self.gui.SendMessageTimeout.return_value = (1, 65537)
        with self.assertRaises(RuntimeError):
            d.execute(Action("type", text="abc"), self.ctx, lambda: False)
        self.assertTrue(all(c.args[1] == 0xB0 for c in self.gui.SendMessageTimeout.call_args_list))
