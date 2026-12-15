# Release-blocking Windows acceptance checklist

Use a disposable Windows 10/11 VM, non-admin user, no private data.
- [ ] Install dependencies; start UI; verify global Ctrl+Alt+Esc registers and stops during capture, request, pending approval and typing.
- [ ] Use Notepad and a configured vision model; inspect reply, click proposal, approve one click, then request one text action. Check coordinate accuracy.
- [ ] Verify deny/Stop, approval expiry, stale screenshot, target movement, obscured target, focus changes, network timeout and invalid model response never trigger input.
- [ ] Check primary display scaling at 100/125/150/200%; reject off-primary input; verify screenshots do not leak unexpected overlays.
- [ ] Check Windows Win+H dictation and SAPI output; voice typing depends on OS settings. TTS interruption is not implemented.
- [ ] Verify local Ollama and each selected cloud endpoint separately; review privacy, model image support, redirect rejection, no key in logs.
- [ ] Adversarial screen prompt injection, misleading approval descriptions, sensitive dialogs, race between target validation and input. No production use until independent security review.
- [ ] Add lockfile, dependency audit, real Windows integration tests, installer signing and accessibility.
- [ ] Maintainer approves license and merge. No release before all applicable gates pass.

Automated tests currently cover pure schema, cancellation state and URL policy only; actual OS and provider behavior requires manual testing. CI results must be checked, not assumed.
