"""Exercise the native WinHTTP upgrade against a loopback fixture only."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import sys
import threading
import unittest
from unittest.mock import patch
from skytop import live_socket


class Handshake(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.key = self.headers.get("x-goog-api-key")
        token = self.headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", base64.b64encode(hashlib.sha1(token.encode()).digest()).decode())
        self.end_headers()
        self.connection.settimeout(4)
        header = self.rfile.read(2)
        mask = self.rfile.read(4)
        payload = self.rfile.read(header[1] & 127)
        self.server.payload = bytes(x ^ mask[i % 4] for i, x in enumerate(payload))
        data = b'{"setupComplete":{}}'
        self.wfile.write(bytes([130, len(data)]) + data)
        self.wfile.flush()
        self.close_connection = True


class NativeSocket(unittest.TestCase):
    def test_reject_header_injection(self):
        with self.assertRaises(ValueError):
            live_socket.Socket("test\r\nother")

    @unittest.skipUnless(sys.platform == "win32", "Windows WinHTTP")
    def test_upgrade(self):
        with HTTPServer(("127.0.0.1", 0), Handshake) as server:
            thread = threading.Thread(target=server.handle_request, daemon=True)
            thread.start()
            with patch.multiple(live_socket, _HOST="127.0.0.1", _PORT=server.server_port, _FLAGS=0):
                socket = live_socket.Socket("dummy")
                socket.send({"a": 1})
                self.assertEqual(socket.receive(), {"setupComplete": {}})
            thread.join(5)
            self.assertEqual(server.key, "dummy")
            self.assertEqual(server.payload, b'{"a":1}')
