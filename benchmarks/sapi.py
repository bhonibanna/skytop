"""Hosted SAPI probe. No input device, speaker, files or model requests."""
import json
import time
from skytop import voice


def probe():
    import pythoncom
    import win32com.client as com
    try:
        speaker = com.Dispatch("SAPI.SpVoice")
        if not speaker.GetVoices().Count:
            return {"status": "unverified", "reason": "No installed voices"}
        memory = com.Dispatch("SAPI.SpMemoryStream")
        speaker.AudioOutputStream = memory
    except pythoncom.com_error as exc:
        return {"status": "unverified", "reason": "SAPI unavailable", "code": exc.hresult}
    start = time.monotonic()
    voice.playback(speaker, "Skytop voice test.", lambda: time.monotonic()-start > 8,
                   pythoncom.PumpWaitingMessages)
    elapsed = time.monotonic() - start
    if elapsed > 8 or not memory.GetData():
        raise AssertionError("Voice did not finish synthesis")
    stop = []
    def cancel():
        stop.append(time.monotonic())
    voice.playback(speaker, "Stop test. " * 60, lambda: bool(stop), cancel)
    if not stop or not speaker.WaitUntilDone(2000):
        raise AssertionError("Speech did not stop")
    return {"status": "pass", "synthesis_ms": round(elapsed*1000, 2),
            "queue_purge_ms": round((time.monotonic()-stop[0])*1000, 2)}


if __name__ == "__main__":
    print("SAPI_RESULT", json.dumps(probe()))
