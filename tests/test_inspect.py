import unittest
from unittest.mock import patch, Mock
from skytop import inspect_window as view, desktop
from skytop.core import Action


class Inspect(unittest.TestCase):
    def setUp(self):
        self.snapshot = view.Snapshot("Paint", b"local", 10, 10)
        self.target = desktop.Target(1, 2, (0, 0, 10, 10), 1)

    def test_denied_input(self):
        for obj in (self.snapshot, desktop.Context(self.target, b"", 10, 10)):
            with self.assertRaises(RuntimeError):
                desktop.execute(Action("click"), obj, lambda: False)

    @patch("skytop.inspect_window.Transport")
    def test_cancel_before_share(self, transport):
        with self.assertRaises(InterruptedError):
            view.describe(self.snapshot, (), False, lambda: True, Mock())
        transport.assert_not_called()

    @patch("skytop.inspect_window.Transport")
    def test_preview_identity(self, transport):
        progress = Mock()
        view.describe(self.snapshot, (), True, lambda: False, progress)
        args = transport.return_value.__enter__.return_value.query.call_args.args
        self.assertIs(args[1], self.snapshot)
        self.assertIs(args[-1], progress)

    @patch("skytop.inspect_window.identify")
    @patch("skytop.inspect_window.accessibility.check")
    @patch("skytop.inspect_window.wgc.grab")
    def test_changed_window(self, grab, check, identify):
        identify.side_effect = [("Paint", self.target), ("Calculator", self.target)]
        with self.assertRaises(InterruptedError):
            view.capture((100, 100), lambda: False)
        grab.assert_not_called()

    @patch("skytop.inspect_window.identify")
    @patch("skytop.inspect_window.accessibility.check")
    @patch("skytop.inspect_window.wgc.grab")
    @patch("skytop.inspect_window.Transport")
    def test_local_only(self, transport, grab, check, identify):
        identify.return_value = ("Paint", self.target)
        grab.return_value.size = (10, 10)
        frame = view.capture((100, 100), lambda: False)
        self.assertEqual(frame.app, "Paint")
        transport.assert_not_called()

    def test_preview_only(self):
        for (name, cls), label in view.PREVIEW_CLASSES.items():
            self.assertEqual(view.preview_app(name, cls), label)
            with self.assertRaises(RuntimeError):
                view.preview_app(name, "other")
            with self.assertRaises(ValueError):
                view.LiveView(label)
        with self.assertRaises(RuntimeError):
            view.preview_app("explorer.exe", "Progman")

    def test_crop_private_border(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Needs Pillow")
        from io import BytesIO
        data = BytesIO()
        image = Image.new("RGB", (10, 10), "red")
        image.paste("white", (2, 3, 8, 9))
        image.save(data, format="PNG")
        frame = view.Snapshot("Chrome", data.getvalue(), 10, 10)
        smaller = view.crop(frame, (2, 3, 8, 9))
        with Image.open(BytesIO(smaller.png)) as actual:
            self.assertEqual(actual.size, (6, 6))
            self.assertEqual(actual.getcolors(), [(36, (255, 255, 255))])
        for box in [(-1, 0, 1, 3), (1, 1, 20, 5), (1, 1, 1, 1)]:
            with self.assertRaises(ValueError):
                view.crop(frame, box)
