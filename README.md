# Skytop

Experimental independent Windows assistant. See [architecture](ARCHITECTURE.md) and [release gates](docs/windows-test.md). No production release.

## First run in 0.1.5

No account is needed to use the dock. Type **help**, **open Notepad**, **open Calculator**, **open Paint**, **draw**, **press plus**, **scroll Edge down** or **read answer**. Use Voice for a private two-minute local command session in the standalone build. Unrecognized phrases stay local. The speech recognizer and language must be available on the computer. Local commands are deterministic and do not interpret screenshots.

For screen understanding use **AI options**. If a previously saved connection is active, disconnect first. Skytop never purchases credits or changes providers automatically.

- **ChatGPT via installed Codex** is experimental. Select only the official native codex.exe you already installed and signed in to using ChatGPT. Skytop runs the selected program with your user permissions. It checks login status, rejects API key sessions and does not read the token. This selection is session-only. A compatible CLI supporting exec --ignore-user-config, ephemeral JSON output and image input is required. Use Workspace → Test model first. Each request sends an approved image and prompt to OpenAI through the CLI. A temporary PNG exists during processing and could remain after a crash. Read-only sandbox, no approvals, disabled shell, apps, hooks, plugins and web search are requested. CLI responses arrive after completion. Plan usage and any account billing settings apply. Test on a disposable desktop before relying on it.
- **OpenRouter free models** uses a browser login. Provider rate limits stop the request. Local commands remain available.
- Other providers are available in Workspace.

