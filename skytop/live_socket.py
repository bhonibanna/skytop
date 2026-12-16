"""Fixed-host WinHTTP WebSocket. No redirects or credentials in URLs."""
import ctypes as c
from ctypes import wintypes as w
import json


_HOST = "generativelanguage.googleapis.com"
_PORT = 443
_FLAGS = 0x00800000


class Socket:
    def __init__(self, key):
        if not key or not key.isascii() or not key.replace("-", "").replace("_", "").isalnum():
            raise ValueError("Invalid Live key")
        dll = c.WinDLL("winhttp", winmode=0x800)
        def bind(name, result, *types):
            fn = getattr(dll, "WinHttp"+name)
            fn.argtypes, fn.restype = types, result
            return fn
        H, S, D, P = w.HANDLE, w.LPCWSTR, w.DWORD, c.c_void_p
        def need(value):
            if not value:
                raise OSError("Live connection failed")
            return value
        session = need(bind("Open", H, S, D, S, S, D)("Skytop", 1, None, None, 0))
        need(bind("SetTimeouts", w.BOOL, H, c.c_int, c.c_int, c.c_int, c.c_int)(
            session, 5000, 5000, 5000, 10000))
        connection = need(bind("Connect", H, H, S, w.WORD, D)(
            session, _HOST, _PORT, 0))
        path = "/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
        request = need(bind("OpenRequest", H, H, S, S, S, S, P, D)(
            connection, "GET", path, None, None, None, _FLAGS))
        option = bind("SetOption", w.BOOL, H, D, P, D)
        need(option(request, 88, c.byref(D(0)), 4))  # redirect policy NEVER
        need(option(request, 114, None, 0))  # upgrade
        need(bind("SendRequest", w.BOOL, H, S, D, P, D, D, c.c_size_t)(
            request, "x-goog-api-key: "+key+"\r\n", -1, None, 0, 0, 0))
        need(bind("ReceiveResponse", w.BOOL, H, P)(request, None))
        self.handle = need(bind("WebSocketCompleteUpgrade", H, H, c.c_size_t)(request, 0))
        self.write = bind("WebSocketSend", D, H, D, P, D)
        self.read = bind("WebSocketReceive", D, H, P, D, P, P)

    def send(self, obj):
        data = json.dumps(obj, separators=(",", ":")).encode()
        if self.write(self.handle, 2, data, len(data)):
            raise OSError("Live send failed")

    def receive(self):
        buf = c.create_string_buffer(65536)
        size, kind = w.DWORD(), w.DWORD()
        data = bytearray()
        for _ in range(128):
            if self.read(self.handle, buf, len(buf), c.byref(size), c.byref(kind)) or kind.value > 3:
                raise OSError("Live closed")
            data.extend(buf.raw[:size.value])
            if len(data) > 2_000_000:
                break
            if kind.value in (0, 2):
                return json.loads(data)
        raise ValueError("Oversized message")
