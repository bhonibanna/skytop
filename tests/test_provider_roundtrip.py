"""Use actual HTTP, worker isolation, image decoding and stream parsing."""
import base64
from io import BytesIO
import json
from unittest import TestCase, skipUnless
from importlib.util import find_spec

from benchmarks.loopback import Fixture, fixture
from skytop import diagnostics


class ColorServer(Fixture):
    def do_POST(self):
        from PIL import Image, ImageColor
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user = payload["messages"][1]
        native = self.path == "/api/chat"
        if native:
            encoded, = user["images"]
        else:
            image = user["content"][1]["image_url"]["url"]
            encoded = image.split(",", 1)[1]
        with Image.open(BytesIO(base64.b64decode(encoded, validate=True))) as card:
            names = {ImageColor.getrgb(name): name for name in diagnostics.COLORS}
            colors = [names[card.getpixel(point)] for point in [(80, 80), (240, 80)]]
        self.server.paths.append((self.path, payload["stream"]))
        parts = [colors[0], " " + colors[1]]
        if "Write the reply string first" in payload["messages"][0]["content"]:
            if native and payload.get("format") != "json":
                self.send_error(400)
                return
            parts = ['{"reply":"' + colors[0], ' ' + colors[1] + '","action":null}']
        if not payload["stream"]:
            plan = {"reply": " ".join(colors), "action": None}
            item = {"message": {"content": json.dumps(plan)}}
            body = json.dumps(item if native else {"choices": [item]}).encode()
        elif native:
            body = b"".join(json.dumps({"message": {"content": part}, "done": i == 1}).encode()
                            + b"\n" for i, part in enumerate(parts))
        else:
            body = b"".join(b"data: " + json.dumps({"choices": [{"delta": {"content": part}}]}).encode()
                            + b"\n\n" for part in parts) + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@skipUnless(find_spec("PIL"), "Install Pillow to test actual PNG transport")
class RoundTrip(TestCase):
    def test_test_model(self):
        with fixture(ColorServer) as (url, paths):
            for native in (True, False):
                report = diagnostics.check(url, "synthetic", "", native, lambda: False)
                self.assertIn("Watch passed", report)
            self.assertEqual(paths, [(path, stream) for path in ("/api/chat", "/chat/completions")
                                     for stream in (False, True)])

    def test_streamed_plan_and_watch(self):
        with fixture(ColorServer) as (url, paths):
            for native in (False, True):
                report = diagnostics.check(url, "synthetic", "", native, lambda: False, streaming=True)
                self.assertIn("Watch passed", report)
            self.assertEqual(len(paths), 4)
            self.assertTrue(all(stream for _, stream in paths))
