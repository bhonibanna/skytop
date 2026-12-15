# Skytop

Experimental Windows-first desktop AI assistant. No release yet. Inspired by publicly documented Skydive capabilities; independently implemented, not affiliated with OpenAI.

## Run on Windows 10/11
Install Python 3.12 (including Tcl/Tk). In PowerShell:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m skytop.app
```
Choose a model and endpoint; set SKYTOP_API_KEY in your environment if required. The default endpoint is local Ollama (install a vision model and use its actual model name). Cloud examples: OpenAI https://api.openai.com/v1; Gemini https://generativelanguage.googleapis.com/v1beta/openai; only models supporting image inputs and compatible chat completions work. No provider has been live-tested.

Click Ask for one screen-aware suggestion. Explicit consent is required to send a screenshot to the configured endpoint each time. Only one click or text action is proposed; review and approve separately. Use Stop or Ctrl+Alt+Esc to discard pending work. Voice input is optional Windows speech recognition, processed according to Windows settings; it fills the instruction field, never submits automatically. Spoken replies use Windows SAPI. Use a disposable VM and Notepad for initial tests. Never use sensitive screens, passwords, payments or administrative tools.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

See docs/architecture.md and docs/windows-test.md. This is a stepwise prototype, not continuous live-video or full-duplex voice parity. No release or merge until review.
