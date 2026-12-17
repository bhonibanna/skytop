# Runtime inventory

Skytop retains LICENSE (MIT). The Freefall timing module is listed below.
Windows development uses CPython 3.12 with Tcl/Tk, Pillow (HPND) and pywin32 (PSF-style license). Windows speech components are OS services. Model weights and services are supplied separately by the operator.

Run python -m pip check after installing requirements.txt. CI checks Windows imports without opening a desktop session. Before packaging, collect the exact wheels, hashes, bundled native library notices and licenses from the resolved environment. This inventory alone is insufficient for binary redistribution.

## Freefall

skytop/freefall_clock.py is copied from [src/freefall/clock.py at e927745](https://github.com/walidboulanouar/freefall/blob/e92774592e0f7502c630040acdf3fe2df6da1872/src/freefall/clock.py). Copyright (c) 2026 Freefall contributors. See [full MIT notice](licenses/Freefall-MIT.txt). Include that notice in all distributions containing the clock. No Freefall runtime dependencies added.

Windows UI Automation uses comtypes 1.4.11 (MIT). Include its wheel license in packaged distributions. UIAutomationCore.dll comes from Windows and is not bundled.

The Windows job downloads binary wheels and generates windows.cdx.json before offline installation. This CycloneDX inventory covers Python wheels only. Run `python tools/inventory.py wheels windows.cdx.json` to inspect the resolved wheel hashes. Compare hashes to trusted package metadata before updating a lock. Native system components and bundled third-party code still require review.

## Standalone runtime

The standalone package carries the CPython license in runtime/LICENSE.txt. Tcl and Tk notices ship in runtime/tcl, and dependency metadata and wheel licenses are under runtime/Lib/site-packages. The exact wheel inventory is windows.cdx.json. The separate Freefall notice is in licenses. The Windows compiler and Inno Setup are build tools. Confirm native runtime redistribution rights, bundled notices and the complete SBOM before production distribution.

## Standalone local command recognition (0.1.9)

SkytopASR is built with [whisper.cpp](https://github.com/ggml-org/whisper.cpp/tree/4979e04f5dcaccb36057e059bbaed8a2f5288315) v1.8.2, MIT, copyright the ggml authors. The installer includes its LICENSE as whisper-cpp-LICENSE.txt. The quantized [Whisper tiny.en q5_1 weights](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-tiny.en-q5_1.bin) ship as speech.bin with the OpenAI MIT notice in Whisper-MIT.txt. See tools/prepare-speech.ps1 for exact revision and SHA-256.

The optional Hindi listener uses multilingual [Whisper tiny q5_1](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-tiny-q5_1.bin) as speech-hi.bin under the same Whisper MIT notice.
