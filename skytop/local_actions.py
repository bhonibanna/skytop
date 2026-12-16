"""Explicit local commands, never decoded from model output."""
from dataclasses import dataclass, field
import re
from urllib.parse import urlsplit
from . import accessibility, desktop

LABELS = {"title", "notes", "description", "comment", "search", "subject"}


def address(text):
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~/-]*)?", text):
        raise ValueError("Enter an HTTPS address without credentials, query or fragment.")
    host = urlsplit(text).hostname
    labels = host.split(".")
    if (len(host) > 253 or len(text) > 500 or len(labels) < 2 or not labels[-1].isalpha()
            or any(p.startswith("xn--") or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", p)
                   for p in labels)):
        raise ValueError("Use a plain domain name.")
    return text


@dataclass(frozen=True)
class Edit:
    label: str
    text: str = field(repr=False)


def parse_edit(part):
    head, _, value = part.partition(":")
    tokens = head.lower().split()
    value = value.strip()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 .!?_-]{0,119}", value):
        raise ValueError("Use up to 120 simple characters for each field.")
    if tokens == ["notepad", "insert"]:
        return "Notepad", Edit("insert", value)
    if (len(tokens) == 3 and tokens[0] in ("chrome", "edge") and tokens[1] == "fill"
            and tokens[2] in LABELS):
        return tokens[0].capitalize(), Edit(tokens[2], value)
    raise ValueError("Use Edge fill title: Draft or Notepad insert: Draft")


@dataclass(frozen=True)
class Binding:
    app: str
    direction: Edit
    target: desktop.Target
    runtime: tuple
    title: str = field(repr=False)
    context: object = field(repr=False)


def field_info(node, parent, target, label):
    accessibility.validate_path(target, node, parent)
    if (label not in LABELS or node.CurrentControlType != 50004 or node.CurrentIsOffscreen
            or not node.CurrentHasKeyboardFocus or node.CurrentName.strip().lower() != label):
        raise RuntimeError("Unexpected field")
    runtime = tuple(node.GetRuntimeId())
    for _ in range(accessibility.MAX_PARENTS):
        node = parent(node)
        if not node or node.CurrentNativeWindowHandle == target.hwnd:
            break
        if node.CurrentControlType == 50030:
            doc = tuple(node.GetRuntimeId())
            if runtime and doc:
                return runtime, doc
    raise RuntimeError("No verified browser document")


def resolve(app, edit, target):
    import win32gui as gui
    title = gui.GetWindowText(target.hwnd)
    if not title:
        raise RuntimeError("No window title")
    if app == "Notepad" and edit.label == "insert":
        ctx = desktop.capture(target)
        if ctx.insertion is None:
            raise RuntimeError("No insertion point")
        return Binding(app, edit, target, (), title, ctx), None
    if app not in ("Edge", "Chrome"):
        raise ValueError("Unsupported browser")
    automation = accessibility.client()
    from comtypes.gen.UIAutomationClient import IUIAutomationValuePattern
    node = automation.GetFocusedElement()
    runtime, doc = field_info(node, automation.RawViewWalker.GetParentElement, target, edit.label)
    value = node.GetCurrentPattern(10002).QueryInterface(IUIAutomationValuePattern)
    if value.CurrentIsReadOnly:
        raise RuntimeError("Read-only field")
    return Binding(app, edit, target, runtime, title, doc), value


def apply(step, guard, probe, lookup=resolve):
    def check():
        guard()
        if probe(step.app) != step.target:
            raise InterruptedError()
        guard()
    check()
    current, value = lookup(step.app, step.direction, step.target)
    if current != step:
        raise InterruptedError()
    text = step.direction.text
    if step.app == "Notepad":
        import win32gui as gui
        check()
        desktop.insert(gui, step.target.editor, text, check, step.context.insertion)
        check()
        return
    if value.CurrentValue != "":
        raise RuntimeError("Field is no longer empty")
    check()
    value.SetValue(text)
    check()
    after, verified = lookup(step.app, step.direction, step.target)
    if after != step or verified.CurrentValue != text:
        raise RuntimeError("Unverified form edit")
    check()
