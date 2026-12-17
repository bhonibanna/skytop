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


PREVIEW_CLASSES = {
    ("explorer.exe", "CabinetWClass"): "File Explorer",
    ("chrome.exe", "Chrome_WidgetWin_1"): "Chrome",
    ("msedge.exe", "Chrome_WidgetWin_1"): "Edge",
    ("winword.exe", "OpusApp"): "Word",
    ("excel.exe", "XLMAIN"): "Excel",
    ("powerpnt.exe", "PPTFrameClass"): "PowerPoint",
}


def preview_app(name, window_class):
    app = APPS.get(name) or PREVIEW_CLASSES.get((name, window_class))
    if not app:
        raise RuntimeError("Unsupported inspection target")
    return app


def crop(snapshot, box):
    from PIL import Image
    x, y, right, bottom = box
    if not (0 <= x < right <= snapshot.width and 0 <= y < bottom <= snapshot.height):
        raise ValueError("Invalid selection")
    with Image.open(BytesIO(snapshot.png)) as source:
        if source.size != (snapshot.width, snapshot.height):
            raise ValueError("Image mismatch")
        region = source.crop(box).convert("RGB")
        region.info.clear()
        out = BytesIO()
        region.save(out, format="PNG")
        return Snapshot(snapshot.app, out.getvalue(), *region.size)


def identify():
    import win32gui as gui
    import win32process
    hwnd = gui.GetForegroundWindow()
    if not hwnd or gui.IsIconic(hwnd) or not gui.IsWindowEnabled(hwnd):
        raise RuntimeError("Select an available window")
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    name = desktop.process_name(pid)
    app = preview_app(name, gui.GetClassName(hwnd))
    return app, desktop.Target(hwnd, pid, desktop.client_bounds(gui, hwnd), hwnd)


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


class WatchView(LiveView):
    """Read-only Watch has a wider allowlist than microphone/video Live."""
    def __post_init__(self):
        if self.app not in PREVIEW_CLASSES.values():
            super().__post_init__()
