# Foundation and source review

Keep Skytop's MIT Python host. Use iCode Dive as the primary design reference for guarded input and Open Skydive for interruptible sampling. No code, assets, models or binaries imported. The existing Python implementation already separates validation, Windows IO and transport. A fork adds Electron packaging and native dependencies before we can validate the Windows boundary.

## Evidence from source (static review)

* [iCode Dive](https://github.com/icodehq/icode-dive/tree/370f99f342995cc50abf11ce7decdca0b09e96bb). sidecar/internal/desktop/windows/bridge_windows.go uses a screen DC, BitBlt and GetDIBits over window bounds. Occluding pixels can enter that path. sidecar/internal/tools/actions.go checks observation state and cancellation, validates normalized 0–1000 coordinates and observes again after settling. Keep Skytop coordinates in source pixels, capture only the selected window and recheck immediately before input. sidecar/go.mod lists no external requirements. desktop/package.json uses React and React DOM with Electron and electron-builder tooling.
* [Open Skydive](https://github.com/Valen-Team/open-skydive/tree/ea9e2edd6ecb63287889e9596624d4dd3fa5ae0c). desktop/capture.mjs requests screen thumbnails, matches display ID and computes panel masking. desktop/duplex.mjs checks abort, demand and focus again before delivering a frame. Adopt stale-result rejection and one in-flight request. Avoid display-wide sharing. package.json includes koffi, sherpa-onnx-node and ws. Native speech binaries and model rights would need separate review.

Both root LICENSE files contain Apache 2.0. Future source imports require preserving applicable notices, marking modifications, supplying the license and carrying applicable NOTICE material. Do not relabel upstream code as MIT. No upstream release artifacts trusted or executed. Transitive licenses, binary provenance, signatures and runtime behavior remain unverified.

## Trust boundaries

Treat pixels and model text as untrusted. Bind consent to a window and endpoint. Separate observation from permission to act. Reject stale geometry, focus, input takeover and expired proposals. Stop invalidates generations. Never infer successful task completion from a pixel change. Keep Windows tests and installer review as release gates.
