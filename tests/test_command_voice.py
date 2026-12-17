import unittest
import struct
from skytop import command_voice as voice
from skytop import handsfree

class Speech(unittest.TestCase):
    def setUp(self):
        self.table = handsfree.vocabulary(dict(handsfree.catalog([]), chrome=("chrome",None)))
        self.quiet = bytes(640)
        self.word = struct.pack("<hh", 290, -290)*160

    def test_exact_routing(self):
        for sentence, expected in [("Open Chrome.", "open chrome"),
                                   ("Please open YouTube!", "open youtube"),
                                   ("Open You Tube.", "open youtube"),
                                   ("Open Google Chrome.", None),
                                   ("Stop.", "stop listening"),
                                   ("Do not open Chrome.", None),
                                   ("Open Chrome and pay.", None),
                                   ("open chrome?", "open chrome"),
                                   ("Open powershell.", None)]:
            self.assertEqual(voice.match(sentence,self.table),expected)

    def test_quiet_commands_and_pauses(self):
        segment = voice.Segmenter()
        frames = [self.quiet]*12 + [self.word]*22 + [self.quiet]*4 + [self.word]*9
        for block in frames+[self.quiet]*13:
            self.assertIsNone(segment.feed(block))
        self.assertIn(self.word*22, segment.feed(self.quiet))
        self.assertFalse(segment.active)

    def test_no_noise_or_long_partial(self):
        segment = voice.Segmenter()
        for n in [1,4,240]:
            for block in [self.word]*n + [self.quiet]*25:
                self.assertIsNone(segment.feed(block))

    def test_room_noise_recovery_and_low_volume(self):
        segment = voice.Segmenter()
        fan = struct.pack("<hh", 60, -60)*160
        for block in [fan]*270:
            self.assertIsNone(segment.feed(block))
        self.assertFalse(segment.active)
        for block in [self.word]*20 + [fan]*13:
            self.assertIsNone(segment.feed(block))
        self.assertIsNotNone(segment.feed(fan))
        soft = voice.Segmenter()
        for block in [fan]*22 + [self.quiet]*13:
            self.assertIsNone(soft.feed(block))
        self.assertIsNotNone(soft.feed(self.quiet))

    def test_decoder_loops(self):
        for text in ["Open Chrome "*12, "Open Chrome. Open Chrome."]:
            self.assertEqual(voice.match(text,self.table),"open chrome")
        for text in ["Open Chrome Open", "Open Chrome do not open Chrome",
                     "Open Chrome Open YouTube", "Open YouTube Open YouTube and pay"]:
            self.assertIsNone(voice.match(text,self.table))

    def test_cpu_selection(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fast = root / "SkytopASR-fast.exe"
            base = root / "SkytopASR.exe"
            self.assertEqual(voice.decoder(root, lambda feature: True), base)
            fast.touch()
            self.assertEqual(voice.decoder(root, lambda feature: False), base)
            self.assertEqual(voice.decoder(root, lambda feature: feature == 40), fast)
