import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from skytop import model, watch


class MonitorTests(TestCase):
    def run_watch(self, image, infer=lambda f, c: "seen"):
        self.now = 0
        self.results = []

        def advance(seconds):
            self.now += seconds

        return watch.monitor(lambda: SimpleNamespace(png=image(self.now)), infer,
                             lambda n, r: self.results.append(r), lambda: True,
                             lambda: self.now, advance)

    def test_static(self):
        self.assertEqual(self.run_watch(lambda t: b"same"), 1)
        self.assertEqual(self.now, 60)

    def test_budget(self):
        self.assertEqual(self.run_watch(lambda t: bytes([t])), 12)

    def test_late(self):
        def slow(frame, cancel):
            self.now += 61
            self.assertTrue(cancel())
            return "late"
        self.run_watch(lambda t: b"x", slow)
        self.assertEqual(self.results, [])

    @patch("skytop.model.urllib.request.build_opener")
    def test_protocols_read_only(self, build):
        for native in (False, True):
            msg = {"message": {"content": json.dumps({"reply": "safe", "action": {
                "kind": "click", "x": 1, "y": 1}})}}
            response = build.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(msg if native else {"choices": [msg]}).encode()
            result = model.ask("http://localhost", "vision", "", "check", b"img",
                               5, 5, native=native, watch=True)
            self.assertEqual(result, ("safe", None))
            req = build.return_value.open.call_args.args[0]
            self.assertTrue(req.full_url.endswith("/api/chat" if native else "/chat/completions"))
            self.assertEqual("images" in json.loads(req.data)["messages"][1], native)

    @patch("skytop.model.urllib.request.build_opener")
    def test_no_send_after_stop(self, build):
        with self.assertRaises(InterruptedError):
            model.ask("http://localhost", "m", "", "x", b"x", 1, 1, cancelled=lambda: True)
        build.return_value.open.assert_not_called()
