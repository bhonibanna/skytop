"""SAPI one-turn dictation and optional microphone interruption during playback."""
import threading
import time

# Prevent overlapping microphone turns during rapid Stop / Listen sequences.
_audio = threading.Lock()


def playback(speaker, text, cancelled, pump):
    if cancelled():
        return
    speaker.Speak(text, 1 | 16)  # asynchronous, literal text
    finished = False
    try:
        while not cancelled():
            pump()
            if cancelled():
                break
            if speaker.WaitUntilDone(20):
                finished = True
                break
    finally:
        if not finished:
            speaker.Speak("", 1 | 2 | 16)


def duplex(speaker, text, cancelled, pump, speech_started, words, clock=time.monotonic):
    """Purge at speech onset, then collect at most one final phrase."""
    deadline = clock() + 60
    playback(speaker, text, lambda: cancelled() or speech_started() or
             bool(words) or clock() >= deadline, pump)
    if cancelled() or clock() >= deadline:
        return None
    if not speech_started() and not words:
        return None
    until = min(deadline, clock() + 12)
    while not words and not cancelled() and clock() < until:
        pump()
        time.sleep(.02)
    return words[0] if words and not cancelled() else None


def turn(text, cancelled, interruptible=False, partial=None):
    import pythoncom
    import win32com.client as com
    if not _audio.acquire(timeout=1):
        raise RuntimeError("Voice still busy")
    try:
        if cancelled():
            return None
        pythoncom.CoInitialize()
        try:
            return _run(com, pythoncom.PumpWaitingMessages, text, cancelled, interruptible, partial)
        finally:
            pythoncom.CoUninitialize()
    finally:
        _audio.release()


def _run(com, pump, text, cancelled, interruptible, partial):
    if text is not None and not interruptible:
        playback(com.Dispatch("SAPI.SpVoice"), text, cancelled, pump)
        return None
    words = []
    started = threading.Event()

    def transcript(result):
        return com.Dispatch(result).PhraseInfo.GetText()[:2000].strip()

    class SpeechEvents:
        def OnPhraseStart(self, *args):
            started.set()

        def OnHypothesis(self, StreamNumber, StreamPosition, Result):
            started.set()
            if partial and not cancelled():
                partial(transcript(Result))

        def OnRecognition(self, StreamNumber, StreamPosition, RecognitionType, Result):
            started.set()
            if not words and not cancelled():
                words.append(transcript(Result))

    context = com.Dispatch("SAPI.SpSharedRecoContext")
    listener = com.WithEvents(context, SpeechEvents)
    try:
        grammar = context.CreateGrammar(1)
        grammar.DictationLoad()
        if cancelled():
            return None
        grammar.DictationSetState(1)
        try:
            if text is not None:
                return duplex(com.Dispatch("SAPI.SpVoice"), text, cancelled, pump,
                              started.is_set, words)
            deadline = time.monotonic() + 12
            while not cancelled() and not words and time.monotonic() < deadline:
                pump()
                time.sleep(.02)
            return words[0] if words and not cancelled() else None
        finally:
            grammar.DictationSetState(0)
    finally:
        listener.close()


class Narrator:
    """Keep at most one pending complete answer. No microphone or input authority."""

    def __init__(self, cancelled, failed, speak=turn):
        self.cancelled = cancelled
        self.failed = failed
        self.speak = speak
        self.condition = threading.Condition()
        self.latest = None
        self.previous = ""
        self.version = 0
        self.closed = False
        self.thread = threading.Thread(target=self.run, daemon=True)

    def submit(self, text):
        normalized = " ".join(text.split())
        with self.condition:
            if self.closed or not normalized or normalized == self.previous:
                return
            self.version += 1
            self.previous = normalized
            self.latest = normalized
            self.condition.notify()

    def run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.latest is not None)
                if self.closed or self.cancelled():
                    return
                version = self.version
                text, self.latest = self.latest, None
            try:
                self.speak(text, lambda: self.closed or self.cancelled() or version != self.version)
            except Exception:
                if not self.closed and not self.cancelled():
                    self.failed()
                return

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        with self.condition:
            self.closed = True
            self.latest = None
            self.condition.notify()
        self.thread.join(.15)


def converse(capture, valid, config, native, show, switch, budget, initial=None):
    """Keep one shared dictation grammar active during inference and playback."""
    import win32com.client as com
    import pythoncom
    from .conversation import Input, run, SwitchToText

    source = Input(show)
    if initial:
        source.final(initial)

    def pump():
        if switch.is_set():
            raise SwitchToText()
        pythoncom.PumpWaitingMessages()


    from contextlib import contextmanager
    from .transport import Transport
    worker = None

    @contextmanager
    def warm():
        nonlocal worker
        if worker is None:
            worker = Transport()
        version = source.version
        try:
            yield worker
        finally:
            if version != source.version:
                worker.close()
                worker = None

    class Events:
        def OnAudioLevel(self, *args):
            if args:
                show("Level", max(0, min(100, int(args[-1]))))

        def OnPhraseStart(self, *args):
            source.onset()

        def OnHypothesis(self, StreamNumber, StreamPosition, Result):
            source.partial(com.Dispatch(Result).PhraseInfo.GetText()[:2000])

        def OnRecognition(self, StreamNumber, StreamPosition, RecognitionType, Result):
            source.final(com.Dispatch(Result).PhraseInfo.GetText())

    if not _audio.acquire(timeout=1):
        raise RuntimeError("Voice busy")
    try:
        context = com.Dispatch("SAPI.SpSharedRecoContext")
        speaker = com.Dispatch("SAPI.SpVoice")
        listener = com.WithEvents(context, Events)
        try:
            try:
                context.EventInterests = context.EventInterests | com.constants.SREAudioLevel
            except (AttributeError, pythoncom.com_error):
                pass
            grammar = context.CreateGrammar(1)
            grammar.DictationLoad()
            if not valid():
                return
            grammar.DictationSetState(1)
            try:
                return run(source, pump, speaker, capture, valid, config, native, show, budget=budget, transport=warm)
            finally:
                grammar.DictationSetState(0)
        finally:
            listener.close()
    finally:
        _audio.release()
        if worker is not None:
            worker.close()
