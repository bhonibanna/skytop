from concurrent.futures import ThreadPoolExecutor
import base64
import hashlib
import http.client
import secrets
import sys
import unittest
from unittest.mock import patch, Mock
from urllib.parse import parse_qs, urlsplit
from skytop import free_cloud as cloud


class FreeCloud(unittest.TestCase):
    def test_browser_return(self):
        challenge = []
        replies = []
        def redirect(url):
            params = parse_qs(urlsplit(url).query)
            challenge.append(params["code_challenge"][0])
            callback = urlsplit(params["callback_url"][0])
            for state in ("wrong", params["state"][0]):
                conn = http.client.HTTPConnection("127.0.0.1", callback.port, timeout=4)
                conn.request("GET", callback.path+"?code=fixture&state="+state,
                             headers={"Host": callback.netloc})
                replies.append(conn.getresponse().status)
                conn.close()

        def redeem(code, verifier):
            self.assertEqual(code, "fixture")
            expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=")
            self.assertEqual(challenge, [expected.decode()])
            return "credential"

        with ThreadPoolExecutor(1) as pool:
            self.assertEqual(cloud.login(lambda: False, lambda url: pool.submit(redirect, url),
                                         redeem, 6), "credential")
        self.assertEqual(replies, [400, 200])

    def test_stop_does_not_launch(self):
        launch = Mock()
        with self.assertRaises(InterruptedError):
            cloud.login(lambda: True, launch)
        launch.assert_not_called()

    def test_reject_paid_or_untrusted(self):
        cloud.authorize(cloud.BASE, cloud.MODEL, False)
        for args in [(cloud.BASE, "other", False), (cloud.BASE+"/other", cloud.MODEL, False),
                     (cloud.BASE, cloud.MODEL, True), (cloud.BASE, cloud.MODEL, False, "review")]:
            with self.assertRaises(ValueError):
                cloud.authorize(*args)

    @unittest.skipUnless(sys.platform == "win32", "Windows credential store")
    def test_windows_vault(self):
        with patch.object(cloud, "TARGET", "Skytop.Test."+secrets.token_hex(16)):
            try:
                cloud.save("fake-credential")
                self.assertEqual(cloud.load(), "fake-credential")
            finally:
                cloud.forget()
            self.assertIsNone(cloud.load())

    def test_free_vision_uses_one_request(self):
        from skytop import diagnostics
        with patch.object(diagnostics, "card", return_value=(object(), "red blue")), \
                patch.object(diagnostics, "Transport") as transport:
            query = transport.return_value.__enter__.return_value.query
            for response, passed in [("Left: Red, right: Blue.", True), ("blue red", False)]:
                query.reset_mock()
                query.return_value = response
                result = diagnostics.check(cloud.BASE, cloud.MODEL, "fake", False, lambda: False)
                self.assertEqual("passed" in result, passed)
                query.assert_called_once()
