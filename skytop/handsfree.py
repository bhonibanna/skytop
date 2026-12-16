"""A private, bounded Windows speech session. Only catalogued commands run."""
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
from . import access

FOLDERS = {"downloads": "shell:Downloads", "documents": "shell:Personal",
           "pictures": "shell:My Pictures", "desktop folder": "shell:Desktop",
           "file explorer": "shell:MyComputerFolder"}
SITES = {"youtube": "https://www.youtube.com/", "google": "https://www.google.com/",
         "gmail": "https://mail.google.com/", "chat g p t": "https://chatgpt.com/"}
ALIASES = {"google chrome": ["chrome"], "microsoft edge": ["edge"],
           "visual studio code": ["vs code", "v s code"], "microsoft word": ["word"],
           "microsoft excel": ["excel"], "whatsapp": ["whats app"],
           "file explorer": ["explorer"], "notepad": ["note pad"], "youtube": ["you tube"]}
WINDOWS = {"minimize window": 6, "maximize window": 3, "restore window": 9}
BLOCK = re.compile(r"uninstall|remove|reset|shutdown|restart|delete|admin|powershell|terminal|"
                   r"command prompt|script|registry|installer|setup|update|skytop|cmd|debug|"
                   r"format disk|disk cleanup|recovery|security|management|prompt|settings|run as")
ERRORS = {"ENGINE": "No English speech engine. Install English (US) Speech in Windows Language settings.",
          "MIC": "Mic unavailable. Check Windows default input and desktop microphone permission.",
          "GRAMMAR": "Windows could not load the app names. Restart Skytop.",
          "ENDED": "Windows stopped listening. Check your input device."}


def normalize(text):
    return " ".join(text.casefold().split()).rstrip(".!?")


def catalog(items):
    matches = {}
    for item in items:
        try:
            name = normalize(item.Name)
            if (not re.fullmatch("[a-z][a-z0-9 ]{1,43}", name) or BLOCK.search(name)
                    or name in ("run", "shell", "windows tools", "control panel")
                    or not item.Path):
                continue
            matches.setdefault(name, []).append(item)
        except Exception:
            continue
    entries = {n: ("installed", v[0]) for n, v in sorted(matches.items()) if len(v) == 1}
    entries.update({n: ("system", exe) for n, exe in access.APPS.items()})
    entries.update({n: ("folder", path) for n, path in FOLDERS.items()})
    entries.update({n: ("site", url) for n, url in SITES.items()})
    for original, variants in ALIASES.items():
        if original in entries:
            for variant in variants:
                if variant not in matches:
                    entries.setdefault(variant, entries[original])
    return entries


def vocabulary(entries):
    table = {"stop listening": ("stop", None)}
    table.update({"scroll "+d: ("scroll", d) for d in ("up", "down")})
    table.update({name: ("window", flag) for name, flag in WINDOWS.items()})
    for name, action in entries.items():
        for phrase in ("open "+name, "launch "+name, name+" kholo", name+" coal low"):
            table[phrase] = action
    return table


def perform(action, stopped=lambda: False):
    kind, value = action
    if stopped():
        return
    if kind == "scroll" and value in ("up", "down"):
        from . import inspect_window, workflow
        from .accessibility import clear_client
        try:
            app, target = inspect_window.identify()
            if app not in workflow.NAMES.values():
                raise ValueError()
            step = workflow.bind(app, value, target)
            workflow.execute([step], stopped, lambda *_: None, focus=lambda _, guard: guard())
        finally:
            clear_client()
    elif kind == "system":
        access.launch(value)
    elif kind == "folder" and value in FOLDERS.values():
        import win32api
        root = Path(win32api.GetWindowsDirectory())
        subprocess.Popen([str(root / "explorer.exe"), value], cwd=root)
    elif kind == "site" and value in SITES.values():
        os.startfile(value)
    elif kind == "installed":
        value.InvokeVerb("open")
    elif kind == "window" and value in WINDOWS.values():
        import win32gui as gui
        import win32process
        hwnd = gui.GetForegroundWindow()
        if (not hwnd or win32process.GetWindowThreadProcessId(hwnd)[1] == os.getpid()
                or gui.GetClassName(hwnd) in ("Progman", "WorkerW", "Shell_TrayWnd")
                or gui.GetForegroundWindow() != hwnd):
            raise RuntimeError()
        gui.ShowWindow(hwnd, value)
    else:
        raise ValueError()


def handle(line, commands, stopped, notify, execute=perform):
    if stopped():
        return False
    if line.startswith("HEARD "):
        phrase = normalize(line[6:])
        action = commands.get(phrase)
        if not action:
            notify("Unknown command. Try open Downloads.")
        elif action[0] == "stop":
            return False
        elif not stopped():
            try:
                execute(action)
                notify("Heard “"+phrase+"” • Listening for another command")
            except Exception:
                notify("Heard “"+phrase+"” but Windows could not perform it.")
    elif line == "MISS":
        notify("Not clear enough. Try “open Chrome” near the mic.")
    return True


def listen(stopped, notify, meter):
    import pythoncom
    import win32com.client as com
    from .voice import _audio
    helper = Path(sys.executable).resolve().parent.parent / "SkytopListener.exe"
    if not helper.is_file():
        return "Private listener missing. Install the latest standalone build."
    if not _audio.acquire(timeout=1):
        return "Microphone busy. Stop the other voice session."
    pythoncom.CoInitialize()
    try:
        try:
            folder = com.Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
            entries = catalog(folder.Items())
        except Exception:
            entries = catalog([])
        try:
            return session(helper, entries, stopped, notify, meter)
        finally:
            entries.clear()
            folder = None
    finally:
        pythoncom.CoUninitialize()
        _audio.release()


def session(helper, entries, stopped, notify, meter):
    if stopped():
        return "Stopped."
    commands = vocabulary(entries)
    with subprocess.Popen([str(helper)], cwd=helper.parent, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
        try:
            lines = queue.Queue()
            def read():
                try:
                    for raw in child.stdout:
                        lines.put((time.monotonic(), raw.decode("utf-8", "replace").strip()))
                except (OSError, ValueError):
                    pass
                finally:
                    lines.put((time.monotonic(), "ENDED"))
            threading.Thread(target=read, daemon=True).start()
            child.stdin.write(("|".join(commands)+"\n").encode())
            child.stdin.flush()
            deadline = time.monotonic()+15
            ready = None
            signal = False
            last = ""
            previous = 0
            while not stopped() and time.monotonic() < deadline:
                now = time.monotonic()
                if ready and not signal and now-ready > 6:
                    notify("No mic signal. Check Windows Settings → Sound → Input.")
                    signal = True
                try:
                    received, line = lines.get(timeout=.08)
                    if line.startswith("HEARD ") and now-received > 1 and line != "HEARD stop listening":
                        continue
                except queue.Empty:
                    continue
                if line in ERRORS:
                    return ERRORS[line]
                if line.startswith("READY "):
                    ready = now
                    deadline = now+120
                    example = "Chrome" if "chrome" in entries else "Downloads"
                    notify(f"Listening ({line[6:]}) • Say “open {example}” or “stop listening”")
                elif line.startswith("LEVEL "):
                    value = max(0, min(100, int(line[6:])))
                    signal |= value > 2
                    meter(value)
                elif ready:
                    if line.startswith("HEARD "):
                        if line == last and now-previous < 1.5:
                            continue
                        last, previous = line, now
                    if not handle(line, commands, stopped, notify, lambda a: perform(a, stopped)):
                        return "Microphone off."
            return "Microphone off." if ready else "Speech engine took too long to start."
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
