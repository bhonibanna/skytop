"""Private PCM processing. No prompts, network, audio files or model-generated actions."""
from collections import deque
import audioop
import queue
import re
import struct
import subprocess
import threading
import time
from . import handsfree as hf, assistant


class Segmenter:
    """20 ms frames with pre-roll, adaptive noise floor and a short trailing pause."""
    def __init__(self):
        self.pre = deque(maxlen=12)
        self.noise = 10.
        self.background = deque(maxlen=100)
        self.recent = deque(maxlen=5)
        self.active = False
        self.clear()

    def clear(self):
        self.active = False
        self.frames = []
        self.quiet = self.voiced = 0
        self.pre.clear()
        self.recent.clear()

    def feed(self, block):
        if len(block) != 640:
            raise ValueError("Invalid microphone frame")
        power = audioop.rms(block, 2)
        self.background.append(power)
        # Recover if a steady fan or room noise triggered recording at startup.
        # Only rebase once the utterance is already too long to execute.
        if len(self.frames) >= 210:
            self.noise = sorted(self.background)[20]
        voice = power >= max(27, self.noise*(1.8 if self.active else 2.8))
        if not self.active:
            self.pre.append(block)
            self.recent.append(voice)
            if not voice:
                self.noise = .95*self.noise+.05*power
            if sum(self.recent) >= 3:
                self.active = True
                self.voiced = sum(self.recent)
                self.frames = list(self.pre)
            return None
        if voice:
            self.voiced += 1
            self.quiet = 0
        else:
            self.quiet += 1
        if len(self.frames) < 210:
            self.frames.append(block)
        if self.quiet < 18:
            return None
        # Drop overlong speech entirely rather than executing a truncated request.
        clip = b"".join(self.frames) if len(self.frames)<210 and self.voiced>=9 else None
        self.clear()
        return clip


def site_commands(table):
    commands = table.copy()
    for site, url in hf.SITES.items():
        name = site.replace("chat g p t", "chatgpt")
        commands.setdefault("open "+name, ("site", url))
        commands["open "+name+" in chrome"] = ("chrome_site", url)
    return commands


def match(transcript, table):
    words = hf.normalize(transcript).strip(" .,!?")
    words = re.sub(r"^(?:(?:hey )?(?:skytop|jarvis)[, ]+|please |can you |could you )", "", words)
    words = re.sub(r",? please$", "", words)
    words = re.sub(r"^open up ", "open ", words)
    words = words.replace("you tube", "youtube").replace("g mail", "gmail")
    words = words.replace("chat g p t", "chatgpt").replace("chat gpt", "chatgpt")
    words = re.sub(r" (?:in|on) (?:google )?chrome$", " in chrome", words)
    if re.fullmatch(r"stop(?: listening)?(?:[.,!? ]+stop(?: listening)?)*", words):
        return "stop listening"
    if words in table:
        return words
    # Short-context Whisper can loop verbatim until the token limit.
    # Accept only complete identical launches. Never trim an unknown suffix.
    # A decoder loop can end at the token cap immediately after "open".
    # Only strip this fragment following at least three identical complete requests.
    loop = re.fullmatch(r"(open [a-z0-9 ]+?)(?:[.,!? ]+\1){2,}[.,!? ]+open", words)
    if loop and loop[1] in table and table[loop[1]][0] in ("folder", "system", "site", "chrome", "chrome_site"):
        return loop[1]
    parts = re.split(r"[.,!? ]+(?=open )", words)
    if (len(parts) >= 2 and parts[0].startswith("open ") and
            len(set(parts)) == 1 and parts[0] in table and
            table[parts[0]][0] in ("chrome", "site", "installed", "chrome_site", "folder", "system")):
        return parts[0]
    return None


def retry_allowed(text, delay):
    # Do not reinterpret a refusal or an instruction containing multiple steps.
    return delay < 1.45 and not re.search(
        r"\b(?:no|not|never|cancel|stop|except|instead|then|but|without|don.t|dont|do not)\b|and open",
        text.casefold())


def reader(pipe, inbox):
    try:
        for line in pipe:
            inbox.put(line.decode("utf-8", "replace").strip())
    finally:
        inbox.put("EXIT")


def capture(pipe, inbox, meter, done):
    segment = Segmenter()
    peak = 0
    n = 0
    try:
        while not done.is_set():
            block = pipe.read(640)
            if len(block)!=640:
                break
            peak = max(peak, audioop.max(block, 2))
            n += 1
            if n%5 == 0:
                meter(hf.peak_level(peak))
                peak = 0
            was_active = segment.active
            clip = segment.feed(block)
            if segment.active and not was_active:
                inbox.put("SIGNAL")
            elif was_active and not segment.active and not clip:
                inbox.put("DROPPED")
            if clip:
                inbox.put(("clip", time.monotonic()-.36, clip))
    finally:
        inbox.put("MIC_END")


