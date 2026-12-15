# Skytop — Engineering Plan

Status: Experimental Notepad sandbox on dev/skytop-mvp. See ARCHITECTURE.md for the Freefall decision. Interactive Windows sign-off pending.

## Goal
Build an Apache-2.0-compatible, open-source, Windows-first AI desktop assistant with real-time voice, screen understanding, controlled desktop actions, user interruption, annotations, and pluggable cloud/local models.

## Source research
- OpenAI Skydive: public product demonstrations and technical descriptions only; no claim of access to proprietary internals.
- https://github.com/icodehq/icode-dive — Apache-2.0; Electron UI, Go sidecar, Windows bridge, dry-run/review policies, local STT, tests, NSIS packaging. Candidate reference/foundation.
- https://github.com/Valen-Team/open-skydive — Apache-2.0; visual annotations, pointer takeover, speech, OCR, MCP. Windows desktop control described as experimental.

## Engineering phases
1. Audit source code and dependency licenses, architecture, release integrity, and security posture; document what is confirmed versus untested.
2. Establish Windows build and CI, reproducible development environment, smoke tests, license and third-party notices.
3. Implement native screen/window capture and accessibility-tree inspection, reliable DPI coordinates, secure mouse/keyboard execution.
4. Implement agent model adapters and state machine: observe, plan, approve, act, verify, recover; local and cloud providers.
5. Add voice streaming, barge-in, cancel/stop, and user mouse takeover.
6. Add screen annotation overlay and nonintrusive floating UI.
7. Benchmark end-to-end latency and action accuracy; optimize capture, batching, caching and concurrent streams.
8. Security review, real Windows 10/11 manual testing, installer, documentation, and release candidate.

## Non-negotiable safety
- Never execute desktop actions without explicit user permission and visible stop controls.
- Require approval for destructive, financial, credential, account, or external-send operations.
- Protect secrets; avoid capturing sensitive windows by default; redact logs.
- Test cancellation, focus changes, DPI scaling, multi-monitor, unexpected dialogs, and failure recovery.
- Do not merge into main or publish a production release until Windows testing passes.

## Definition of done
A signed-off Windows test matrix, reproducible installer, documented provider setup, passing CI, working voice/screen/control demo, security review, and measured latency and accuracy. No performance claims without measurements.

## Next work item
Verify private Windows capture, accessibility and interruption on real Windows 10 and 11. Measure first-token latency and target accuracy before widening control.
