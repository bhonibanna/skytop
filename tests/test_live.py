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
