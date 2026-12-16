"""Windows PCM duplex. All handles live in the disposable Live process."""
import ctypes as c
from collections import deque
from ctypes import wintypes as w


class Format(c.Structure):
    _pack_ = 2
    _fields_ = [("tag", w.WORD), ("channels", w.WORD), ("rate", w.DWORD),
                ("bps", w.DWORD), ("align", w.WORD), ("bits", w.WORD), ("extra", w.WORD)]


class Header(c.Structure):
    _fields_ = [("data", c.c_void_p), ("size", w.DWORD), ("used", w.DWORD),
                ("user", c.c_size_t), ("flags", w.DWORD), ("loops", w.DWORD),
                ("next", c.c_void_p), ("reserved", c.c_size_t)]


def check(result):
    if result:
        raise OSError("Windows audio unavailable")


class Wave:
    def __init__(self, record):
        dll = c.WinDLL("winmm", winmode=0x800)
        prefix = "waveIn" if record else "waveOut"
        self.device = w.HANDLE()
        self.pending = deque()
        self.dll, self.prefix = dll, prefix
        rate = 16000 if record else 24000
        fmt = Format(1, 1, rate, rate*2, 2, 16, 0)
        check(getattr(dll, prefix+"Open")(c.byref(self.device), -1, c.byref(fmt),
                                          c.c_size_t(), c.c_size_t(), 0))
        if record:
            for _ in range(6):
                self.queue(bytes(640))
            self.call("Start")

    def call(self, op, *args):
        check(getattr(self.dll, self.prefix+op)(self.device, *args))

    def queue(self, data):
        buf = c.create_string_buffer(data, len(data))
        header = Header(c.addressof(buf), len(data))
        args = c.byref(header), c.sizeof(header)
        self.call("PrepareHeader", *args)
        self.pending.append((buf, header))
        self.call("AddBuffer" if self.prefix == "waveIn" else "Write", *args)

    def drain(self):
        while self.pending and self.pending[0][1].flags & 1:
            buf, header = self.pending[0]
            self.call("UnprepareHeader", c.byref(header), c.sizeof(header))
            self.pending.popleft()
            if self.prefix == "waveIn":
                self.queue(bytes(640))
                yield buf.raw[:header.used]
            else:
                yield buf.raw

    def purge(self):
        self.call("Reset")
        list(self.drain())


class Echo:
    """Estimate up to three delayed playback paths per 20 ms block."""
    def __init__(self):
        self.reference = b""
        self.quiet = 0
        self.state = None

    def played(self, pcm):
        import audioop
        self.quiet = 0
        converted, self.state = audioop.ratecv(pcm, 2, 1, 24000, 16000, self.state)
        self.reference = (self.reference + converted)[-8000:]

    def clean(self, pcm):
        import audioop
        self.quiet += 1
        if self.quiet > 13:
            self.reference = b""
            self.state = None
        if len(pcm) != 640 or len(self.reference) < len(pcm):
            return pcm
        for _ in range(3):
            level = audioop.rms(pcm, 2)
            if level < 40:
                break
            offset, _ = audioop.findfit(self.reference, pcm)
            match = self.reference[offset*2:offset*2+len(pcm)]
            if audioop.rms(match, 2) < 40:
                break
            gain = audioop.findfactor(pcm, match)
            if abs(gain) > 2:
                break
            residual = audioop.add(pcm, audioop.mul(match, 2, -gain), 2)
            if audioop.rms(residual, 2) >= .8 * level:
                break
            pcm = residual
        return pcm
