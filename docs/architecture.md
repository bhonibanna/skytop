# Architecture decision — 2026-12-16

Public references:
- https://openai.com/index/meet-skydive/
- https://deploymentsafety.openai.com/gpt-6-1-terra/skydive
- https://github.com/icodehq/icode-dive (README blob c67b9903aeb2933a9aa130c15704868a16057062; LICENSE blob 9302460385633839043c60c973c311c7f8b7cf0c)
- https://github.com/Valen-Team/open-skydive (README blob d62c34fb36fc7ad408c6b23b76c2f4411cf8a1fd; LICENSE blob 261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64)

Both upstream LICENSE files are Apache-2.0. README-level assessment: iCode Dive has Go sidecar, active-window capture, DPI mapping, review policy, local Whisper and evaluation harness. Valen has Electron, OCR, Sherpa-ONNX, grounding, review and pointer takeover; Windows installation/control is explicitly untested. iCode is preferred architectural reference. Neither full source nor dependency license tree has been audited, so no upstream source is copied. If vendoring later, pin commits, preserve notices, identify modifications, audit dependencies and consult license terms.

Prototype decision: independent Python/Tk runtime for a small reviewable Windows-first vertical slice, not an upstream fork. Separation: desktop capture -> compatible vision endpoint -> strict action schema -> one-shot approval -> target/screenshot revalidation -> Windows input. Stop invalidates generation. Screen and key are not written to disk by Skytop. Endpoint operators may retain data; Windows voice typing has separate privacy settings. Screen prompts are untrusted; model refusal guidance is NOT a robust security boundary. User review is mandatory for every action; no autonomous loop. Screenshot comparison is deliberately conservative and can reject animated windows. Capture can include overlapping windows. No shell execution or keyboard shortcuts exposed.

Future: native Windows Graphics Capture + UI Automation, target highlighting, robust focus ownership, process isolation and cancellable transport, local ASR and streaming TTS with barge-in, native Anthropic/Gemini adapters, continuous video, evaluation fixtures, signed installers. No parity claim.
