# Skytop

Experimental independent Windows assistant. See [architecture](ARCHITECTURE.md) and [release gates](docs/windows-test.md). No production release.

## Disposable Windows 10/11 VM

Use Python 3.12 x64 with Tk and an ordinary user account.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m skytop.app
```

Use a local vision model via Ollama at http://127.0.0.1:11434/v1 or an HTTPS OpenAI-compatible chat endpoint. Enter the installed model ID. For authenticated requests set SKYTOP_API_BASE to the exact endpoint entered in the UI and SKYTOP_API_KEY in the launching process. An unmatched endpoint receives no key.

Open a blank disposable Notepad document. Ask, consent and focus its editor within three seconds. The whole window including tabs and titles is shared. Keep it visible and stationary. No other app is supported. The sandbox checks class and process name, not publisher identity. Do not use secrets or valuable documents.

Review edit shows the exact proposed click or ASCII insertion. Confirm once within 30 seconds and refocus the same editor. Typing can overwrite a selection. Stop or Ctrl+Alt+Esc invalidates work. Already sent data and partial edits cannot be recalled. Pointer movement during execution interrupts further input. A changed image alone cannot prove success. No automatic retries.

Native control uses focused child HWNDs and bounded window messages, with no global mouse or keyboard fallback. Unsupported Notepad versions, different focus, geometry, DPI or pixels can prevent edits. A blinking caret can cause a conservative rejection. UI Automation tree inspection remains pending.
