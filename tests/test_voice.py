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
