"""Synthetic image, real HTTP, zero inference. No desktop or external network."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
import json
from statistics import median, quantiles
import threading
from skytop.freefall_clock import SessionClock, ms
from skytop import model


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.server.paths.append(self.path)
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.startswith("/redirect"):
            self.send_response(307)
            self.send_header("Location", "/other")
            self.end_headers()
            return
        native = self.path == "/api/chat"
        if native != ("images" in payload["messages"][1]):
            self.send_error(400)
            return
        plan = {"reply": "fixture", "action": {"kind": "click", "x": 1, "y": 2}}
        message = {"message": {"content": json.dumps(plan)}}
        body = json.dumps(message if native else {"choices": [message]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@contextmanager
def fixture(handler=Fixture):
    with HTTPServer(("127.0.0.1", 0), handler) as server:
        server.paths = []
        thread = threading.Thread(target=server.serve_forever, args=(.01,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", server.paths
        finally:
            server.shutdown()
            thread.join()


def main():
    from PIL import Image, ImageDraw
    frame = Image.new("RGB", (1280, 720), "white")
    draw = ImageDraw.Draw(frame)
    for line in range(30):
        draw.text((20, line*22), f"Disposable test line {line} " * 8, fill="black")
    clock = SessionClock()
    with fixture() as (url, _):
        for native in (False, True):
            times = []
            for _ in range(50):
                start = clock.now()
                buf = BytesIO()
                frame.save(buf, "PNG", compress_level=2)
                _, action = model.ask(url, "fixture", "", "inspect", buf.getvalue(),
                                      *frame.size, native=native)
                if (action.x, action.y) != (1, 2):
                    raise AssertionError("Unexpected plan")
                times.append(ms(start, clock.now()))
            p95 = quantiles(times, n=100, method="inclusive")[94]
            print(f"native={native} n=50 p50={median(times):.2f} ms p95={p95:.2f} ms")


if __name__ == "__main__":
    main()