def decoder(root, supported=None):
    fast = root / "SkytopASR-fast.exe"
    if fast.is_file():
        if supported is None:
            import ctypes
            supported = ctypes.windll.kernel32.IsProcessorFeaturePresent
        if supported(40):  # PF_AVX2_INSTRUCTIONS_AVAILABLE
            return fast
    return root / "SkytopASR.exe"


class Dialogue:
    """Session-local context. A network search needs a separate fresh utterance."""
    def __init__(self):
        self.preview = self.previous = None

    def remember(self, action, now):
        kind, value = action
        if kind == "search":
            self.previous = (*value, now)
        elif kind in ("site", "chrome_site") and value in (hf.SITES["youtube"], hf.SITES["google"]):
            self.previous = ("youtube" if value == hf.SITES["youtube"] else "google", "", now)
        else:
            self.previous = None

    def expire(self, now):
        if self.previous and now-self.previous[2] >= 60:
            self.previous = None
        if self.preview and now-self.preview[2] >= 12:
            self.preview = None
            return True
        return False

    def resolve(self, text, now, started):
        self.expire(now)
        preview, self.preview = self.preview, None
        words = hf.normalize(text).strip(" .,!?")
        words = re.sub(r"^(?:(?:hey )?(?:skytop|jarvis)[, ]+)?(?:please )?", "", words)
        words = words.replace("you tube", "youtube")
        if words in ("cancel", "cancel search", "never mind", "nevermind"):
            return "Cancelled.", None
        if words == "confirm routine":
            if preview and preview[0] == "routine" and started > preview[2]:
                return "", ("routine", preview[1])
            return "No fresh routine to confirm.", None
        if words == "start study mode":
            try:
                steps = assistant.study("start")
            except Exception:
                return "Study mode unavailable.", None
            if not steps:
                return "No study mode saved.", None
        else:
            steps = assistant.routine(words)
        if steps:
            self.preview = ("routine", steps, now)
            return "Routine • " + " → ".join(steps) + ". Say confirm routine or cancel.", None
        if words == "confirm search":
            if preview and preview[0] in ("google","youtube") and started > preview[2]:
                return "", ("search", preview[:2])
            return "No fresh search to confirm.", None
        if words in ("what time is it", "what's the time", "tell me the time"):
            return "Local time • " + time.strftime("%I:%M %p"), None
        if words in ("what day is it", "what's today's date", "what is today's date"):
            return "Today • " + time.strftime("%A, %d %B %Y"), None
        direct = re.fullmatch(r"search (youtube|google) for (.+)", words)
        reverse = re.fullmatch(r"search for (.+) on (youtube|google)", words)
        repeat = re.fullmatch(r"(?:now )?(?:search (?:that|it) on |same (?:thing )?on )(youtube|google)", words)
        if direct:
            site, query = direct.groups()
        elif reverse:
            query, site = reverse.groups()
        elif repeat:
            if not self.previous or not self.previous[1]:
                return "Say a new search first.", None
            site, query = repeat[1], self.previous[1]
        elif words.startswith("search for "):
            site = self.previous[0] if self.previous else "google"
            query = words[11:]
        else:
            return None, None
        if not 1 <= len(query) <= 100 or not any(c.isalnum() for c in query):
            return "Try a shorter search.", None
        self.preview = (site, query, now)
        return f'Search {site.title()} for “{query}”?  Say “confirm search” or “cancel”.', None


def launch_steps(steps, table, stopped, execute):
    if not 2 <= len(steps) <= 3 or any(k not in table or table[k][0] not in
            ("chrome","system","folder","site","installed") for k in steps):
        raise ValueError("Unknown launch")
    for index, key in enumerate(steps):
        if index:
            for _ in range(12):
                if stopped():
                    return
                time.sleep(.05)
        if stopped():
            return
        execute(table[key])


