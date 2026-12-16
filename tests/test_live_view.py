import unittest
from unittest.mock import patch
from skytop import inspect_window as view, desktop


class LiveViews(unittest.TestCase):
    target = desktop.Target(1, 2, (0, 0, 10, 10), 1)

    def test_only_listed_apps(self):
        with self.assertRaises(ValueError):
            view.LiveView("Desktop")

    def test_wrong_app_and_window(self):
        selected = view.LiveView("Paint")
        with patch.object(view, "identify", return_value=("Calculator", self.target)):
            with self.assertRaises(RuntimeError):
                selected.probe()
        with patch.object(view, "identify", return_value=("Paint", self.target)):
            with self.assertRaises(InterruptedError):
                selected.sample(desktop.Target(3, 2, self.target.bounds, 3), lambda: False)

    def test_no_editor_fallback(self):
        with patch.object(desktop, "capture") as editor, patch.object(view, "capture") as snapshot:
            snapshot.side_effect = RuntimeError()
            with self.assertRaises(RuntimeError):
                view.LiveView("Paint").sample(self.target, lambda: False)
            with self.assertRaises(RuntimeError):
                view.LiveView("Notepad").sample(self.target, lambda: False)
            editor.assert_not_called()

    def test_stop_before_capture(self):
        with patch.object(view, "capture") as snapshot:
            with self.assertRaises(InterruptedError):
                view.LiveView("Calculator").sample(self.target, lambda: True)
            snapshot.assert_not_called()
