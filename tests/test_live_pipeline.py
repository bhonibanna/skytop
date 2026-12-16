"""Synthetic duplex test. No Windows device, network, or real screen."""
import importlib.util
import subprocess
import sys
import unittest


@unittest.skipUnless(importlib.util.find_spec("PIL"), "Needs Pillow")
class Pipeline(unittest.TestCase):
    def test_combined_stream(self):
        script = """
from io import BytesIO
import base64, os, sys, threading, time
from unittest.mock import Mock
from PIL import Image
from skytop import live
sys.modules["pythoncom"] = Mock()
live.desktop.setup = lambda: None
os.environ["SKYTOP_LIVE_KEY"] = "synthetic"
sent = []
played = []
received_audio = threading.Event()
audible = threading.Event()
interrupted = threading.Event()
class Socket:
    def __init__(self, key):
        assert key == "synthetic"
        self.count = 0
    def send(self, payload):
        sent.append(payload)
        if "audio" in payload.get("realtimeInput", {}):
            received_audio.set()
    def receive(self):
        self.count += 1
        if self.count == 1:
            return {"setupComplete": {}}
        if self.count == 2:
            assert received_audio.wait(2)
            blob = {"mimeType":"audio/pcm;rate=24000", "data":base64.b64encode(bytes(960)).decode()}
            return {"serverContent":{"modelTurn":{"parts":[{"inlineData":blob}]}}}
        if self.count == 3:
            assert audible.wait(2)
            return {"serverContent":{"interrupted":True}}
        assert interrupted.wait(2)
        time.sleep(.03)
        raise OSError()
class Wave:
    def __init__(self, record):
        self.record = record
        self.pending = []
    def drain(self):
        if self.record:
            yield bytes(640)
    def queue(self, pcm):
        played.append(pcm)
        audible.set()
    def purge(self):
        interrupted.set()
live.Socket, live.duplex.Wave = Socket, Wave
pipe, view = Mock(), Mock()
buf = BytesIO()
Image.new("RGB", (1500, 900), "white").save(buf, format="PNG")
view.sample.return_value.png = buf.getvalue()
view.probe.return_value = "owned"
pipe.recv.return_value = (view, "owned", "gemini-fixture", 1)
live.session(pipe)
assert interrupted.is_set() and played == [bytes(960)]
assert sent[0]["setup"]["model"] == "models/gemini-fixture"
frame = sent[1]["realtimeInput"]["video"]
with Image.open(BytesIO(base64.b64decode(frame["data"]))) as image:
    assert image.format == "JPEG" and image.width == 1024
assert received_audio.is_set()
"""
        subprocess.run([sys.executable, "-c", script], check=True, timeout=10)
