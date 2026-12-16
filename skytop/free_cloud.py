"""Personal OpenRouter login. Only the fixed free router may use this credential."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import urllib.request
import webbrowser

BASE = "https://openrouter.ai/api/v1"
MODEL = "openrouter/free"
TARGET = "Skytop.OpenRouter.Free.v1"


def auth_url(port, state, verifier):
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=")
    return "https://openrouter.ai/auth?" + urlencode({
        "callback_url": f"http://localhost:{port}/callback",
        "code_challenge_method": "S256", "code_challenge": challenge.decode(),
        "key_label": "Skytop", "state": state})


def exchange(code, verifier):
    from .model import NoRedirect
    request = urllib.request.Request(BASE + "/auth/keys", json.dumps({
        "code": code, "code_verifier": verifier, "code_challenge_method": "S256"
    }).encode(), {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(request, timeout=15) as response:
        key = json.loads(response.read(16384))["key"]
    if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{16,1024}", key):
        raise ValueError("Invalid sign-in response")
    return key


def login(cancelled, launch=webbrowser.open, redeem=exchange, timeout=180):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    codes = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            params = parse_qs(url.query)
            code = params.get("code", [])
            valid = (self.headers.get("Host") == f"localhost:{self.server.server_port}"
                     and url.path == "/callback" and params.get("state") == [state]
                     and len(code) == 1 and len(code[0]) <= 2048 and "error" not in params)
            if valid:
                codes.append(code[0])
            self.send_response(200 if valid else 400)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b"Return to Skytop to check your connection." if valid
                             else b"Login not completed. Return to Skytop.")

    class Loopback(HTTPServer):
        allow_reuse_address = False

        def get_request(self):
            sock, addr = super().get_request()
            sock.settimeout(1)
            return sock, addr

        def handle_error(self, *_):
            pass

    with Loopback(("127.0.0.1", 0), Handler) as server:
        server.timeout = .15
        end = time.monotonic() + timeout
        if cancelled():
            raise InterruptedError()
        if not launch(auth_url(server.server_port, state, verifier)):
            raise RuntimeError("Browser unavailable")
        while not codes and not cancelled() and time.monotonic() < end:
            server.handle_request()
    if cancelled():
        raise InterruptedError()
    if not codes:
        raise TimeoutError()
    return redeem(codes[0], verifier)


def save(key):
    import win32cred as vault
    vault.CredWrite({"Type": vault.CRED_TYPE_GENERIC, "TargetName": TARGET,
                     "UserName": "Skytop", "CredentialBlob": key,
                     "Persist": vault.CRED_PERSIST_LOCAL_MACHINE}, 0)


def load():
    import win32cred as vault
    try:
        record = vault.CredRead(TARGET, vault.CRED_TYPE_GENERIC, 0)
    except Exception as exc:
        if getattr(exc, "winerror", None) == 1168:
            return None
        raise
    blob = record["CredentialBlob"]
    return blob if isinstance(blob, str) else blob.decode("utf-16-le")


def forget():
    import win32cred as vault
    try:
        vault.CredDelete(TARGET, vault.CRED_TYPE_GENERIC, 0)
    except Exception as exc:
        if getattr(exc, "winerror", None) != 1168:
            raise


def authorize(endpoint, selected, native, reviewer=""):
    if (endpoint, selected, native, reviewer) != (BASE, MODEL, False, ""):
        raise ValueError("Disconnect Free AI before changing providers, models or reviewer.")
