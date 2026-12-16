"""Local, bounded UI Automation scroll workflows. No synthetic keyboard or mouse."""
from dataclasses import dataclass
import math
import time
from . import accessibility, desktop, inspect_window, local_actions as local

NAMES = {label.lower(): label for label in inspect_window.PREVIEW_CLASSES.values()}


def parse(text):
    steps = []
    for part in text.split(","):
        if ":" in part:
            app, direction = local.parse_edit(part)
        else:
            name, _, direction = " ".join(part.lower().split()).rpartition(" ")
            if name not in NAMES or direction not in ("up", "down"):
                raise ValueError("Try Edge down, Notepad insert: Draft.")
            app = NAMES[name]
        if len(steps) >= 4 or any(old == app for old, _ in steps):
            raise ValueError("Use up to four distinct apps.")
        steps.append((app, direction))
    return tuple(steps)


@dataclass(frozen=True)
class Step:
    app: str
    direction: str
    target: desktop.Target
    runtime: tuple
    position: float


def probe(app):
    if app == "Notepad":
        return desktop.identify()
    name, target = inspect_window.identify()
    if app not in NAMES.values() or name != app:
        raise RuntimeError("Wrong workflow window")
    return target


def resolve(app, direction, target):
    if probe(app) != target:
        raise InterruptedError()
    automation = accessibility.client()
    from comtypes.gen.UIAutomationClient import IUIAutomationScrollPattern
    node = automation.GetFocusedElement()
    if not node or not node.CurrentHasKeyboardFocus:
        raise RuntimeError("Missing focus")
    parent = automation.RawViewWalker.GetParentElement
    accessibility.validate_path(target, node, parent)
    for _ in range(accessibility.MAX_PARENTS):
        if not node or node.CurrentProcessId != target.pid or node.CurrentIsPassword:
            break
        if node.CurrentControlType in (50008, 50028, 50030, 50033, 50036):
            raw = node.GetCurrentPattern(10004)
            if raw:
                pattern = raw.QueryInterface(IUIAutomationScrollPattern)
                if pattern.CurrentVerticallyScrollable:
                    runtime = tuple(node.GetRuntimeId())
                    pos = pattern.CurrentVerticalScrollPercent
                    if (not runtime or node.CurrentIsOffscreen or not node.CurrentIsEnabled
                            or not math.isfinite(pos) or not 0 <= pos <= 100 or probe(app) != target):
                        break
                    return Step(app, direction, target, runtime, pos), pattern
        if node.CurrentNativeWindowHandle == target.hwnd:
            break
        node = parent(node)
    raise RuntimeError("No verified scrolling surface")


def bind(app, direction, target):
    if isinstance(direction, local.Edit):
        if probe(app) != target:
            raise InterruptedError()
        step, value = local.resolve(app, direction, target)
        if (value is not None and value.CurrentValue != "") or probe(app) != target:
            raise InterruptedError()
        return step
    step, _ = resolve(app, direction, target)
    if step.position == (100 if direction == "down" else 0):
        raise RuntimeError("Already at scroll limit")
    return step


def activate(step, guard):
    import win32gui as gui
    import win32process
    hwnd = step.target.hwnd
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    name = desktop.process_name(pid)
    cls = gui.GetClassName(hwnd)
    identity = "Notepad" if name == "notepad.exe" and cls.lower() == "notepad" else inspect_window.preview_app(name, cls)
    if (pid != step.target.pid or gui.IsIconic(hwnd) or not gui.IsWindowVisible(hwnd)
            or desktop.client_bounds(gui, step.target.editor) != step.target.bounds
            or identity != step.app):
        raise InterruptedError()
    guard()
    gui.SetForegroundWindow(hwnd)
    for _ in range(15):
        guard()
        if gui.GetForegroundWindow() == hwnd:
            return
        time.sleep(.02)
    raise InterruptedError()


def execute(steps, stopped, update, *, focus=activate, lookup=resolve, stamp=desktop.last_input,
            clock=time.monotonic, sleep=time.sleep):
    if not 1 <= len(steps) <= 4 or len({s.app for s in steps}) != len(steps):
        raise ValueError("Invalid workflow")
    initial = stamp()
    deadline = clock() + 12

    def guard():
        if stopped() or clock() >= deadline or stamp() != initial:
            raise InterruptedError()

    for index, step in enumerate(steps, 1):
        if isinstance(step, local.Binding):
            guard()
            focus(step, guard)
            local.apply(step, guard, probe)
            update(index, step)
            continue
        if step.app not in NAMES.values() or step.direction not in ("up", "down"):
            raise ValueError("Unsupported step")
        guard()
        focus(step, guard)
        current, pattern = lookup(step.app, step.direction, step.target)
        if current != step:
            raise InterruptedError()
        guard()
        pattern.Scroll(2, 3 if step.direction == "down" else 0)
        for _ in range(10):
            sleep(.06)
            guard()
            after, _ = lookup(step.app, step.direction, step.target)
            guard()
            if after.runtime != step.runtime or after.target != step.target:
                raise InterruptedError()
            delta = after.position - step.position
            if delta:
                if (delta > 0) != (step.direction == "down"):
                    raise InterruptedError()
                update(index, step)
                break
        else:
            raise RuntimeError("No verified movement")


def scroll_plan(text):
    """Parse a narrowly bounded spoken or typed sequence, never arbitrary code."""
    import re
    parts = re.split(r"\s+(?:and\s+)?then\s+", " ".join(text.lower().split()).rstrip("."))
    commands = []
    for part in parts:
        match = re.fullmatch(r"(?:scroll )?([a-z ]+) (up|down)", part)
        if not match or match[1] not in NAMES:
            raise ValueError("Try scroll Edge down then scroll Word up")
        commands.append(f"{match[1]} {match[2]}")
    return parse(", ".join(commands))


def unique_targets(plan, windows):
    targets = []
    for app, direction in plan:
        matches = [target for name, target in windows if name == app]
        if len(matches) != 1 or direction not in ("up", "down") or app not in NAMES.values():
            raise ValueError("Open exactly one visible, restored window for each app.")
        targets.append(Step(app, direction, matches[0], (), 0))
    return targets


def discover(plan):
    import win32gui as gui
    import win32process
    windows = []
    def collect(hwnd, _):
        if gui.IsWindowVisible(hwnd) and not gui.IsIconic(hwnd) and gui.IsWindowEnabled(hwnd):
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                name = inspect_window.preview_app(desktop.process_name(pid), gui.GetClassName(hwnd))
                windows.append((name, desktop.Target(hwnd, pid, desktop.client_bounds(gui, hwnd), hwnd)))
            except Exception:
                pass
        return True
    gui.EnumWindows(collect, None)
    return unique_targets(plan, windows)


def prepare(targets, stopped, *, stamp=desktop.last_input, focus=activate, bind_step=bind):
    initial = stamp()
    deadline = time.monotonic()+8
    def guard():
        if stopped() or stamp() != initial or time.monotonic() >= deadline:
            raise InterruptedError()
    bound = []
    for step in targets:
        guard()
        focus(step, guard)
        guard()
        bound.append(bind_step(step.app, step.direction, step.target))
        guard()
    return tuple(bound)
