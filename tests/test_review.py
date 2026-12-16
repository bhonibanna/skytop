import json
import unittest
from unittest.mock import patch
from skytop.core import Action
from skytop.review import review
from skytop.transport import Transport


class Review(unittest.TestCase):
    def call(self, content, native=False, complete=True):
        with patch("urllib.request.build_opener") as opener:
            msg = {"message": {"content": content}}
            if native:
                payload = dict(msg, done=complete)
            else:
                payload = {"choices": [dict(msg, finish_reason="stop" if complete else "length")]}
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(payload).encode()
            verdict = review("http://localhost", "fast", "", "write", Action("type", text="a"), native)
            req = opener.return_value.open.call_args.args[0]
            self.assertNotIn(b"image_url", req.data)
            self.assertNotIn(b'"images"', req.data)
            self.assertEqual(json.loads(req.data)["model"], "fast")
            return verdict

    def test_exact_only(self):
        for protocol in (True, False):
            self.assertTrue(self.call('{"verdict":"allow_review"}', protocol))
            for bad in ('{"verdict":"allow_review","action":{}}', '{"verdict":"deny"}',
                        '{"verdict":"deny","verdict":"allow_review"}', 'true'):
                self.assertFalse(self.call(bad, protocol))

    def test_reviewer_cannot_receive_frame(self):
        with Transport() as transport:
            with self.assertRaises(ValueError):
                transport.query((), b"private", False, lambda: False, proposal=Action("click"))

    def test_incomplete_positive_is_not_consent(self):
        for native in (True, False):
            self.assertFalse(self.call('{"verdict":"allow_review"}', native, False))
