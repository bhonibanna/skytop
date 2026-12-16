# Release-blocking Windows acceptance checklist

Use a disposable Windows 10/11 VM, non-admin user, no private data.
- [ ] Install dependencies; start UI; verify global Ctrl+Alt+Esc registers and stops during capture, request, pending approval and typing.
- [ ] Use Notepad and a configured vision model; inspect reply, click proposal, approve one click, then request one text action. Check coordinate accuracy.
- [ ] Verify deny/Stop, approval expiry, stale screenshot, target movement, obscured target, focus changes, network timeout and invalid model response never trigger input.
- [ ] Check primary display scaling at 100/125/150/200%; validate negative origins and mixed-DPI boundaries; verify screenshots do not leak unexpected overlays.
- [ ] Check Windows Win+H dictation and SAPI output; voice typing depends on OS settings. Test Listen, Stop and playback purge mid-sentence.
- [ ] Verify local Ollama and each selected cloud endpoint separately; review privacy, model image support, redirect rejection, no key in logs.
- [ ] Adversarial screen prompt injection, misleading approval descriptions, sensitive dialogs, race between target validation and input. No production use until independent security review.
- [ ] Review wheel hashes and dependencies, interactive Windows integration, installer signing and accessibility.
- [ ] Maintainer approves license and merge. No release before all applicable gates pass.

CI exercises a blank owned Tk surface on Windows. It checks client-area dimensions against Pillow and sends WM_NULL. An additional hosted-only fixture separately exercises scoped Notepad input when supported. Record build, Windows version, display topology, model ID, timing samples and manual outcomes for each gate. Test the classic Edit and modern RichEdit controls separately. Refuse unsupported control classes. Verify the crop excludes non-client chrome, other tabs and overlapping content. Validate Stop while minimized, watch expiry, and focus changes during model requests.

- [ ] Inspect the focused UIA ancestry on classic and modern Notepad. Verify denial before capture on password, disabled, cross-process and missing editor nodes. Repeat after changing focus mid-capture. CI initializes the native UIA walker and uses simulated ancestry for policy coverage.

- [ ] Verify insertion in both supported Notepad variants. Confirm a nonempty selection, manual caret movement and a rejected character stop further typing. CI uses a hidden standard EDIT control for WM_CHAR and EM_GETSEL. It does not validate modern Notepad RichEdit behavior.

- [ ] Test the optional reviewer with a distinct model, denied verdict, malformed reply, unavailable model and a focus switch between planning and review. No failed or partial review should expose an enabled approval button.

- [ ] Test Read + listen with a headset, speakers, unavailable microphone and incompatible recognition language. Measure time from audible speech onset to playback silence. Confirm partial hypotheses never submit an instruction or approve an edit. Test Stop during recognition and startup.

- [ ] Paint and Calculator via Inspect. Test discard, timeout, hotkey, private data outside the window, overlap, app switching, movement and negative display origin. Use a local test endpoint to compare decoded request pixels to the exact approved preview. Confirm no approval button is enabled by streamed text.

Run `python -m benchmarks.windows_capture --strict` after the native build. Keep the fixture foreground. It measures ten captures each of a test-owned four-color canvas, including session creation and polling. It validates dimensions and quadrant colors, never saves pixels, and exits unsuccessfully for any unavailable backend in strict mode. Hosted CI records unverified backends separately when running without --strict. A green CI badge alone cannot sign off WGC.

