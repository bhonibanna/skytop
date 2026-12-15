from unittest import TestCase
from unittest.mock import Mock
from skytop.voice import playback


class SpeechTests(TestCase):
    def test_purge(self):
        speaker = Mock()
        speaker.WaitUntilDone.return_value = False
        playback(speaker, "<speak>", lambda: speaker.WaitUntilDone.called, Mock())
        self.assertEqual(speaker.Speak.call_args_list[0].args, ("<speak>", 17))
        speaker.Speak.assert_called_with("", 19)

    def test_cancelled_before_start(self):
        speaker = Mock()
        playback(speaker, "hello", lambda: True, Mock())
        speaker.Speak.assert_not_called()

    def test_complete(self):
        speaker = Mock()
        playback(speaker, "hello", lambda: False, Mock())
        speaker.Speak.assert_called_once_with("hello", 17)

    def test_phrase_interrupts_before_final(self):
        from skytop.voice import duplex
        speaker = Mock()
        words, events = [], []
        def pump():
            if events:
                speaker.Speak.assert_called_with("", 19)
                words.append("new instruction")
            events.append(True)
        result = duplex(speaker, "original", lambda: False, pump, lambda: bool(events), words)
        self.assertEqual(result, "new instruction")
        speaker.WaitUntilDone.assert_not_called()

    def test_silent_playback_finishes(self):
        from skytop.voice import duplex
        speaker = Mock()
        self.assertIsNone(duplex(speaker, "hello", lambda: False, Mock(), lambda: False, []))
        speaker.Speak.assert_called_once()

    def test_stop_suppresses_final(self):
        from skytop.voice import duplex
        speaker = Mock()
        words = []
        self.assertIsNone(duplex(speaker, "hello", lambda: bool(words),
                                 lambda: words.append("late"), lambda: False, words))
        speaker.Speak.assert_called_with("", 19)

    def test_pump_failure_purges_speech(self):
        speaker = Mock()
        with self.assertRaises(RuntimeError):
            playback(speaker, "read", lambda: False, Mock(side_effect=RuntimeError))
        speaker.Speak.assert_called_with("", 19)


class NarrationTests(TestCase):
    def test_interrupt_and_drop_superseded(self):
        from skytop.voice import Narrator
        from threading import Event
        started, proceed, finished = Event(), Event(), Event()
        outputs = []
        interrupted = []
        failed = Mock()

        def speak(text, cancelled):
            outputs.append(text)
            if text == "first":
                started.set()
                proceed.wait(2)
                interrupted.append(cancelled())
            else:
                finished.set()

        with Narrator(lambda: False, failed, speak) as narrator:
            narrator.submit("first")
            self.assertTrue(started.wait(2))
            narrator.submit(" first  ")
            self.assertEqual(narrator.version, 1)
            narrator.submit("obsolete")
            narrator.submit("latest")
            proceed.set()
            self.assertTrue(finished.wait(2))
        self.assertEqual(outputs, ["first", "latest"])
        self.assertEqual(interrupted, [True])
        failed.assert_not_called()

    def test_cancelled_generation_is_silent(self):
        from skytop.voice import Narrator
        speak = Mock()
        with Narrator(lambda: True, Mock(), speak) as narrator:
            narrator.submit("private text")
        speak.assert_not_called()
