# Runtime inventory

Skytop retains LICENSE (MIT). No upstream application code is bundled.
Windows development uses CPython 3.12 with Tcl/Tk, Pillow (HPND), pywin32 (PSF-style license) and initially PyAutoGUI (BSD). Windows speech components are OS services. Model weights and services are supplied separately by the operator.

Run python -m pip check after installing requirements.txt. CI checks Windows imports without opening a desktop session. Before packaging, collect the exact wheels, hashes, bundled native library notices and licenses from the resolved environment. This inventory alone is insufficient for binary redistribution.
