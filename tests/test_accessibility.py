import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from skytop import accessibility as a
from skytop.desktop import Target, capture


def node(handle, password=False, pid=42):
    return SimpleNamespace(CurrentProcessId=pid, CurrentNativeWindowHandle=handle,
                           CurrentIsPassword=password, CurrentIsEnabled=True)


class Privacy(unittest.TestCase):
    target = Target(1, 42, (0, 0, 20, 20), 2)

    def verify(self, *nodes):
        items = iter(nodes)
        a.validate_path(self.target, next(items), lambda _: next(items, None))

    def test_virtual_child(self):
        self.verify(node(0), node(2), node(1))

    def test_reject_unknown_or_secret(self):
        for path in [(node(2, True), node(1)), (node(2), node(1, True)),
                     (node(2, None), node(1)), (node(2), node(1, pid=5)),
                     (node(3), node(1)), (node(2),)]:
            with self.subTest(path=path), self.assertRaises(RuntimeError):
                self.verify(*path)

    def test_bounded_cycle(self):
        parent = Mock(return_value=node(2))
        with self.assertRaises(RuntimeError):
            a.validate_path(self.target, node(2), parent)
        self.assertLessEqual(parent.call_count, a.MAX_PARENTS)

    def test_deny_before_pixels(self):
        pil = Mock()
        with patch.dict(sys.modules, PIL=pil, win32gui=Mock()), patch("skytop.desktop.identify", return_value=self.target), \
                patch.object(a, "check", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                capture(self.target)
        pil.ImageGrab.grab.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Windows UI Automation")
    def test_native_client(self):
        self.addCleanup(a.clear_client)
        self.assertTrue(a.client().RawViewWalker)
        from comtypes.gen.UIAutomationClient import IUIAutomationInvokePattern
        self.assertIsNotNone(IUIAutomationInvokePattern)
        self.assertTrue(a.client().CreatePropertyCondition(30011, "num4Button"))
