from unittest import TestCase
from urllib.error import HTTPError
from unittest.mock import patch
from benchmarks.loopback import fixture
from skytop import model
from skytop.core import Action, Session


class Integration(TestCase):
    def test_loopback(self):
        with fixture() as (url, paths):
            for native in (True, False):
                result = model.ask(url, "m", "", "test", b"image", 10, 10, native)
                self.assertEqual(result, ("fixture", Action("click", 1, 2)))
            self.assertEqual(paths, ["/api/chat", "/chat/completions"])

    def test_no_redirect(self):
        with fixture() as (url, paths):
            with self.assertRaises(HTTPError):
                model.ask(url+"/redirect", "m", "dummy", "test", b"image", 10, 10)
            self.assertEqual(paths, ["/redirect/chat/completions"])

    def test_expired(self):
        session = Session()
        with patch("skytop.core.time.monotonic", side_effect=[0, 31]):
            session.propose(0, Action("click"), None)
            self.assertIsNone(session.consume(0))