def run(helper, index, table, stopped, notify, meter, continuous, execute, fixture=False):
    dialogue = Dialogue()
    table = site_commands(table)
    root = helper.parent
    opts = dict(cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    done = threading.Event()
    inbox = queue.Queue()
    mic = None
    notify("Loading offline speech…")
    hindi = not fixture and hf.hindi_enabled()
    with subprocess.Popen([str(decoder(root))]+(["--hi"] if hindi else []), stdin=subprocess.PIPE, **opts) as asr:
        try:
            threading.Thread(target=reader, args=(asr.stdout, inbox), daemon=True).start()
            deadline = time.monotonic()+15
            waiting = deque()
            pending = None
            ended = False
            last_action = None
            last_time = 0
            while not stopped() and time.monotonic()<deadline:
                if dialogue.expire(time.monotonic()):
                    notify("Preview expired. Listening…")
                try:
                    event = inbox.get(timeout=.04)
                except queue.Empty:
                    if pending and time.monotonic()-pending>6:
                        return "Speech decoder timed out. Restart Voice."
                    continue
                if stopped():
                    break
                if event == "READY" and mic is None:
                    mic = subprocess.Popen([str(helper), "--fixture" if fixture else "--pcm", str(index)],
                                           stdin=subprocess.DEVNULL, **opts)
                    threading.Thread(target=capture, args=(mic.stdout,inbox,meter,done), daemon=True).start()
                    notify("Listening • Hindi • क्रोम खोलो" if hindi else "Listening • Whisper English • Say “open Chrome”")
                    deadline = time.monotonic()+120 if not continuous else float("inf")
                elif event == "SIGNAL":
                    if not dialogue.preview:
                        notify("Sound detected…")
                elif event == "DROPPED":
                    dialogue.preview = None
                    notify("Audio too short or too long. Listening again…")
                elif event == "EXIT":
                    return "Offline speech engine unavailable."
                elif event == "MIC_END":
                    if not fixture:
                        return hf.ERRORS["MIC"]
                    ended = True
                elif isinstance(event, tuple):
                    if len(waiting)<2:
                        waiting.append(event[1:])
                elif event.startswith("TEXT") and pending:
                    transcript = assistant.normalize(event[4:])
                    phrase = match(transcript, table)
                    now = time.monotonic()
                    delay = now-pending
                    confirming = bool(dialogue.preview)
                    response, action = (None, None)
                    if delay <= 3 and not phrase:
                        request = assistant.intent(transcript)
                        if request:
                            return request
                        response, action = dialogue.resolve(transcript, now, pending+.36-len(clip)/32000)
                    if response is None and not phrase and not retried and not confirming and retry_allowed(transcript, delay):
                        retried = True
                        first = transcript
                        if fixture:
                            print("WHISPER_RETRY", transcript[:100])
                        notify("Checking speech…")
                        asr.stdin.write(struct.pack("<I", (len(clip)//2) | 0x80000000)+clip)
                        asr.stdin.flush()
                        continue
                    if retried and not transcript:
                        transcript = first
                    pending = None
                    if phrase == "stop listening":
                        return "Microphone off."
                    if phrase or delay > 3:
                        dialogue.preview = None
                    if action:
                        phrase = " then ".join(action[1]) if action[0]=="routine" else "search "+action[1][0]
                    if delay>3:
                        notify("Slow response. Stale command skipped.")
                    elif response:
                        if response.startswith(("Local time •", "Today •")):
                            return assistant.Request("say",response.split(" • ")[1])
                        notify(response)
                    elif not phrase:
                        notify("Heard: "+transcript[:85]+" • No matching command." if transcript else
                               "Speech detected, no words decoded.")
                    elif phrase != last_action or now-last_time>1.5:
                        last_time, last_action = now, phrase
                        if stopped():
                            break
                        try:
                            action = action or table[phrase]
                            if action[0] == "routine":
                                launch_steps(action[1], table, stopped, execute)
                            else:
                                execute(action)
                            dialogue.remember(action, now)
                            notify(f"“{phrase[:65]}” • {int(delay*1000)} ms to dispatch")
                        except FileNotFoundError:
                            notify("Chrome unavailable. Check its installation." if action[0] in
                                   ("chrome", "chrome_site") else "Windows could not find that target.")
                        except Exception:
                            notify("Recognized “"+phrase+"” but Windows could not perform it.")
                if not pending and waiting:
                    retried = False
                    pending, clip = waiting.popleft()
                    if fixture and index != -2:
                        # Synthetic input arrives all at once, without real-time speech gaps.
                        pending = time.monotonic() - .36
                    asr.stdin.write(struct.pack("<I",len(clip)//2)+clip)
                    asr.stdin.flush()
                if ended and not pending and not waiting:
                    return "Fixture complete"
            return "Microphone off." if mic else "Speech engine took too long to load."
        finally:
            done.set()
            for proc in (mic,asr):
                if proc:
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait()
            if mic:
                mic.stdout.close()
