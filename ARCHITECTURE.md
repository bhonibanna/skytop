# Foundation and source review

Keep Skytop's MIT Python host. Use iCode Dive as the primary design reference for guarded input and Open Skydive for interruptible sampling. No iCode Dive or Open Skydive code, assets, models or binaries imported. The existing Python implementation already separates validation, Windows IO and transport. A fork adds Electron packaging and native dependencies before we can validate the Windows boundary.

## Evidence from source (static review)

* [iCode Dive](https://github.com/icodehq/icode-dive/tree/370f99f342995cc50abf11ce7decdca0b09e96bb). sidecar/internal/desktop/windows/bridge_windows.go uses a screen DC, BitBlt and GetDIBits over window bounds. Occluding pixels can enter that path. sidecar/internal/tools/actions.go checks observation state and cancellation, validates normalized 0–1000 coordinates and observes again after settling. Keep Skytop coordinates in source pixels, capture only the selected window and recheck immediately before input. sidecar/go.mod lists no external requirements. desktop/package.json uses React and React DOM with Electron and electron-builder tooling.
* [Open Skydive](https://github.com/Valen-Team/open-skydive/tree/ea9e2edd6ecb63287889e9596624d4dd3fa5ae0c). desktop/capture.mjs requests screen thumbnails, matches display ID and computes panel masking. desktop/duplex.mjs checks abort, demand and focus again before delivering a frame. Adopt stale-result rejection and one in-flight request. Avoid display-wide sharing. package.json includes koffi, sherpa-onnx-node and ws. Native speech binaries and model rights would need separate review.

Both root LICENSE files contain Apache 2.0. Future source imports require preserving applicable notices, marking modifications, supplying the license and carrying applicable NOTICE material. Do not relabel upstream code as MIT. No upstream release artifacts trusted or executed. Transitive licenses, binary provenance, signatures and runtime behavior remain unverified.

## Trust boundaries

Treat pixels and model text as untrusted. Bind consent to a window and endpoint. Separate observation from permission to act. Reject stale geometry, focus, input takeover and expired proposals. Stop invalidates generations. Never infer successful task completion from a pixel change. Keep Windows tests and installer review as release gates.

## Revised decision after Freefall review

Choose **Freefall** as the primary architectural foundation for the agent and future Windows backend. Keep the Skytop UI, transport adapters and narrow approval boundary during migration. This supersedes the earlier two-project ranking. This is a source assessment, without head-to-head runtime data. The linked X post could not be retrieved and supplied no evidence for this decision.

| Criterion | Freefall | iCode Dive | Open Skydive |
| --- | --- | --- | --- |
| Windows fit | Rust WGC, UI Automation, hooks and separate Python brain. Headless Drive blocked | Go GDI bridge and observation-bound tools are useful for simple guarded steps | Electron screen thumbnails and explicit primary-display targeting in the audited path |
| Responsiveness | Incremental parsing, concurrent assessments, live voice and activity-paced frames | AudioWorklet capture in desktop/src/renderer/voice/voiceController.ts and settle plus reobserve in tools | desktop/duplex.mjs cancels previews and src/session.mjs handles takeover and review |
| Integration cost | Python timing and planning components fit this host. Rust client needs consent UI and IPC review | Go and Electron introduce two new runtimes | Electron and native speech dependencies need separate deployment review |
| Reuse | MIT with full notice | Apache 2.0 reference | Apache 2.0 reference |

### Freefall source trace

Reviewed [e927745](https://github.com/walidboulanouar/freefall/tree/e92774592e0f7502c630040acdf3fe2df6da1872). Paths below are relative to that tree.

* **Planning.** src/freefall/brain/loop.py feeds a parser with stream chunks, launches assessment tasks, queues commands and awaits verdicts in dispatch order. Repeated actions can be denied and a watch task can replan. Parallelize read-only work first. No partial command should acquire Skytop input authority.
* **Two model roles.** src/freefall/decide/structured.py validates question names, options and score ranges. The loop bounds decision calls at eight seconds. src/freefall/audio/voice.py batches addressedness and intent completeness for partial speech with a five-second decision timeout. Distinct roles do not guarantee separate weights or a latency win. A fast decision is advisory only. Keep permission deterministic and avoid speculative edits on partial speech.
* **Duplex.** src/freefall/live/agent.py manages a bounded 500-item audio queue, tool cancellation and activity-dependent, change-gated screenshots. live/openai.py resamples PCM to 24 kHz and requests server VAD interruption over a persistent socket. These are separate from the partial/final STT pipeline. Headless Windows support for every voice path was not established. Measure queue age and actual audible stop separately.
* **Windows.** clients/windows/src/lib.rs builds real or fake backends. win/capture.rs keeps Direct3D frame pools and Windows Graphics Capture sessions, including targeted capture without a whole-display fallback. Full screen is the default upstream. Prefer explicit window selection. win/ax.rs bounds traversal depth and propagates password ancestry. UIA filtering alone cannot redact pixels. win/input.rs and win/monitor.rs separate synthetic input and user events. Low-level hooks run on their own message loop. Elevated apps can interfere with interruption.
* **Safety.** clients/core/src/session.rs starts without Drive consent and denies confirmations by default. safety.rs checks mode and tracks the kill switch. runner.rs explicitly rejects Drive pending consent and real Windows review. Do not remove that restriction. Require per-edit review in Skytop, target identity, a fresh frame and live stop control even with an upstream backend.
* **Distribution.** clients/windows/packaging/build-msi.ps1 checks a supplied Python archive digest and installs wheels. It does not sign the MSI. pyproject.toml includes a substantially larger dependency set including Pydantic and websockets. No installer, model weights, microphone code or Rust binaries imported. Full dependency and security reviews remain open.

First reuse the isolated session clock, then validate streamed responses under cancellation. Before replacing the sandbox, test WGC and UIA in read-only mode on Windows, with process-bound IPC, private capture, explicit input permission and simulated disconnects. Require measured improvement in time to first usable answer, cancellation latency and correct-target rate before expanding scope.

## Implemented Windows boundaries

* **Observation.** The Notepad path checks process, class, focus ancestry, native style, editor dimensions and selection before exposing an image. Optional native capture uses a per-thread D3D11 device and a per-sample session. Inspect uses only native capture, scoped to a Paint or Calculator client rectangle. Approval covers the exact downscaled snapshot. Treat either mode as sensitive.
* **Planning.** A spawned worker owns HTTP. Watch streams bounded plain text. Ask parses one complete action and optionally requests a second opinion without resending pixels. The UI alone owns the pending edit. A guide retains up to four prior operations in memory for repeat prevention and sends only their kinds on continuation. Every request still requires consent.
* **Input.** The actuator refuses snapshots and top-level window targets. It checks the current frame, editor, pointer, last input and selection. It sends bounded messages to the designated editor. Stop invalidates queued work and cannot retract a message already delivered.
* **Limits.** The provider process is not a security sandbox. UI Automation providers and native graphics calls may block. The process-name filter does not verify publisher identity. Focus and input checks are not atomic with OS delivery. SAPI relies on installed Windows speech services. The signed distribution, independent review and physical device matrix remain open.
