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

    def test_draft_only_exposes_reply(self):
        from skytop.model import preview_reply
        raw = json.dumps({"reply": 'Quoted "text" और हिन्दी', "action": {"kind": "type", "text": "never show"}})
        for i in range(len(raw)+1):
            self.assertTrue('Quoted "text" और हिन्दी'.startswith(preview_reply(raw[:i])))
        self.assertEqual(preview_reply(raw), 'Quoted "text" और हिन्दी')
        self.assertEqual(preview_reply('{"action":null, "reply":"out of order"}'), "")

    def test_partial_action_cannot_pass_truncated_stream(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from skytop.model import stream_plan
        seen = []
        fake = SimpleNamespace(png=b"png", width=8, height=8)
        message = '{"reply":"ready","action":{"kind":"click","x":1,"y":1}}'
        with patch("urllib.request.build_opener") as opener:
            stream = opener.return_value.open.return_value.__enter__.return_value
            stream.readline.side_effect = [json.dumps({"message": {"content": message}}).encode(), b""]
            with self.assertRaises(ValueError):
                stream_plan("http://localhost", "m", "", "help", fake, True,
                            lambda text, _: seen.append(text))
        self.assertEqual(seen, ["ready"])

    def test_provider_length_stop_fails_closed(self):
        with self.assertRaises(ValueError):
            self.decode(b'data: {"choices":[{"delta":{"content":"X"},"finish_reason":"length"}]}\n'
                        b'data: [DONE]\n')
