"""Metadata-only Windows UI Automation checks for the selected editor."""
import os
import threading

_local = threading.local()
MAX_PARENTS = 24


def client():
    if not hasattr(_local, "automation"):
        from comtypes.client import CreateObject, GetModule
        module = GetModule(os.path.join(os.environ["SystemRoot"], "System32",
                                        "UIAutomationCore.dll"))
        _local.automation = CreateObject(module.CUIAutomation,
                                         interface=module.IUIAutomation)
    return _local.automation


def validate_path(target, element, parent):
    """Require the editor and owning window on one bounded, non-secret path."""
    editor_seen = False
    for _ in range(MAX_PARENTS):
        if not element or element.CurrentProcessId != target.pid:
            raise RuntimeError("Unverified accessibility owner")
        if element.CurrentIsPassword != 0 or not element.CurrentIsEnabled:
            raise RuntimeError("Protected or disabled control")
        handle = element.CurrentNativeWindowHandle
        if handle == target.editor:
            editor_seen = True
        if handle == target.hwnd:
            if editor_seen:
                return
            break
        element = parent(element)
    raise RuntimeError("Accessibility path mismatch")


def check(target):
    automation = client()
    focus = automation.GetFocusedElement()
    if not focus or not focus.CurrentHasKeyboardFocus:
        raise RuntimeError("Accessibility focus unavailable")
    validate_path(target, focus, automation.RawViewWalker.GetParentElement)


def clear_client():
    if hasattr(_local, "automation"):
        del _local.automation
