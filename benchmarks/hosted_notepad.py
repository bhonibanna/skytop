"""Read-only compatibility check on disposable GitHub-hosted Windows runners."""
import json
import os
from pathlib import Path
import subprocess
import time
from .notepad import sample
from skytop import desktop, accessibility


def main(edit=False):
    if not (os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"):
        raise SystemExit("Hosted Windows CI only")
    import pythoncom
    import win32gui
    import win32process
    desktop.setup()
    pythoncom.CoInitialize()
    app = None
    try:
        exe = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        if not exe.exists():
            return {"status": "unverified", "reason": "Notepad absent"}
        app = subprocess.Popen([str(exe)])
        deadline = time.monotonic()+8
        while app.poll() is None and time.monotonic() < deadline:
            time.sleep(.2)
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd or win32process.GetWindowThreadProcessId(hwnd)[1] != app.pid:
                continue
            target = desktop.identify()
            if target.pid != app.pid:
                break
            if edit:
                from .hosted_edit import verify
                return {"status": "pass", **verify(target, app)}
            return {"status": "pass", **sample(3, expected=target)}
        return {"status": "unverified", "reason": "fresh foreground process unavailable"}
    except AssertionError:
        raise
    except Exception as exc:
        return {"status": "unverified", "reason": type(exc).__name__}
    finally:
        if app is not None and app.poll() is None:
            app.terminate()
            app.wait(timeout=5)
        accessibility.clear_client()
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    print("NOTEPAD_RESULT", json.dumps(main()))
