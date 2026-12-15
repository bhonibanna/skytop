import io
import unittest
from skytop.model import stream_text, request
import json


class Streams(unittest.TestCase):
    def decode(self, body, native=False):
        self.seen = []
        return stream_text(io.BytesIO(body), native, lambda: False, self.seen.append)

    def test_sse(self):
        line = b'data: {"choices":[{"delta":{"content":"X"}}]}\r\n\r\n'
        self.assertEqual(self.decode(b": keepalive\n"+line*2+b"data: [DONE]\n"), "XX")
        self.assertEqual(self.seen, ["X", "XX"])

    def test_native(self):
        self.assertEqual(self.decode(b'{"message":{"content":"Hi"},"done":true}\n', True), "Hi")

    def test_truncated(self):
        with self.assertRaises(ValueError):
            self.decode(b'{"message":{"content":"Hi"}}\n', True)

    def test_limit(self):
        with self.assertRaises(ValueError):
            self.decode(b"x"*70000)

    def test_tool_rejected(self):
        with self.assertRaises(ValueError):
            self.decode(b'{"message":{"tool_calls":[{}]},"done":true}\n', True)

    def test_stop_between_read_and_render(self):
        checks = iter([False, True])
        with self.assertRaises(InterruptedError):
            stream_text(io.BytesIO(b'{"message":{"content":"Hi"}}\n'), True,
                        lambda: next(checks), lambda _: self.fail("late text"))

    def test_stream_format(self):
        req = request("http://localhost", "m", "", "task", b"x", 1, 1, True, True, True)
        data = json.loads(req.data)
        self.assertTrue(data["stream"])
        self.assertNotIn("format", data)
