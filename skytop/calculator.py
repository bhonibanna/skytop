"""One approved Windows Calculator button. No model, capture or global input."""
from dataclasses import dataclass, field
import ctypes
from ctypes import wintypes
import re
import time

from . import accessibility, desktop, inspect_window

BUTTONS = {str(i): f"num{i}Button" for i in range(10)}
BUTTONS.update({"+": "plusButton", "-": "minusButton", "*": "multiplyButton",
                "/": "divideButton", "=": "equalButton"})
WORDS = {"plus": "+", "minus": "-", "times": "*", "divide": "/", "equals": "="}
FAMILY = "Microsoft.WindowsCalculator_8wekyb3d8bbwe"


def parse(text):
    key = re.sub(r"^press\s+", "", text.strip().lower())
    key = WORDS.get(key, key)
    if key not in BUTTONS:
        raise ValueError("Enter a single digit or + - * / =")
    return key


def family(pid):
    import win32api
    handle = win32api.OpenProcess(0x1000, False, pid)
    try:
        buf = ctypes.create_unicode_buffer(256)
        size = wintypes.UINT(len(buf))
        result = ctypes.windll.kernel32.GetPackageFamilyName(
            wintypes.HANDLE(int(handle)), ctypes.byref(size), buf)
        if result != 0:
            raise RuntimeError("Package identity unavailable")
        return buf.value
    finally:
        handle.Close()


@dataclass(frozen=True)
class Proposal:
    target: desktop.Target
    key: str
    runtime_id: tuple
    display: str = field(repr=False)
    expression: str = field(default="", repr=False)


def target_window():
    app, target = inspect_window.identify()
    if app != "Calculator" or family(target.pid) != FAMILY:
        raise RuntimeError("Select Microsoft Calculator")
    return target


def element(root, automation, target, identifier):
    # TreeScope_Descendants and UIA_AutomationIdPropertyId.
    matches = root.FindAll(4, automation.CreatePropertyCondition(30011, identifier))
    if matches.Length != 1:
        raise RuntimeError("Missing or ambiguous Calculator control")
    node = matches.GetElement(0)
    accessibility.validate_path(target, node, automation.RawViewWalker.GetParentElement)
    if node.CurrentIsOffscreen or node.CurrentAutomationId != identifier:
        raise RuntimeError("Hidden or replaced control")
    return node


def resolve(key):
    target = target_window()
    accessibility.check(target)
    automation = accessibility.client()
    root = automation.ElementFromHandle(target.hwnd)
    button = element(root, automation, target, BUTTONS[key])
    if button.CurrentControlType != 50000:
        raise RuntimeError("Expected a UIA button")
    runtime = tuple(button.GetRuntimeId())
    if not runtime:
        raise RuntimeError("Missing button identity")
    result = element(root, automation, target, "CalculatorResults")
    expression = element(root, automation, target, "CalculatorExpression").CurrentName or ""
    if len(expression) > 200:
        raise RuntimeError("Unexpected expression length")
    display = result.CurrentName
    if not display or len(display) > 200 or target_window() != target:
        raise RuntimeError("Unverified Calculator display")
    return Proposal(target, key, runtime, display, expression), button


def invoke(button, permitted):
    from comtypes.gen.UIAutomationClient import IUIAutomationInvokePattern
    pattern = button.GetCurrentPattern(10000).QueryInterface(IUIAutomationInvokePattern)
    if not permitted():
        raise InterruptedError()
    pattern.Invoke()


def execute(proposal, cancelled):
    if cancelled():
        raise InterruptedError()
    deadline = time.monotonic() + 5
    stamp = desktop.last_input()
    current, button = resolve(proposal.key)
    if (current != proposal or target_window() != proposal.target
            or stamp != desktop.last_input() or cancelled()):
        raise InterruptedError()
    def permitted():
        return (not cancelled() and target_window() == proposal.target
                and desktop.last_input() == stamp and time.monotonic() < deadline and not cancelled())

    invoke(button, permitted)
    # An operator can leave the displayed number unchanged. Never retry.
    for _ in range(5):
        time.sleep(.08)
        if cancelled() or desktop.last_input() != stamp or target_window() != proposal.target:
            raise InterruptedError()
        after, _ = resolve(proposal.key)
        if after.target != proposal.target:
            raise InterruptedError()
        if (after.display, after.expression) != (proposal.display, proposal.expression):
            return True
    return False
