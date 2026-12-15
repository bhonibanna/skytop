"""One-turn Windows SAPI input and interruptible literal speech."""
import time


def playback(speaker, text, cancelled, pump):
    if cancelled():
        return
    speaker.Speak(text, 1 | 16)  # asynchronous, not XML
    try:
        while not cancelled():
            pump()
            if speaker.WaitUntilDone(20):
                return
    finally:
        if cancelled():
            speaker.Speak("", 1 | 2 | 16)  # purge queued output


def turn(text, cancelled):
    import pythoncom
    import win32com.client as com
    pythoncom.CoInitialize()
    try:
        if text is not None:
            playback(com.Dispatch("SAPI.SpVoice"), text, cancelled, pythoncom.PumpWaitingMessages)
            return None
        words = []

        class SpeechEvents:
            def OnRecognition(self, StreamNumber, StreamPosition, RecognitionType, Result):
                words.append(com.Dispatch(Result).PhraseInfo.GetText())

        context = com.Dispatch("SAPI.SpSharedRecoContext")
        listener = com.WithEvents(context, SpeechEvents)
        grammar = context.CreateGrammar(1)
        grammar.DictationLoad()
        try:
            deadline = time.monotonic() + 12
            grammar.DictationSetState(1)
            while not cancelled() and not words and time.monotonic() < deadline:
                pythoncom.PumpWaitingMessages()
                time.sleep(.02)
            return words[0] if words and not cancelled() else None
        finally:
            grammar.DictationSetState(0)
            listener.close()
    finally:
        pythoncom.CoUninitialize()
