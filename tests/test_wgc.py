import sys
import unittest
from unittest.mock import patch
from skytop import desktop, wgc


class Capture(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows native binding")
    def test_abi_denies_missing_identity(self):
        self.assertLess(wgc.binding()(0, 0, 0, None, None, 0), 0)

    @patch("skytop.wgc.binding")
    def test_crop_only(self, binding):
        try:
            import PIL
        except ImportError:
            self.skipTest("Pillow unavailable")
        def transfer(hwnd, editor, pid, bounds, buf, count):
            self.assertEqual((hwnd, editor, pid, count), (1, 3, 2, 8))
            buf[:] = bytes([20, 40, 60, 255] * 2)
            return 0
        binding.return_value.side_effect = transfer
        target = desktop.Target(1, 2, (-10, 2, -8, 3), 3)
        self.assertEqual(wgc.grab(target).getpixel((0, 0)), (60, 40, 20))
        binding.return_value.side_effect = None
        binding.return_value.return_value = -1
        with self.assertRaises(RuntimeError):
            wgc.grab(target)
