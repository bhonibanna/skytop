# Skytop — Engineering Plan

Status: Production development on dev/skytop-realtime, branched from dev/skytop-mvp. Supervised Notepad edits, local Calculator button commands and experimental Talk and Watch for Notepad, Paint and Calculator. See ARCHITECTURE.md for the Freefall decision. Interactive Windows sign-off pending.

## Goal
Build an Apache-2.0-compatible, open-source, Windows-first AI desktop assistant with real-time voice, screen understanding, controlled desktop actions, user interruption, annotations, and pluggable cloud/local models.

## Source research
- https://github.com/walidboulanouar/freefall — MIT, chosen architectural reference. Timing source reused with notice.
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

## Production target

The branch name identifies the development line. The end goal is a maintained production Windows application. Each milestone needs implementation, regression tests, operator documentation and evidence against the acceptance criteria. Record incomplete checks explicitly.

| Milestone | Evidence so far | Remaining exit criteria |
| --- | --- | --- |
| Source and licensing | Three source reviews, wheel inventory and Freefall clock attribution | Audit resolved dependencies, assets, binaries and SBOM |
| Windows base | Hashed wheel lock, native compilation, offline install, CI launch and stop | Verify fresh-machine installation, upgrade, rollback and compiler provenance |
| Perception and control | Pillow and opt-in WGC, UIA focus ancestry, caret and last-input checks | Validate UIA password exclusions on real apps, mixed DPI, reliable target selection and action verification across approved apps |
| Agent | Mixed local UIA field, scroll and Notepad workflows, synthetic probe, concurrent review-model veto and local verification, optional single replan, guided continuations and worker termination tests | Live provider testing, benchmark reviewer, verified recovery and semantic result checks |
| Voice | Experimental WinMM duplex, three-path echo filter and synthetic-card Gemini device check, window-bound Talk with typed interruption, sentence streaming, partial transcription and voice interruption | Real microphone tests, VAD and echo handling, microphone privacy and measured stop latency |
| UX | Tabbed workspace, DPI-scaled dock, live PCM meters, incremental streaming, keyboard summon, local preview cropping and native guidance rings | Accessible onboarding, validate trusted activity indicator and Show only marker on mixed-DPI hardware |
| Performance | Optional four-sample motion grid, Rust RGB comparison, synthetic transport, handoff timing, Watch caching and hosted Windows pixel fixtures | Measure p50/p95 first text, voice response, takeover, CPU, memory and target accuracy on named Windows hardware |
| Release | Test-certificate setup build, installed imports and manual matrix in docs/windows-test.md | Independent security review, trusted publisher signature, update and rollback tests, Windows 10/11 sign-off and maintainer approval |

Never trade user consent for faster execution. A failed safety gate blocks release regardless of benchmark results.
