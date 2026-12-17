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
        frames = [self.quiet]*12 + [self.word]*22 + [self.quiet]*15 + [self.word]*9
        for block in frames+[self.quiet]*17:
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
        for block in [self.word]*20 + [fan]*17:
            self.assertIsNone(segment.feed(block))
        self.assertIsNotNone(segment.feed(fan))
        soft = voice.Segmenter()
        for block in [fan]*22 + [self.quiet]*17:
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

    def test_explicit_chrome_route(self):
        from pathlib import Path
        from unittest.mock import patch
        table = voice.site_commands(self.table)
        chrome = Path("browser/chrome.exe")
        run = handsfree.BrowserSession(chrome, lambda: False)
        phrase = voice.match("Open YouTube on Google Chrome.", table)
        self.assertEqual(phrase, "open youtube in chrome")
        self.assertIsNone(voice.match("Do not open YouTube in Chrome", table))
        self.assertIsNone(voice.match("Open example.com in Chrome", table))
        self.assertEqual(voice.match("Stop listening. Stop listening.", table), "stop listening")
        with patch.object(handsfree.subprocess, "Popen") as launch:
            with self.assertRaises(FileNotFoundError):
                handsfree.BrowserSession(None,lambda:False)(table[phrase])
            with self.assertRaises(ValueError):
                run(("chrome_site","file:///private"))
            handsfree.BrowserSession(chrome,lambda:True)(table[phrase])
            launch.assert_not_called()
            run(table[phrase])
            launch.assert_called_once_with([str(chrome),"--new-tab",handsfree.SITES["youtube"]],cwd=chrome.parent)
            run(table[voice.match("Open Chat GPT.", table)])
            self.assertEqual(launch.call_args.args[0], [str(chrome),"--new-tab","https://chatgpt.com/"])

    def test_laptop_transcripts(self):
        repeated = "Open file explorer. Open file explorer. Open file explorer. Open file explorer. Open"
        self.assertEqual(voice.match(repeated,self.table), "open file explorer")
        for wrong in ["YouTube and Throne.", "Open file explorer. Open", repeated+" Gmail"]:
            self.assertIsNone(voice.match(wrong,self.table))
        self.assertTrue(voice.retry_allowed("YouTube and Throne.", .7))
        for text in ["Don't open YouTube", "no", "Stop", "never open chrome"]:
            self.assertFalse(voice.retry_allowed(text,.6))
        self.assertFalse(voice.retry_allowed("",1.9))

class DialogueTests(unittest.TestCase):
    def test_preview_fresh_confirmation_and_followup(self):
        d = voice.Dialogue()
        self.assertIn("java",d.resolve("Hey Jarvis, search YouTube for Java.",10,9)[0])
        self.assertIsNone(d.resolve("confirm search",11,9)[1])
        self.assertIsNone(d.resolve("confirm search",12,11)[1])
        d.resolve("search for Java on YouTube",20,19)
        action = d.resolve("Confirm search.",22,21)[1]
        self.assertEqual(action,("search",("youtube","java")))
        d.remember(action,22)
        self.assertIsNone(d.resolve("confirm search",23,22)[1])
        d.resolve("Now search that on Google",26,25)
        self.assertEqual(d.preview,("google","java",26))
        self.assertIsNone(d.resolve("cancel",27,26)[1])
        self.assertIsNone(d.preview)
        d.resolve("same on google",85,84)
        self.assertIsNone(d.preview)

    def test_expiry_refusal_and_context(self):
        d = voice.Dialogue()
        d.remember(("site",handsfree.SITES["youtube"]),10)
        d.resolve("search for guitar lessons",12,11)
        self.assertEqual(d.preview[0],"youtube")
        self.assertIsNone(d.resolve("confirm search",24,23)[1])
        self.assertIsNone(d.resolve("don't search google for my address",26,25)[0])
        self.assertIsNone(d.preview)
        self.assertIn("Local time",d.resolve("Jarvis, what time is it?",30,29)[0])
        self.assertIn("Today",d.resolve("What day is it?",32,31)[0])

    def test_encoded_search(self):
        from pathlib import Path
        from unittest.mock import patch
        browser = handsfree.BrowserSession(Path("chrome.exe"),lambda:False)
        with patch.object(handsfree.subprocess,"Popen") as launch:
            browser(("chrome",None))
            browser(("search",("youtube","c++ & #1")))
            self.assertEqual(launch.call_args.args[0][-1],
                             "https://www.youtube.com/results?search_query=c%2B%2B+%26+%231")
            with self.assertRaises(KeyError):
                browser(("search",("file","anything")))
            self.assertEqual(launch.call_count,2)
