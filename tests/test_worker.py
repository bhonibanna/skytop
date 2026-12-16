import time
import unittest
from types import SimpleNamespace

from benchmarks.loopback import fixture
from skytop.transport import Transport


def stalled(pipe):
    pipe.recv()
    pipe.send(("partial", ("first", 1)))
    time.sleep(60)


class WorkerTests(unittest.TestCase):
    def test_kill_stalled_provider(self):
        seen = []
        with Transport(stalled) as transport:
            with self.assertRaises(InterruptedError):
                transport.query((), None, False, lambda: bool(seen),
                                lambda text, ms: seen.append(text), timeout=10)
        self.assertEqual(seen, ["first"])
        self.assertTrue(transport.pipe.closed)

    def test_real_request_across_processes(self):
        frame = SimpleNamespace(width=20, height=20, png=b"image")
        with fixture() as (url, paths), Transport() as transport:
            for native in (True, False):
                text, action = transport.query((url, "model", "", "ask"), frame,
                                               native, lambda: False)
                self.assertEqual(text, "fixture")
                self.assertEqual(action.kind, "click")
            self.assertEqual(len(paths), 2)
