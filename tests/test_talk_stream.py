"""Interrupt a real local HTTP stream. Windows uses speech into memory only."""
import json
import sys
import time
import unittest
from unittest.mock import Mock
from benchmarks.loopback import Fixture, fixture
from skytop.conversation import Input, run
from skytop.desktop import Context


class Replies(Fixture):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.server.paths.append(self.path)
        self.send_response(200)
        self.end_headers()
        native = self.path == "/api/chat"
        first = len(self.server.paths) == 1
        text = "Cancel this. More" if first else "Replacement answer."
        if native:
            payload = {"message": {"content": text}, "done": not first}
            data = json.dumps(payload) + "\n"
        else:
            data = "data: " + json.dumps({"choices": [{"delta": {"content": text}}]}) + "\n\n"
            if not first:
                data += "data: [DONE]\n\n"
        self.wfile.write(data.encode())
        self.wfile.flush()
        if first:
            time.sleep(.3)


class TalkStream(unittest.TestCase):
    def test_replace_inflight(self):
        for native in (True, False):
            with self.subTest(native=native), fixture(Replies) as (url, paths):
                speaker = Mock()
                if sys.platform == "win32":
                    import win32com.client as com
                    speaker = com.Dispatch("SAPI.SpVoice")
                    memory = com.Dispatch("SAPI.SpMemoryStream")
                    speaker.AudioOutputStream = memory
                results = []
                replace = []
                def show(state, text):
                    if state == "Answering" and text.startswith("Cancel"):
                        replace.append(True)
                    if state == "Complete":
                        results.append(text)
                        source.final("stop")
                source = Input(show)
                source.final("describe")
                def pump():
                    if replace:
                        replace.pop()
                        source.final("new question")
                start = time.monotonic()
                run(source, pump, speaker, lambda: Context(None, b"fixture", 1, 1),
                    lambda: time.monotonic() - start < 12, (url, "fixture", ""), native, show)
                self.assertEqual(results, ["Replacement answer."])
                self.assertEqual(len(paths), 2)
                if sys.platform == "win32":
                    self.assertTrue(memory.GetData())
                else:
                    self.assertEqual([c.args for c in speaker.Speak.call_args_list],
                                     [("Cancel this.", 17), ("", 19), ("Replacement answer.", 17)])
