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

    def test_grid_detects_off_by_quadrant(self):
        from benchmarks.windows_capture import assert_grid, COLORS

        class Image:
            size = (400, 260)
            flip = False

            def getpixel(self, point):
                x, y = point
                index = 2 * (y > 130) + (x > 200)
                return bytes.fromhex(COLORS[index ^ self.flip][1:])

        image = Image()
        assert_grid(image)
        image.flip = True
        with self.assertRaises(AssertionError):
            assert_grid(image)
