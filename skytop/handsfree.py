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
ERRORS = {"STALLED": "No audio buffers. Choose a different microphone.",
          "ENGINE": "No English speech engine. Install English (US) Speech in Windows Language settings.",
          "MIC": "Mic unavailable. Check Windows default input and desktop microphone permission.",
          "GRAMMAR": "Windows could not load the app names. Restart Skytop.",
          "ENDED": "Windows stopped listening. Check your input device."}


def microphones():
    import ctypes as c
    from ctypes import wintypes as w
    class Caps(c.Structure):
        _fields_ = [("manufacturer", w.WORD), ("product", w.WORD), ("version", w.DWORD),
                    ("label", c.c_wchar*32), ("formats", w.DWORD), ("channels", w.WORD),
                    ("reserved", w.WORD)]
    mm = c.WinDLL("winmm", winmode=0x800)
    names = {"Windows default": -1}
    for index in range(mm.waveInGetNumDevs()):
        caps = Caps()
        if mm.waveInGetDevCapsW(index, c.byref(caps), c.sizeof(caps)) == 0:
            names[f"{index+1}. {caps.label}"] = index
    return names


def selected_mic():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Skytop") as key:
            name, kind = winreg.QueryValueEx(key, "CommandInput")
            if kind == winreg.REG_SZ:
                return name
    except (ImportError, OSError):
        pass
    return "Windows default"


def choose_mic(name):
    import winreg
    if name not in microphones():
        raise ValueError("Input disconnected")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Skytop") as key:
        winreg.SetValueEx(key, "CommandInput", 0, winreg.REG_SZ, name)


def peak_level(peak):
    import math
    return max(0, min(100, round(100+20*math.log10(max(1, peak)/32768)*100/60)))