Source comparison at [Freefall 6066e57](https://github.com/walidboulanouar/freefall/tree/6066e577444ff92e4ec599dcc36925b476e09cd6/src/freefall) covered instant.py, providers/chatgpt.py, providers/openrouter.py and providers/fake.py. The new Windows command parser and Codex exec adapter are independently written. Freefall uses Codex app-server instead. See [Codex authentication](https://developers.openai.com/codex/auth/) and [plan limits](https://developers.openai.com/codex/pricing/).

## Install on Windows x64

Download the **Skytop-Standalone-Windows-x64** artifact from a passing build on this branch and extract the ZIP. Open **Skytop-Setup.exe**, select **Install**, then **Finish**. Use the Start menu or desktop shortcut to reopen Skytop. Remove it from Windows Settings under Apps → Installed apps.

Setup includes its own Python 3.12, Tk, native components and libraries. It needs no separate Python installation, PowerShell script permissions, package downloads or PATH changes. Existing Python versions, including 3.14, stay untouched. A configured provider or local model is still needed for AI features. Ctrl+Alt+Esc stops the current task.

The build is unsigned. Compare SHA256SUMS.txt with the hash in the build log. Keep Windows protections enabled and test with disposable data. The older v0.1.0 installer is a separate developer build that requires Python.

## Developer setup in a disposable Windows 10/11 VM

Use Python 3.12 x64 with Tk and an ordinary user account.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r windows.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m skytop.app
```

Use a local vision model via Ollama at http://127.0.0.1:11434/v1 or an HTTPS OpenAI-compatible chat endpoint. Enter the installed model ID. For authenticated requests set SKYTOP_API_BASE to the exact endpoint entered in the UI and SKYTOP_API_KEY in the launching process. An unmatched endpoint receives no key.

Open a blank disposable Notepad document. Ask, consent and focus its editor and pause briefly. The focused editor client area is shared. Keep all other windows clear of the editor. Keep it visible and stationary. Only Notepad supports text edits. Calculator has a separate local button command. Inspect supports limited read-only previews separately. The sandbox checks class and process name, not publisher identity. Do not use secrets or valuable documents.

Review edit shows the exact proposed click or ASCII insertion. Confirm once within 30 seconds and refocus the same editor. Typing requires an empty selection. Skytop checks caret movement after each character and refuses ambiguous offsets at or above 65,535. Stop or Ctrl+Alt+Esc invalidates work. Already sent data and partial edits cannot be recalled. Pointer movement during execution interrupts further input. A changed image alone cannot prove success. No automatic retries.

Native control uses focused child HWNDs and bounded window messages, with no global mouse or keyboard fallback. Unsupported Notepad versions, different focus, geometry, DPI or pixels can prevent edits. A blinking caret can cause a conservative rejection. The accessibility check follows the focused path only.

## Read-only Watch and provider choice

Watch checks the same selected window. It waits for a 220 ms quiet period after bursts of input, spaces requests at least 500 ms apart, and counts inference time toward that spacing. Idle sampling backs off to 800 ms. It sends at most 12 distinct consecutive frames within a 60-second consent window. Each request is independent. The compact panel streams updates with a time and request budget indicator. Stop invalidates late replies and ends the per-session network worker. Focus is checked during sampling and while waiting for responses. A switch away and back between checks can go unnoticed.

Select Native Ollama for its /api/chat image format and enter a server root without /v1. Leave unchecked for OpenAI-compatible chat completions. Changing the protocol restores the corresponding loopback default. No proxy, redirect, automatic provider fallback or silent retry. Ask requires a vision model capable of the JSON plan format.

## Voice and preview

Listen starts Windows shared SAPI recognition for one phrase (up to 12 seconds). Install a compatible Windows speech language and enable microphone access. Windows speech settings apply. Review the instruction manually. Win+H in the field is a fallback. Read answer speaks literal text. Listen interrupts playback and both voice buttons discard edit permissions. Stop requests cancellation. Read + listen separately requests microphone consent during playback. It purges speech on a SAPI phrase event and collects one final phrase for review. Partial speech appears in status only. Use headphones to avoid feedback. No echo cancellation or always-on listening. The listening window is limited to 60 seconds, including up to 12 seconds to finish an interruption. Stop is still available independently.

Click suggestions include a local 320 × 108 pixel crop with a ring around the requested pixel. Black padding can appear at window edges. The preview never enters the outgoing image. Check the location before Review edit. Choose **Show only** to revoke the pending edit and refocus the same editor. After a local frame and target check, two hollow rings mark the suggested pixel for up to three seconds. The marker does not click or move the mouse. Stop, focus loss or obstruction at the center ends guidance. Ask again to request an edit.

## Reproducible local transport benchmark

Run `python -m benchmarks.loopback` with Pillow. The fixture encodes a synthetic 1280 × 720 frame, sends it over local HTTP and validates a fixed click. It uses Freefall's [MIT clock](THIRD_PARTY.md). Linux Python 3.12.16 with Pillow 13.0.0 (different from the Windows pin), 50 samples each, produced median / p95 of 10.30 / 12.11 ms for compatible chat and 10.50 / 11.65 ms for native Ollama format. These measure encoding, transport and parsing only. No inference, desktop capture, audio or action timing is included.

Watch requires streamed text via OpenAI-compatible SSE or native Ollama JSON lines. It shows provisional text up to 25 times a second. The first-text timer starts just before the HTTP call and excludes capture and request encoding. Partial content is display-only. A truncated stream fails the turn. Ask retains a complete validated JSON plan and separate approval.

Provider requests run in a separate spawned process reused within one Watch session. The parent polls at 40 ms intervals during response waits and imposes a 35-second request deadline. It closes the worker when a session ends, loses focus or is cancelled. This isolates blocking network calls, without sandboxing the child or undoing data already sent. Startup, local pipe writes and native capture may delay cancellation. The interval is not a guaranteed stop time.

### Accessibility preflight

UI Automation checks the focused control and up to 24 nodes including the editor and its owning Notepad window before and after each capture. Unknown ownership, protected controls, missing focus or a provider error block sharing. Only structural properties are queried. This does not detect secrets typed into plain text, redact other pixels or make sensitive documents safe. Unsupported Notepad accessibility trees fail closed.

### Experimental Windows Graphics Capture

Build with `native\build.cmd` on Windows x64 with Visual Studio 2022 C++ desktop tools and a recent Windows SDK. Set `$env:SKYTOP_CAPTURE="wgc"` before launching. Requires a D3D11 GPU and cursor exclusion support. WGC acquires the Notepad top-level window locally, then copies only the editor rectangle into CPU memory. Geometry disagreement or unsupported capture stops the request. No display-wide fallback. Remove the variable to return to the default Pillow path.

The bridge currently opens a new session per sample. CI builds and loads the DLL and tests rejection of invalid inputs. Real GPU capture, crop accuracy, border behavior and performance require interactive validation. Keep the Windows sharing border visible.

## Isolated Windows test installation

Use a trusted checkout with CPython 3.12 x64 and Tcl/Tk. Build native capture first if required. In PowerShell, with python pointing to that interpreter, run the following commands.

```powershell
python -m pip download --require-hashes --only-binary=:all: -r windows.lock -d wheels
.\tools\install.ps1 -Offline -Destination "$env:LOCALAPPDATA\Skytop\build-001"
& "$env:LOCALAPPDATA\Skytop\build-001\Skytop.cmd"
```

Use a fresh folder for every build. The script refuses existing destinations and runs a smoke check before creating the launcher. To roll back, close Skytop and start the previous folder's launcher. Keep the base Python installation in place. This is an unsigned developer installation. The lock pins the three x64 wheels observed in Windows CI. It does not attest to the safety of the original packages, the Python runtime or the compiler.

## Optional second model

Enter a different model ID in the review field. Ask sends a second request only when the planner proposes an action. The same endpoint receives the instruction and proposed edit as text, without an additional image. An exact allow_review verdict permits the ordinary human confirmation dialog. Denial, timeout, malformed responses or provider failure block the edit. Watch bypasses both action planning and advisory review. This can add latency and cost. It is not an independent security boundary, and model aliases can refer to identical weights.

## Test model before sharing

Use **Test model** with a selected endpoint and vision model. After confirmation it sends a randomly generated two-color image with fixed prompts, first through structured Ask and then streaming Watch. No desktop capture, edit permissions, user instruction or microphone is involved. A failed test can mean a model formatted its response differently. A pass is a compatibility check for this sample only. Provider charges can apply.

## Read-only inspection beyond Notepad

Build the native DLL and select **Inspect once** in settings for Paint, Calculator, File Explorer, Chrome, Edge, Word, Excel or PowerPoint. Choose **Inspect**. Drag over the local preview to crop it before sharing. Reset crop restores the original preview. The additional six apps are preview-only, with process and window-class checks. Select the target and pause briefly. Skytop checks the process name and focused UI Automation path, captures the client area locally and displays the exact scaled image for approval. The preview expires after 30 seconds. Discard it if it contains anything sensitive. Share once sends only that snapshot and the original instruction for streaming text. It never returns an edit proposal.

This path always uses WGC. A packaged application hosted in a separate process, unsupported Windows build, unsupported GPU or mismatch in window dimensions can prevent inspection. Process names are not digital signatures. Other visible content in the window may be sensitive even if the focused element is safe.

Editor actions also check the Windows last-input timestamp during execution. Even keyboard activity or a mouse that moves back to its original position can invalidate the action. Skytop never reads keystrokes from that timestamp. Typing binds the reviewed insertion offset to the frame, and a failed mouse-down still attempts to release on the same control.

Keyboard navigation uses Tab through the controls, Ctrl+Enter in Instruction to open the Ask consent prompt, Escape in the main window to stop, and Ctrl+Alt+Esc as the global stop shortcut. Windows CI launches the Tk main loop, checks the initial approval state, invokes Stop and closes the app without requesting a real screenshot or microphone.

## Guided follow-up edits

After a visible editor change, verify the result yourself. **Verify & continue** asks you to confirm the previous result and authorize one fresh frame for the same goal. The planner receives only the original instruction, completed edit kinds and current image. Every new edit still needs individual approval. Repeated actions, target or configuration changes, missing visible change or five edits end the sequence. Stop clears the continuation. A pixel difference cannot establish whether a task was completed.

The dark activity label beside Stop is controlled by the application. It identifies local previews, sharing, Watch, editing and microphone use separately from untrusted response text. Idle indicates that the UI has no active session. It cannot certify that a remote service deleted submitted data or that a cancelled native call has already returned.

## Local Calculator button (experimental)

In Instruction enter a single digit, `+`, `-`, `*`, `/` or `=`. You can also dictate and review a phrase like “press plus”. Select **Calculator**, then focus Microsoft Calculator in standard mode and pause briefly. Confirm the exact button and displayed value. Refocus the same Calculator window within eight seconds.

This command uses Windows UI Automation without a model, screenshot, coordinate click or global keyboard input. It checks the package family, window, accessibility path, button identity, expression, display and recent user activity. The command invokes at most one button. An unchanged display can be normal for operators. Never assume a failed verification means the press did not happen. Inspect remains read-only.

This feature needs the modern Microsoft Calculator with a directly owned window and recognized controls. Hosted or unsupported UI trees may be refused. Real Calculator interaction remains subject to the Windows acceptance matrix.

### Create a local test archive

After the native build, run `python tools/package_preview.py Skytop-preview.zip` from a trusted checkout. Use a fresh output filename. The archive contains the runtime sources, DLL, lockfile, install script and notices. It excludes wheels, environment files, tests and build intermediates. For offline installation copy the previously downloaded wheels directory alongside windows.lock in the extracted folder. Use the install command above from that folder. The preview requires Python 3.12 x64 with Tk.

The installer verifies the included SHA256SUMS before installing from a preview. These hashes detect damaged files. They cannot establish who built the archive. Only use a trusted local build. The archive is unsigned and the CI job does not publish it.

### Focus handoff

After permission, Skytop waits up to eight seconds for the selected app. The first eligible target must be stable with no new Windows input for 300 ms. The check runs every 40 ms. A change of target or user input resets the settling timer. Approval and guided continuation are bound to the original editor. Ctrl+Alt+Esc cancels while focus is elsewhere. The short settling interval is separate from capture, speech and provider latency.

Watch compares complete RGB frames before encoding. Unchanged pixels reuse a single in-memory PNG for the session. Edits always use fresh capture and validation. Run `python -m benchmarks.watch_cache` to compare median processing time on 30 pairs of synthetic 1080p frames. This measures only local PNG preparation.

### Floating controls

When available, Ctrl+Alt+Space brings Skytop forward and focuses Instruction. It never opens the microphone, captures the screen or submits a request. During Talk it interrupts for typed input. Other compact sessions and modal prompts ignore it. Ctrl+Alt+Esc remains the separate emergency stop. Hide settings gives the response more room. Watch streams provisional text into the floating view, with a separate trusted activity header, time remaining and completed request count. Stop restores the previous panel size.

### Spoken Watch

Enable **Speak Watch** before confirming Watch to hear completed descriptions through Windows speech. The setting starts off. It never enables the microphone. Repeated answers are skipped, and a newer completed answer can interrupt an older one. Stop or the end of the sharing session cuts playback, including any unfinished final sentence. Use headphones for private information.

**Stream Ask** is enabled by default. When the provider returns the reply field first, the dock shows the provisional text while the rest of the plan arrives. Only a complete, validated plan can enable Review edit. The optional second model and one-use consent are still required when configured. Disable Stream Ask if the provider needs non-streaming JSON. Test model uses the selected Ask mode. No request is retried automatically.

The floating dock chooses a corner of the current monitor's work area, with the taskbar excluded. For approved edits it prefers a corner away from the intended click or editor. Returning to the main panel restores its earlier geometry. If a target is obscured the action still fails closed.

After consent, Ask and Watch start an empty network worker while waiting for focus. No screenshot is taken or transmitted during startup. Run `python -m benchmarks.responsiveness` to compare the median time to the first draft with and without this overlap. Six alternating samples per mode use a stable synthetic target, a generated card and a local HTTP fixture with a 120 ms delay between two reply chunks. These timings exclude actual desktop capture, GUI paint, remote networks and model inference.

### Talk with Notepad (experimental)

Use headphones in a private room. Select a streaming vision model, choose **Talk**, confirm and focus a disposable Notepad editor. Windows shared speech recognition stays active between turns. Interrupt with a new phrase during inference or playback. Say “stop listening” or press Ctrl+Alt+Esc. Use the shortcut if recognition fails. “Plan edit add a heading” closes Talk and fills Instruction for review. Ask requires separate consent and every edit requires approval.

Talk sends final transcripts, a fresh editor image per request and the last three completed text exchanges to the chosen provider (eight requests, two-minute session budget). Skytop uses Windows speech services and sends no raw audio to the vision model. Nearby voices and speaker echo may be recognized. No echo cancellation or speaker identification. Streamed sentences can play before an error is detected. Stop cannot retract sent content or played sound. Native calls may delay cancellation. Use synthetic data only.

### Replanning

Ask checks editor pixels and insertion position locally after planning and again after optional model review. Stale edits are discarded. Enable **Replan once if editor changes** to allow one replacement image and a new proposal during that request. The same reviewer checks the replacement. A veto ends planning. No failed input is retried. Always verify the result before continuing.

### Watch freshness during input

Watch samples locally about every 800 ms while waiting for a provider and checks the selected region again locally before displaying the completed response or starting narration. Changed pixels or further input during that check discard the result. The discarded request still counts toward the sharing limit. An unchanged editor after mouse movement does not require a second model call. Draft text may already have appeared. This check does not detect all changes made without user input or interrupt audio already playing.

### Native Watch comparison

Install x64 MSVC Rust (rustc on PATH) alongside Visual Studio before running native/build.cmd. The build runs Rust tests and creates skytop_vision.dll for exact RGB row comparison. Watch retains one immutable RGB buffer and PNG in memory. A source checkout without the DLL compares complete byte strings. Changed frames still share the entire approved editor region. The local row span never grants permission to edit.

### Talk / Watch window selection

In settings choose Notepad, Paint or Calculator before starting Talk or Watch. Confirm the provider and focus the chosen app. Notepad shares its editor only. Paint and Calculator share the entire client area, including visible file content or history, scaled to fit 1600 × 1000. Use disposable data. These sessions use Windows Graphics Capture and refuse unsupported window hosts. Focus changes, resizing or closing the bound window can end the session. Switching apps requires fresh consent. Ask and spoken edit staging remain restricted to Notepad.

During Talk, press Ctrl+Alt+Space (when registered) to interrupt and type. Wait for **Mic off**. Skytop closes its recognition grammar before focusing the text field. Other Windows microphone consumers may still be active. Enter a correction up to 2000 characters, press Enter, then refocus the original window within eight seconds to resume recognition and share the next frame. The original session deadline, request count and completed exchanges carry over. Ctrl+Alt+Esc cancels instead.

The optional review model receives each eligible proposal and the instruction concurrently with local editor verification. Even a proposal invalidated by an editor change can reach this model. No image goes to the reviewer. A veto, refusal, timeout or incomplete response blocks the edit. OpenAI-compatible reviewers must return one choice with finish_reason stop. Native Ollama must report done. A positive verdict still requires a fresh local check and human approval.

The live dock shows remaining Talk time and the typing shortcut when registered. The Windows workflow exercises the switch with simulated speech events, calls the installed Rust DLL, and checks that changing a DLL after packaging prevents installation. The manifest detects corruption but does not authenticate the publisher.

If the selected region changes during inference, Watch discards the pending response and replaces its network worker before another request. A moving scene can consume the budget without producing a stable answer. Each submitted frame counts even when superseded. Local sampling runs during transport polls and may pause during native or blocking calls. This is sampled vision, not a provider video stream.

### Gemini Live (experimental cloud mode)

With Python 3.12 x64 on Windows set SKYTOP_LIVE_KEY and SKYTOP_LIVE_MODEL (a Gemini Live audio model ID without the models/ prefix) in the launching environment. Choose the Talk / Watch window selector, then Gemini Live. Review the separate cloud prompt, focus a disposable window and speak after connection. This ignores the ordinary model endpoint. Google receives continuous 16 kHz mono microphone PCM and approximately one JPEG per second of the selected region over a fixed TLS WebSocket. Budget is 60 seconds including setup. Charges and provider data policies apply. No desktop tools are offered to this model.

Ctrl+Alt+Esc ends the worker. Focus loss or an unsupported device can also end the session. The worker plays 24 kHz output, clears buffered speech on server interruption and estimates a correlated delayed playback component using Python 3.12 audioop. This three-path correlation canceller cannot remove all room reflections or isolate nearby people. Use headphones. No automatic fallback. Driver support, cloud handshake, audible latency and real-room echo suppression require physical Windows testing.

### Local workflows (experimental)

Enter **Edge down, File Explorer up** in Instruction and choose **Workflow**. Up to four distinct applications can participate from Chrome, Edge, File Explorer, Word, Excel and PowerPoint. Focus each intended scrolling surface in order, then confirm the exact list. The app switches windows and requests one large vertical UI Automation scroll per step. It checks direction and movement before advancing. Scroll-only steps use no network, screenshots or keyboard injection. A model cannot submit a workflow.

The review expires after 30 seconds. The sequence runs for at most 12 seconds between checks. User input, missing focus, changed geometry, unsupported scroll providers, ambiguous ownership or unverified movement halt remaining steps. Windows may prohibit the foreground switch. UI Automation calls can block and a delivered scroll cannot be recalled. Modern browsers frequently expose content through separate processes, which the strict identity checks can reject. Use disposable test documents and avoid sensitive surfaces.

In Gemini Live the dock displays separate MIC and OUT meters from measured PCM levels. A flat meter may indicate silence or a stalled device. Use Stop to end the session. Windows CI tests WinHTTP upgrade and frame exchange against a loopback fixture with a dummy credential. This does not validate Google's authentication or a model account.

### Standalone installer build

Use a clean Windows x64 build runner with CPython 3.12, Visual Studio build tools, Rust and Inno Setup 6. Follow the Windows steps in .github/workflows/ci.yml to build the native modules, lock-verified wheels and inventory. Run tools/build-standalone.ps1 in a fresh checkout. The test runs only on a disposable account and checks isolated imports, shortcuts, launch and removal. Do not run the CI uninstall test on a personal machine.

### Legacy v0.1.0 installer build

After native/build.cmd run tools/build-installer.ps1 -TestCertificate in Windows PowerShell for a disposable test signature. This creates and removes an untrusted test key in the current user's personal store. It never adds a trusted root. To build with an existing authorized code-signing certificate use -Thumbprint and -TimestampServer instead. The publisher path requires a valid timestamped signature. Double-click Skytop-Setup.exe for the Windows Forms wizard or pass a new absolute destination directory on the command line. Requires Python 3.12 x64, network access for locked wheels and permission to run local PowerShell scripts. No automatic elevation or policy override. Do not distribute test builds.

**Live motion** is optional. After the first frame it samples the selected region up to four times per second, packing each sequence into a 1024 × 768 JPEG in reading order. This can show short-lived changes. Small text may be harder to read. Network cadence remains about one JPEG per second with a separate consent count of up to 237 samples. Slow capture reduces the sample rate. The echo filter estimates up to three correlated paths, rejects weak matches and expires stale playback references.

**Open URL** passes an explicitly confirmed plain HTTPS address from Instruction to the default browser. Only simple paths and domain names are supported. Check the resulting page yourself. Redirects and page behavior belong to the browser.

**Workflow** also accepts mixed steps, for example **Edge fill title: First draft, File Explorer down, Notepad insert: Meeting notes**. Each app can appear once. Focus the requested surface for each step and review the ordered operations before execution. Browser steps support only focused empty UI Automation edit controls inside a document, with exact labels Title, Notes, Description, Comment, Search or Subject. The field must support ValuePattern. No submit or Enter is sent, but websites can transmit text immediately. Do not use secrets, accounts or sensitive forms. Cross-process browser controls may be refused. The browser title and node identities are compared locally and are not proof of page origin.

Notepad insertion checks the approved pixels and caret, then verifies caret movement character by character. Use simple ASCII test text of up to 120 characters per edit. No saved file, undo or rollback is implied. Stop cancels remaining steps. An already delivered change may remain.

### Workspace

Alt+1 opens Screen, Alt+2 opens Voice & Live and Alt+3 opens Local actions. Screen selects the target for Talk, Watch and Gemini Live. The Live panel repeats its name. Test model, Stop and approval controls remain independent of the selected tab. Windows 11 can use native rounded corners and title-bar colors. The application still uses Tk widgets.

**Voice & Live → Check devices** offers a 20-second opt-in Gemini microphone and speaker test using only a generated two-color card. Keep Skytop focused and ask for the two colors from left to right. The report checks connection, PCM energy in each direction and the order of colors in the output transcription. Background noise can register as microphone input. Confirm audible sound yourself. No desktop pixels, transcript or audio files are saved by this check. Provider charges and data policies apply.

### Free AI without a local model

Select **AI options → OpenRouter free models**, approve the browser login on openrouter.ai and return to Skytop. The localhost callback uses a random port, a single-use state and PKCE S256. OpenRouter issues a personal key automatically. It is stored in Windows Credential Manager if available. **Disconnect** removes it locally. Revoke the key in your OpenRouter account to invalidate it, including before uninstalling.

Skytop locks this login to https://openrouter.ai/api/v1 and openrouter/free, with no review model or paid fallback. This is an application restriction, not a provider-level spending cap on the key. Use Test model with synthetic colors before sharing any content. Free routing can select different providers and may be unavailable, rate limited or inconsistent with structured editing. Start with Inspect on a disposable image. Approved prompts, transcripts and images are sent to OpenRouter and downstream providers. Talk uses Windows speech. Gemini Live requires separate credentials.

### Floating dock (0.1.3)

Open Skytop, connect a provider and choose an app. With Paint open, type a question, press Enter, accept local capture and focus Paint. Crop and approve the preview to stream a reply into the dock. Browser, Explorer and Office targets also use single-image preview. Notepad Ask shares the editor after consent and opens Workspace for proposed edits. Voice and Watch work only with Paint, Notepad and Calculator. Voice uses Windows speech with turn limits. Ctrl+Alt+Space summons the field or switches Talk to typed correction when registered. Ctrl+Alt+Esc cancels. Workspace opens advanced settings and Dock returns. Changing views cancels the current task.

Design reference [Skydive walkthrough](https://learn.chatgpt.com/docs/features/skydive). Verify on a physical desktop at 100% and 150% scaling, checking Stop visibility, capture boundaries, interrupted speech and focus return. No unrestricted cross-app drive or continuous free video.

### Companion controls (0.1.4)

- Auto samples the foreground process and class every half second while the dock is idle. Only supported app names update the selector. Choosing manually disables Auto. Check the displayed app before approving. Selection alone does not capture pixels. The first matching window you focus after consent still determines the actual target.
- Click the animated orb or Voice, approve and focus Paint, Calculator or Notepad. Windows speech handles up to eight turns in two minutes. Use headphones. The mic trace depends on SAPI audio level events. The orb also pulses at idle. Interrupt a reply with “Actually, only explain the title” to keep the interrupted question in context. Ctrl+Alt+Space offers typed correction when available. Say “stop listening” to end.
- Draw then focus the selected app. Drag to highlight, Shift-drag for freehand, right click to clear. The overlay blocks underlying pointer input and disappears on Esc, focus change or after 45 seconds. Local only, no document changes.
- Type “scroll Edge down then scroll Word up” and choose Run steps. In Talk, say “run workflow scroll Edge down then scroll Word up”. Allow window checks, then review before movement. One visible restored window per app and a focused UI Automation scroll area are required. Up to four distinct supported apps. User input cancels subsequent steps. Workspace still handles explicit reviewed edits. No arbitrary AI-generated actions.
- Windows manual checks remain for audio levels, recognition during playback, monitor scaling, ink alignment and foreground restrictions across real browser and Office versions.

### Hands-free Windows commands (standalone 0.1.6)

Close the old Windows Speech Recognition toolbar first. Click the orb or **Voice**, approve two minutes of local command listening and wait for Listening. Say “open Downloads”, “open Chrome”, “open Spotify”, “open YouTube”, “scroll down” on a supported browser or Office page, “maximize window” or “stop listening”. Ctrl+Alt+Esc stops the session. No app selection, Send button or AI login is required. The default microphone and an installed Windows English speech engine are required. English commands are preferred. Experimental “Chrome kholo” variants use English pronunciation. Nearby speech can trigger commands.

The private listener uses System.Speech and a local vocabulary from Windows AppsFolder. Only distinct supported labels are offered. Certain utilities, ambiguous or complex names and arbitrary command lines are excluded. The app requests a launch, it does not verify that every app has opened. No arbitrary desktop automation. **AI Talk** is separate and still uses shared Windows dictation with a configured model and limited capture scope. Use **Screen** to change that target. Source builds require the standalone helper for hands-free commands.

### Voice on launch (0.1.7)

In the interactive installer select **Allow microphone and start listening whenever Skytop opens**, then leave **Open Skytop** selected. Nearby voices can launch apps and websites. The microphone stays active until you stop or exit. Version 0.1.11 adds optional startup at Windows sign-in. Disable under Options after stopping. On Windows, desktop microphone access must also be enabled under Privacy & security → Microphone. The installer does not change OS privacy settings.

Say **Open Chrome**, wait for the listening indicator again and say **Open YouTube**. A standard Chrome installation is resolved directly and the next supported website opens in that browser. Otherwise Windows handles websites in the default browser. Say **stop listening** or press Ctrl+Alt+Esc. With startup enabled, Ctrl+Alt+Space resumes from idle when available. Current standalone builds use offline English Whisper. The synthetic test cannot simulate a laptop microphone or accent.

### Command microphone (0.1.8)

Use **Mic test** from the listening bar or dock, select the input, then **Record & play 3s**. Recognition stops during this test. The helper captures 16 kHz mono audio in memory and plays it on the default output. Try another input if playback is silent. **Start listening** saves the selected name and index for hands-free commands. Re-select after device changes. AI Talk and Gemini Live have separate audio paths.

The meter shows peak sample level from the same buffer stream fed into command recognition. A signal can include background noise. Uncertain guesses do not execute. The Windows build feeds synthetic PCM through this stream to test level reporting and recognition. Physical recording and playback still need laptop testing.

### 0.1.9 standalone voice commands

The standalone command listener uses a bundled English Whisper tiny.en model on CPU. No model login, network inference or separate model install. Audio is handled in memory. Only short standalone commands matching the local catalog run. Try “Open Chrome”, pause, then “Open YouTube”. A displayed transcript is an estimate. The time shown is from the last detected voice frame to command dispatch, including a 360 ms pause, excluding app launch. Use Stop to cancel. Automatic listening can pick up speech from nearby people or speakers. AI Talk remains separate.

The Windows test sends synthetic speech through the bundled listener, speech segmentation, decoder and command matching with a simulated launcher. It does not test the microphone, real accents, or browser startup. This build is experimental.

If the short audio decoder repeats an identical app or site launch verbatim, Skytop dispatches it once. Mixed requests and partial repeats are rejected.

### Windows CPU selection in 0.1.10
The installer includes two local speech binaries sharing the same weights. Windows reports AVX2 availability before the faster binary is chosen. Recognized launches display the matched command once. Unmatched audio still shows the decoder output.

The Windows fixture feeds three synthesized requests without real-time spacing. Each fixture dispatch measurement includes 360 ms for endpoint detection plus decoding and a mock launch. It excludes synthetic queue wait and browser startup. Real sessions count queue wait and discard commands older than three seconds.

Say “Open YouTube in Chrome” or “Open Gmail on Google Chrome” for a direct launch. YouTube, Google, Gmail and ChatGPT are the only supported sites for this shortcut. It remembers Chrome for the next site in that voice session. If Chrome cannot be located the explicit command fails without switching browsers. Repeated “Stop listening” transcripts also end listening.

### Hands-free orb in 0.1.11
In interactive setup, enable hands-free listening and optionally its Windows sign-in task. Nearby voices or speaker audio can trigger commands. While listening, the bottom-center orb reacts to mic input. Green flashes indicate dispatch, amber indicates a missed command and violet means loading or checking. Hover for the latest status, click to stop and return to the workspace. Ctrl+Alt+Space toggles commands from idle when available. Ctrl+Alt+Esc stops the session. With hands-free disabled, manual activation asks before a two-minute session.

A 240 ms pre-roll and 360 ms end pause help preserve quiet starts and pauses. Unmatched short audio can receive one wider-context offline retry. Known refusals skip retry. No mapping from “Throne” to Chrome. The model is still English-only. Test on physical hardware with quiet speech, pauses, negation and background voices before release.

### Voice follow-ups in 0.1.12
Try “Hey Jarvis, open Chrome”, “Search YouTube for Java tutorials”, then “Confirm search”. The orb previews the decoded query for 12 seconds. Say “Cancel” to discard it. Only a separate confirmation sends the query via your browser. Nearby voices can also confirm. Browser history and the chosen service can retain searches. Audio recognition stays local.

For one minute after a successful search, say “Now search that on Google” to preview the same query there. “Search for guitar lessons” follows a recent YouTube or Google launch or search and otherwise defaults to Google. Stop clears the session. “What time is it?” and “What day is it?” display local answers. Jarvis is an optional prefix, not a wake-word detector. These are English commands, not open-ended conversation.

### Assistant preview 0.1.13

- Stop the orb and open Options to switch between English and experimental Hindi / Hinglish. Say “क्रोम खोलो”, “Chrome mein YouTube kholo” or “समय क्या है”. The multilingual model ships with the installer. Recognition varies with pronunciation. The Windows speech voice determines how replies sound.
- “What time is it?” and “What day is it?” speak local answers. “Ask AI what is Java” previews the decoded question and provider before sending text. Requires configured OpenAI-compatible or Ollama service. Replies are read aloud and cannot issue commands. The microphone pauses during speech. Automatic listening resumes on success. Ctrl+Alt+Esc stops playback.
- “Remember my name is Bhawani”, “What is my name?” and “Forget my name” require on-screen approval. Only a preferred name persists in the current user's Windows Credential Manager. Clear it via Options before uninstalling. It is never automatically added to provider requests.
- “Open Chrome then open Notepad” previews two or three supported launches. Say “Confirm routine” within 12 seconds or “Cancel”. Launch requests are sequential and cannot verify app readiness. Nearby voices can confirm. No arbitrary scripting or file changes.
- “Watch Chrome” requests read-only spoken Watch for a supported app. After approval focus the intended window within eight seconds. Up to 12 changed views over 60 seconds go to the selected vision service. Chrome, Edge, File Explorer, Word, Excel and PowerPoint share the entire client, including tabs or documents switched inside the same window. Use disposable data. A different foreground window ends Watch. Ctrl+Alt+Esc stops it. Gemini Live retains its separate narrower scope.

Say “Save study mode open Chrome and Notepad” and review the labels before saving. “Start study mode” loads those labels locally and previews them again. Say “Confirm routine” to launch. “Forget study mode” or Options clears the saved routine. Clear both profile entries before uninstalling to remove them from Windows Credential Manager.
