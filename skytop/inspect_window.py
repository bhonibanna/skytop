"""One local WGC snapshot, one explicit preview, no actuation path."""
from dataclasses import dataclass, field
from io import BytesIO

from . import accessibility, desktop, wgc
from .transport import Transport

APPS = {"mspaint.exe": "Paint", "calculatorapp.exe": "Calculator"}


@dataclass(frozen=True)
class Snapshot:
    app: str
    png: bytes = field(repr=False)
    width: int
    height: int


def identify():
    import win32gui as gui
    import win32process
    hwnd = gui.GetForegroundWindow()
    if not hwnd or gui.IsIconic(hwnd) or not gui.IsWindowEnabled(hwnd):
        raise RuntimeError("Select an available window")
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    name = desktop.process_name(pid)
    if name not in APPS:
        raise RuntimeError("Unsupported inspection target")
    return APPS[name], desktop.Target(hwnd, pid, desktop.client_bounds(gui, hwnd), hwnd)


def capture(limit, cancelled, expected=None):
    app, target = identify()
    if expected is not None and (app, target) != expected:
        raise InterruptedError()
    accessibility.check(target)
    if cancelled() or identify() != (app, target):
        raise InterruptedError()
    image = wgc.grab(target)
    accessibility.check(target)
    if cancelled() or identify() != (app, target):
        raise InterruptedError()
    image.thumbnail(limit)
    data = BytesIO()
    image.save(data, format="PNG")
    return Snapshot(app, data.getvalue(), *image.size)


def describe(snapshot, config, native, cancelled, progress):
    if type(snapshot) is not Snapshot or cancelled():
        raise InterruptedError()
    with Transport() as transport:
        return transport.query(config, snapshot, native, cancelled, progress)


@dataclass(frozen=True)
class LiveView:
    """A session selects exactly one app before consent and binds one target."""
    app: str

    def __post_init__(self):
        if self.app not in ("Notepad", *APPS.values()):
            raise ValueError("Unsupported live session")

    @property
    def region(self):
        return "Notepad editor" if self.app == "Notepad" else self.app + " entire client area"

    def probe(self):
        if self.app == "Notepad":
            return desktop.identify()
        app, target = identify()
        if app != self.app:
            raise RuntimeError("Wrong app")
        return target

    def sample(self, target, cancelled, cache=None):
        if cancelled():
            raise InterruptedError()
        if self.app == "Notepad":
            if target.editor == target.hwnd:
                raise RuntimeError("Not an editor")
            return desktop.capture(target, cache=cache)
        return capture((1600, 1000), cancelled, expected=(self.app, target))
