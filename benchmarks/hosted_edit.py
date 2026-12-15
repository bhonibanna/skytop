"""Disposable CI integration fixture. No provider, user document or global input."""
import ctypes
import os
import time
from . import hosted_notepad
from skytop import desktop
from skytop.core import Session, Action


def verify(target, app):
    import win32gui
    if (os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("GITHUB_ACTIONS") != "true"
            or app.pid != target.pid or app.poll() is not None):
        raise RuntimeError("Only the exact CI-owned process is eligible")

    def length():
        _, size = win32gui.SendMessageTimeout(target.editor, 0xE, 0, 0, 2, 250)
        return size

    if desktop.identify() != target or length() != 0:
        raise RuntimeError("Expected empty test editor")
    frame = desktop.capture(target)
    if frame.insertion != 0:
        raise RuntimeError("Cannot prove empty selection")
    # Synthetic one-use consent for this compile-time test string alone.
    session = Session()
    generation = session.generation
    action = Action("type", text="Skytop test 42")
    if not session.propose(generation, action, frame):
        raise RuntimeError("Cannot propose fixture")
    approved = session.consume(generation)
    if approved != (action, frame) or session.consume(generation) is not None:
        raise RuntimeError("Unexpected permission state")
    if length() != 0 or app.poll() is not None:
        raise RuntimeError("Fixture is no longer empty")
    start = time.monotonic()
    changed = desktop.execute(*approved, lambda: app.poll() is not None)
    elapsed = (time.monotonic() - start)*1000
    if (not changed or desktop.identify() != target or length() != len(action.text)
            or desktop.caret(win32gui, target.editor) != len(action.text)):
        raise AssertionError("Insertion verification failed")
    buf = ctypes.create_unicode_buffer(len(action.text)+1)
    result = ctypes.c_size_t()
    if not ctypes.windll.user32.SendMessageTimeoutW(
            ctypes.c_void_p(target.editor), 0xD, len(buf), buf, 2, 250, ctypes.byref(result)):
        raise RuntimeError("Readback unavailable")
    if result.value != len(action.text) or buf.value != action.text:
        raise AssertionError("Incorrect fixture text")
    return {"edit": "pass", "verified_characters": len(action.text),
            "edit_and_verify_ms": round(elapsed, 2)}


if __name__ == "__main__":
    import json
    print("EDIT_RESULT", json.dumps(hosted_notepad.main(edit=True)))
