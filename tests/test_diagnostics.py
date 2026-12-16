import unittest
from unittest.mock import patch
from skytop import diagnostics, core, model


class Diagnostics(unittest.TestCase):
    def test_invalid_endpoints(self):
        for url in ("https://@example.org", "https://a\\b", "https://example.org:0",
                    "https://example.org:99999", "https://foo%40example.org", "https://a\nb"):
            with self.assertRaises(ValueError):
                model.endpoint_url(url)

    def test_duplicate_action(self):
        with self.assertRaises(ValueError):
            core.parse_plan('{"reply":"ok","action":null,"action":null}', 1, 1)

    @patch("skytop.diagnostics.card", return_value=(object(), "blue yellow"))
    @patch("skytop.diagnostics.Transport")
    def test_probe_rejects_actions(self, transport, _):
        query = transport.return_value.__enter__.return_value.query
        query.return_value = ("blue yellow", core.Action("click"))
        self.assertIn("failed", diagnostics.check("base", "model", "", False, lambda: False))
        query.assert_called_once()

    @patch("skytop.diagnostics.card", return_value=(object(), "red black"))
    @patch("skytop.diagnostics.Transport")
    def test_probe_success(self, transport, _):
        def run(*args):
            if len(args) == 4:
                return "red black", None
            args[4]("red", 23)
            return "red black"
        transport.return_value.__enter__.return_value.query.side_effect = run
        self.assertIn("23 ms", diagnostics.check("base", "model", "", True, lambda: False))
