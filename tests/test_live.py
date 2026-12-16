import base64
from contextlib import nullcontext
import random
import struct
import unittest
from unittest.mock import Mock
from skytop import live, duplex


class Live(unittest.TestCase):
    def test_delayed_echo_and_independent_speech(self):
        import audioop
        rng = random.Random(5)
        pcm = struct.pack("<2400h", *(rng.randint(-5000, 5000) for _ in range(2400)))
        clock = duplex.Echo()
        clock.played(pcm)
        copy = audioop.mul(clock.reference[320:960], 2, .6)
        self.assertLess(audioop.rms(clock.clean(copy), 2), 4)
        voice = pcm[:640]
        self.assertEqual(clock.clean(voice), voice)

    def test_interrupt_precedes_playback(self):
        send, purge, transcript = Mock(), Mock(), Mock()
        blob = dict(mimeType="audio/pcm;rate=24000", data=base64.b64encode(b"ab"))
        content = {"modelTurn": {"parts": [{"inlineData": blob}]}}
        live.accept({"serverContent": content}, send, purge, transcript)
        send.assert_called_once_with(b"ab")
        content["interrupted"] = True
        live.accept({"serverContent": content}, send, purge, transcript)
        purge.assert_called_once()
        send.assert_called_once()

    def test_protocol(self):
        self.assertEqual(live.media("audio", b"aa")["realtimeInput"]["audio"]["mimeType"],
                         "audio/pcm;rate=16000")
        self.assertEqual(live.media("video", b"x")["realtimeInput"]["video"]["mimeType"], "image/jpeg")
        with self.assertRaises(ValueError):
            live.setup("gemini-x?key=token")
        with self.assertRaises(RuntimeError):
            live.accept({"toolCall": {}}, Mock(), Mock(), Mock())

    def test_stop_and_window_change(self):
        view, child = Mock(), Mock()
        view.probe.return_value = "A"
        live.connect(view, "A", "gemini-test", lambda: True, Mock(), lambda _: nullcontext(child))
        child.pipe.send.assert_not_called()
        view.probe.side_effect = ["A", "B"]
        with self.assertRaises(InterruptedError):
            live.connect(view, "A", "gemini-test", lambda: False, Mock(), lambda _: nullcontext(child))
        child.pipe.poll.assert_not_called()

    def test_time_limit(self):
        view, child = Mock(), Mock()
        view.probe.return_value = "A"
        child.pipe.poll.return_value = False
        live.connect(view, "A", "gemini-test", lambda: False, Mock(),
                     lambda _: nullcontext(child), iter([0, 1, 60]).__next__)
        child.pipe.poll.assert_called_once()

    def test_motion_order_and_cadence(self):
        from io import BytesIO
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow")
        now, calls = [0], []
        def sample():
            calls.append(now[0])
            out = BytesIO()
            Image.new("RGB", (100, 100), (len(calls)*50, 0, 0)).save(out, "PNG")
            return Mock(png=out.getvalue())
        data = live.sequence(sample, 4, lambda: None, lambda: now[0],
                             lambda delay: now.__setitem__(0, now[0]+delay))
        self.assertEqual(calls, [.25, .5, .75, 1])
        with Image.open(BytesIO(data)) as grid:
            for i in range(4):
                red = grid.getpixel((40+512*(i%2), 40+384*(i//2)))[0]
                self.assertAlmostEqual(red, (i+1)*50, delta=4)

    def test_reflections_and_near_end(self):
        import audioop
        rng = random.Random(4)
        def noise(n):
            return struct.pack(f"<{n}h", *(rng.randint(-7000, 7000) for _ in range(n)))
        echo = duplex.Echo()
        echo.played(noise(4200))
        a = audioop.mul(echo.reference[20:660], 2, .7)
        b = audioop.mul(echo.reference[1024:1664], 2, .35)
        mix = audioop.add(a, b, 2)
        self.assertLess(audioop.rms(echo.clean(mix), 2), audioop.rms(mix, 2)*.15)
        near = noise(320)
        double = audioop.add(near, mix, 2)
        self.assertGreater(audioop.rms(echo.clean(double), 2), .8*audioop.rms(near, 2))
        for _ in range(14):
            echo.clean(bytes(640))
        self.assertEqual(echo.clean(a), a)

    def test_device_evidence_separate_signals(self):
        from skytop.diagnostics import Evidence
        result = Evidence("green black")
        result.observe("ready", None)
        result.observe("levels", (0, 700))
        result.observe("caption", "Black and green")
        self.assertIn("Color match unverified", result.report())
        self.assertIn("Mic signal unverified", result.report())
        self.assertIn("Output signal detected", result.report())
        result = Evidence("green black")
        result.observe("caption", "Green, ")
        result.observe("caption", "black.")
        self.assertIn("Color match detected", result.report())
        self.assertIn("Connection unverified", result.report())