def playback(stopped, notify, meter):
    from .voice import _audio
    helper = Path(sys.executable).resolve().parent.parent / "SkytopListener.exe"
    if not _audio.acquire(timeout=2):
        return "Mic busy. Try again."
    try:
        index = microphones().get(selected_mic())
        if index is None:
            return "Input disconnected. Choose another mic."
        if stopped():
            return "Stopped."
        with subprocess.Popen([str(helper), "--playback", str(index)], cwd=helper.parent,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
            lines = queue.Queue()
            def read():
                try:
                    for raw in child.stdout:
                        lines.put(raw.decode("utf-8", "replace").strip())
                finally:
                    lines.put("EXIT")
            threading.Thread(target=read, daemon=True).start()
            try:
                deadline = time.monotonic()+12
                peak = 0
                while not stopped() and time.monotonic()<deadline:
                    try:
                        line = lines.get(timeout=.08)
                    except queue.Empty:
                        continue
                    if line == "RECORD":
                        notify("Speak now • Recording 3 seconds locally")
                    elif line.startswith("PEAK "):
                        value = int(line[5:])
                        peak = max(peak, value)
                        meter(peak_level(value))
                    elif line == "PLAY":
                        notify("Mic off • Playing back your three seconds…")
                    elif line == "PLAYED":
                        if peak < 120:
                            return "Almost silent. Pick another mic or check mute and input volume."
                        return "Playback finished. If you heard your voice, choose Start listening."
                    elif line in ERRORS:
                        return ERRORS[line]
                    elif line == "EXIT":
                        return "Audio test failed. Check Windows sound input and output."
                return "Audio test stopped."
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
    finally:
        _audio.release()


def voice_on_open():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Skytop") as key:
            return winreg.QueryValueEx(key, "VoiceOnOpen") == (1, winreg.REG_DWORD)
    except (ImportError, OSError):
        return False


def remember_voice(enabled):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Skytop") as key:
        winreg.SetValueEx(key, "VoiceOnOpen", 0, winreg.REG_DWORD, int(enabled))


def find_chrome():
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = Path(os.environ.get(env, ""))
        path = root / "Google" / "Chrome" / "Application" / "chrome.exe"
        if root.is_absolute() and path.is_file():
            return path
    return None


class BrowserSession:
    """Pin subsequent approved sites to the browser explicitly opened this session."""
    def __init__(self, chrome, stopped):
        self.chrome = chrome
        self.selected = None
        self.stopped = stopped

    def __call__(self, action):
        if self.stopped():
            return
        kind, value = action
        if kind == "search":
            from urllib.parse import quote_plus
            provider, query = value
            base = {"google": "https://www.google.com/search?q=",
                    "youtube": "https://www.youtube.com/results?search_query="}[provider]
            if not 1 <= len(query) <= 100:
                raise ValueError()
            url = base + quote_plus(query)
            if self.selected:
                subprocess.Popen([str(self.selected), "--new-tab", url], cwd=self.selected.parent)
            else:
                os.startfile(url)
        elif kind == "chrome_site":
            if value not in SITES.values():
                raise ValueError()
            if not self.chrome:
                raise FileNotFoundError("Chrome unavailable")
            subprocess.Popen([str(self.chrome), "--new-tab", value], cwd=self.chrome.parent)
            self.selected = self.chrome
        elif kind == "chrome" and self.chrome:
            subprocess.Popen([str(self.chrome)], cwd=self.chrome.parent)
            self.selected = self.chrome
        elif kind == "site" and self.selected and value in SITES.values():
            subprocess.Popen([str(self.selected), "--new-tab", value], cwd=self.selected.parent)
        else:
            perform(action, self.stopped)
            if kind == "installed":
                self.selected = None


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
        value.InvokeVerb()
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
    elif line.startswith("UNSURE "):
        notify("Not sure I heard “"+line[7:60]+"”. Nothing opened. Try again.")
    elif line == "MISS":
        notify("Not clear enough. Try “open Chrome” near the mic.")
    return True


def listen(stopped, notify, meter, continuous=False):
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
            return session(helper, entries, stopped, notify, meter, continuous)
        finally:
            entries.clear()
            folder = None
    finally:
        pythoncom.CoUninitialize()
        _audio.release()


def session(helper, entries, stopped, notify, meter, continuous=False):
    if stopped():
        return "Stopped."
    chrome = find_chrome()
    if chrome:
        entries["chrome"] = entries["google chrome"] = ("chrome", None)
    execute = BrowserSession(chrome, stopped)
    commands = vocabulary(entries)
    index = microphones().get(selected_mic())
    if index is None:
        return "Selected microphone disconnected. Use Mic test to choose another."
    if (helper.parent/"SkytopASR.exe").is_file():
        from .command_voice import run
        return run(helper, index, commands, stopped, notify, meter, continuous, execute)
    with subprocess.Popen([str(helper), "--input", str(index)], cwd=helper.parent, stdin=subprocess.PIPE,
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
            signal = 0
            warned = False
            last = ""
            previous = 0
            while not stopped() and time.monotonic() < deadline:
                now = time.monotonic()
                if ready and not warned and now-max(ready, signal) > 8:
                    notify("No recent signal. Speak now or choose Mic test.")
                    warned = True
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
                    deadline = float("inf") if continuous else now+120
                    example = "Chrome" if "chrome" in entries else "Downloads"
                    notify(f"Listening ({line[6:]}) • Say “open {example}” or “stop listening”")
                elif line.startswith("PEAK "):
                    peak = int(line[5:])
                    if peak >= 120:
                        if warned:
                            notify("Audio detected. Say open Chrome.")
                        signal = now
                        warned = False
                    meter(peak_level(peak))
                elif ready:
                    if line.startswith("HEARD "):
                        if line == last and now-previous < 1.5:
                            continue
                        last, previous = line, now
                    if not handle(line, commands, stopped, notify, execute):
                        return "Microphone off."
            return "Microphone off." if ready else "Speech engine took too long to start."
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def hindi_enabled(enabled=None):
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Skytop") as key:
            if enabled is not None:
                winreg.SetValueEx(key, "HindiVoice", 0, winreg.REG_DWORD, int(enabled))
            value, kind = winreg.QueryValueEx(key, "HindiVoice")
            return kind == winreg.REG_DWORD and value == 1
    except (ImportError, OSError):
        if enabled is not None:
            raise
        return False
