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
        self.assertEqual(self.run_watch(lambda t: bytes([int(2*t)])), 12)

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

    def test_no_post_inference_sleep(self):
        times = []
        def slow(frame, cancel):
            times.append(self.now)
            self.now += 1.7
            return "ok"
        self.run_watch(lambda t: str(t).encode(), slow)
        self.assertAlmostEqual(times[1], 1.7)
        self.assertEqual(len(times), 12)

    def test_input_burst_settles_once(self):
        now = [0.]
        samples = []
        def sample():
            samples.append(now[0])
            return SimpleNamespace(png=b"A" if now[0] == 0 else b"B")
        watch.monitor(sample, lambda f,c: "", lambda n,r: None, lambda: True,
                      clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0]+s),
                      activity=lambda: min(8, int(now[0]*10)),
                      stopped=lambda: now[0] >= 1.2)
        self.assertEqual(len(samples), 2)
        self.assertTrue(1.01 < samples[1] < 1.10)

    def test_idle_stop_latency(self):
        now = [0.]
        watch.monitor(lambda: SimpleNamespace(png=b"x"), lambda *_: "ok", lambda *_: None,
                      lambda: True, clock=lambda: now[0],
                      sleep=lambda s: now.__setitem__(0, now[0]+s),
                      stopped=lambda: now[0] >= .15)
        self.assertLess(now[0], .20)

    def test_cache_invalidates_single_changed_pixel(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Needs Pillow")
        cache = watch.FrameCache()
        original = Image.new("RGB", (640, 360), "white")
        first = cache.encode(original)
        other = original.copy()
        self.assertIs(first, cache.encode(other))
        other.putpixel((639, 359), (255, 254, 255))
        self.assertNotEqual(first, cache.encode(other))

    def test_input_during_inference(self):
        for changed in (True, False):
            now = [0.]
            stamp = [0]
            dropped, answers = [], []

            def capture():
                return SimpleNamespace(png=b"new" if stamp[0] and changed else b"old")

            def infer(frame, cancel):
                stamp[0] = 1
                return frame.png

            sent = watch.monitor(capture, infer, lambda n, r: answers.append(r), lambda: True,
                                 clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0]+s),
                                 activity=lambda: stamp[0], discard=dropped.append,
                                 stopped=lambda: now[0] >= 2)
            self.assertEqual(sent, 2 if changed else 1)
            self.assertEqual(dropped, [1] if changed else [])
            self.assertEqual(answers, [b"new"] if changed else [b"old"])

    def test_mutated_source_never_reuses_old_png(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Needs Pillow")
        image = Image.new("RGB", (3, 4))
        cache = watch.FrameCache()
        first = cache.encode(image)
        image.putpixel((2, 3), (0, 0, 1))
        self.assertNotEqual(first, cache.encode(image))
        if watch.row_engine():
            self.assertEqual(cache.rows, (3, 4))
        cache.encode(image)
        self.assertEqual(cache.rows, (0, 0))

    def test_autonomous_change_cuts_off_inflight_worker(self):
        now = [0.]
        results = []
        dropped = []
        restarts = []
        def capture():
            return SimpleNamespace(png=b"A" if now[0] < .7 else b"B")
        def infer(frame, cancel):
            if frame.png == b"A":
                now[0] = .81
                self.assertTrue(cancel())
                raise InterruptedError()
            return frame.png
        count = watch.monitor(capture, infer, lambda n, r: results.append(r), lambda: True,
                              clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0]+s),
                              restart=lambda: restarts.append(True), discard=dropped.append,
                              stopped=lambda: now[0] >= 2)
        self.assertEqual((count, dropped, results, restarts), (2, [1], [b"B"], [True]))
