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