The Windows runner for [9e15970](https://github.com/bhonibanna/skytop/actions/runs/49666096569) captured ten correct 400 × 260 synthetic grids per backend. Median / p95 were 2.82 / 3.52 ms for Pillow and 139.96 / 215.31 ms for the first WGC implementation. This is a hosted fixture baseline only. Compare cold versus repeated captures on the same hardware. The revised bridge caches the D3D device per thread, never window sessions or frame contents.

- [ ] Use a disposable multi-step edit. Verify each new screenshot and edit requires fresh approval. Attempt an identical second edit and a window switch. Check Stop clears the continuation, and an unchanged result or fifth edit disables continuation.

## Interactive Notepad preflight

On each target Windows machine, start with one blank disposable editor. Run `python -m benchmarks.notepad` from the checkout. After confirmation focus that editor. This runs ten real capture, focus, accessibility, caret and encoding checks locally. It sends no model traffic or input. Switch away to interrupt. Record only the aggregate JSON result. Repeat with SKYTOP_CAPTURE set to wgc after the native build. Compare OS build, monitor count and DPI. A pass cannot sign off voice, desktop accuracy, privacy, manual takeover or security review.

GitHub-hosted Windows CI also tries a new blank Notepad process and accepts only the exact process and selected editor it started. NOTEPAD_RESULT records support or an unverified reason. It never attaches to an existing document, writes text, saves pixels or contacts a provider. A hosted Server result does not replace Windows client testing.

[Run 53](https://github.com/bhonibanna/skytop/actions/runs/49666812705) exercised the mapped Tk window, Stop, isolated install and synthetic capture. The WGC grid median was 132.69 ms and p95 was 196.25 ms. [Another runner](https://github.com/bhonibanna/skytop/actions/runs/49666684706) took 4075.16 ms on the first WGC frame. Hardware and startup variability prevent a general speedup claim. Pillow remains the default for Notepad.

The separate EDIT_RESULT probe runs only on a disposable GitHub-hosted Windows worker. It uses a new local Notepad process, validates ownership and an empty editor, simulates one approval for a fixed literal, and checks exact text, selection offset, document length and visible change. It never accepts network data, command line text or an existing editor. The fixture process is discarded without saving. A refusal or unsupported environment is unverified, not sign-off. This does not exercise human consent, Windows 10/11 client builds or general application control.

- [ ] Microsoft Calculator in Standard mode. Test digits and operators separately, verify the displayed result and confirm exactly one invocation. Test declined approval, stale display, another instance, Stop and keyboard takeover. Confirm Inspect never offers input. Test localized and hosted variants for graceful refusal.

Native button coverage uses an owned Win32 button with ID 107, resolves it using the same UIA search and ancestry checks, refuses a cancelled invocation and checks for exactly one WM_COMMAND after the approved test. This verifies the UIA mechanisms independently from Microsoft Calculator package and layout compatibility.

`python -m benchmarks.sapi` directs a fixed synthetic sentence to a memory stream and checks that a second utterance can be purged. SAPI_RESULT measures internal queue timing, which excludes microphone, hardware playback, VAD and acoustic echo. The provider round-trip tests decode synthetic colors via local HTTP only. Live model accuracy and provider latency still require separate testing.

- [ ] Time handoff from stable focus to capture after Ask. Test transient Alt+Tab targets, changing input, eight-second timeout, wrong editor, global Stop during handoff and returning to the approved target. No capture before the stable interval.

- [ ] Confirm Watch is silent by default. Enable Speak Watch and verify the consent notice changes. Try duplicate and changing responses, unavailable speech output and Stop during narration. Confirm microphone recognition remains inactive. Check keyboard summon while idle and verify it does not steal focus during an active compact session.

### Talk and replan acceptance

- [ ] Decline Talk. Verify no speech session, network request or capture. Accept with a headset, ask a question and refer back to it. Confirm Windows speech grammar closes on focus loss, timeout, Stop and provider failure.
- [ ] Interrupt a slow response before its first token and during audible speech. Measure onset to silence and onset to replacement transcript. Verify no superseded speech resumes. Repeat with speakers to characterize echo and false triggers.
- [ ] Say “plan edit add a title”. Confirm the instruction is staged only. Verify the next Ask prompts for sharing again.
- [ ] Change the caret during planning and review. Verify no stale proposal appears. With replan enabled check for at most two images, fresh review, and separate manual approval. A second change must cancel.

The automated test in tests/test_talk_stream.py interrupts a local HTTP stream after its first sentence, then runs a replacement turn on both protocols. Windows directs actual SAPI speech to memory. Simulated recognition events do not measure physical microphone onset or audible stop time.

### Real-time branch

- [ ] Run the Rust edge tests via native/build.cmd and compare single-pixel changes against the fallback in the installed preview.
- [ ] Choose Paint and Calculator separately in Talk and Watch. Confirm scope, lack of editor permissions, failure on window replacement and absence of unrelated desktop pixels.
- [ ] Use Ctrl+Alt+Space while speech is queued. Confirm recognition closes before the correction field opens, Enter alone sends nothing, only the original window resumes, and Stop clears unsent text. Repeat near the deadline.

### Pointing and one-shot inspection

- [ ] Request a Notepad click with disposable content, choose Show only and refocus without moving the caret. Confirm no click, unchanged pointer and foreground, hollow marker for at most three seconds and disabled approval. Check Stop, changed document, obstruction, negative monitor coordinates and mixed DPI.
- [ ] For each Inspect once target verify a different app cannot satisfy selection. Check that browser tabs and paths outside a manual crop are absent from a local test endpoint. Verify Reset, Discard, expiry, focus loss during capture and Stop before sending. Cross-process accessibility trees may be refused.
- [ ] Confirm the preview-only apps do not appear in Talk or Watch. No test with private accounts or documents.

### Live and cross-app gates

- [ ] Verify Google Live authentication on a disposable account. Check the exact model ID, costs, keyboard kill, focus loss during setup and transmission, connection drops and timeout. Check for no camera, no system-wide video and no desktop action path from received messages.
- [ ] On speakers and headphones, measure capture delay, double-talk, far-end-only suppression, user interruption to audible silence and first spoken response. Repeat with device removal and microphone access denied. Test 16 kHz input and 24 kHz output support. Record p50/p95 and any transcription errors.
- [ ] Confirm each named target supports UI Automation scroll on the intended area. Use separate test windows for Edge, Chrome, File Explorer, Word, Excel and PowerPoint. Deny unsupported surfaces. Check exact window binding, mixed DPI, modal prompts, refusal, timeout and pointer takeover between steps. Verify an earlier partial success never causes a retry.
- [ ] Check meter legibility, visible Stop and remaining time under high contrast and 100–200% scale. Captions are model output, not trusted permission prompts.

The synthetic pipeline test runs a simulated microphone, speaker, screen and socket in a separate interpreter. It checks setup, the first JPEG, microphone upload, returned PCM and playback purge together. It cannot establish provider interoperability, acoustic performance or live device readiness.

### Realtime acceptance evidence

Record the commit, Windows version, model ID, audio devices and display topology without API keys, transcripts or private documents.

- [ ] Run Voice & Live → Check devices in a quiet test room. Confirm consent before microphone use, correct colors, audible output, stop while connecting and shutdown on focus loss. Record the four indicators separately. A synthetic card test does not establish desktop capture privacy.
- [ ] Compare ordinary Live to four-sample mode using an owned window with a visible timer. Verify order, transmitted image count, sample freshness, response delay and small-text accuracy. Do not report grid samples as independent provider frames.
- [ ] Play synthetic speech with delay and simultaneous speech. Measure attenuation, near-end distortion and stop latency on physical Windows 10 and 11 hardware. Synthetic correlations alone cannot validate room acoustics.
- [ ] Test explicit HTTPS navigation, incorrect domain, browser title changes, empty Title vs populated or password fields, and no submission. Verify one mixed workflow on a disposable page and an unsaved Notepad document. Confirm Stop between actions and manually verify resulting characters. The owned native EDIT test only checks the ValuePattern API.
- [ ] Test Alt+1 through Alt+3 at each supported display scale and verify Stop is always reachable.
- [ ] Record Get-AuthenticodeSignature signer, timestamp and trust for a publisher build. The ephemeral CI signer is deliberately untrusted. Verify clean install and rollback on independent machines before release.

### Standalone laptop matrix

- [ ] Use a clean x64 standard account without Python and a separate machine with Python 3.14 first on PATH. Compare the setup hash against the CI log.
- [ ] Disconnect the network. Run the standalone wizard, check Start menu, desktop shortcut and launch on Finish. Confirm no admin request, Python setup, PowerShell script or dependency download.
- [ ] Verify Ctrl+Alt+Esc, Calculator, model worker start and stop, optional WGC and Live. Reconnect only for an explicitly approved provider test.
- [ ] Close Skytop, remove it through Installed apps and verify shortcuts are removed. Verify unrelated Python installations and documents are unchanged. Record leftover files, upgrade behavior and security warnings.
