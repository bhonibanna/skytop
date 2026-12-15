import unittest
from types import SimpleNamespace
from unittest.mock import patch
from benchmarks import notepad


class Preflight(unittest.TestCase):
    @patch("benchmarks.notepad.desktop.identify")
    @patch("benchmarks.notepad.desktop.capture")
    def test_unsupported_selection_aborts(self, capture, identify):
        capture.return_value.insertion = None
        with self.assertRaises(RuntimeError):
            notepad.sample()
        capture.assert_called_once_with(identify.return_value)

    @patch("benchmarks.notepad.sys.getwindowsversion", create=True)
    @patch("benchmarks.notepad.ctypes.windll", create=True)
    @patch("benchmarks.notepad.desktop.identify")
    @patch("benchmarks.notepad.desktop.capture")
    def test_only_aggregate_data(self, capture, identify, dll, version):
        identify.return_value = SimpleNamespace(hwnd=12345)
        capture.return_value = SimpleNamespace(insertion=42, png=b"private")
        result = notepad.sample(3)
        self.assertEqual(set(result), {"os_build", "monitor_count", "dpi", "backend",
                                      "captures", "capture_encode_p50_ms", "capture_encode_p95_ms"})
        self.assertEqual(result["captures"], 3)

    @patch("benchmarks.notepad.desktop.identify")
    @patch("benchmarks.notepad.desktop.capture")
    def test_wrong_process_never_captured(self, capture, identify):
        with self.assertRaises(RuntimeError):
            notepad.sample(expected=object())
        capture.assert_not_called()

    def test_no_interactive_host_edits(self):
        from benchmarks import hosted_notepad
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(SystemExit):
                hosted_notepad.main(edit=True)
