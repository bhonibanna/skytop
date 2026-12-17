"""Create an unsigned local test kit from an explicit source allowlist."""
import hashlib
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


FILES = (
    "LICENSE", "THIRD_PARTY.md", "README.md", "windows.lock",
    "licenses/Freefall-MIT.txt", "tools/install.ps1", "docs/windows-test.md",
    "skytop/skytop_capture.dll", "skytop/skytop_vision.dll",
)
MODULES = (
    "__init__", "access", "accessibility", "assistant", "handsfree", "app", "calculator", "companion", "command_voice", "conversation", "core", "desktop",
    "diagnostics", "freefall_clock", "free_cloud", "duplex", "live", "live_socket", "local_actions", "guide", "inspect_window", "model",
    "shell", "point", "review", "transport", "voice", "watch", "workflow", "wgc",
)


def contents(root):
    files = {}
    for name in FILES + tuple(f"skytop/{m}.py" for m in MODULES):
        path = root / name
        if (not path.is_file() or path.resolve() != root.resolve() / name
                or path.stat().st_size > 20_000_000):
            raise ValueError(f"Missing or unexpected build input {name}")
        files[name] = path.read_bytes()
    if any(not data.startswith(b"MZ") for name, data in files.items() if name.endswith(".dll")):
        raise ValueError("Build the Windows capture DLL first")
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n"
        for name, data in sorted(files.items())).encode("ascii")
    return files


def package(root, destination):
    files = contents(root)
    with ZipFile(destination, mode="x") as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo("Skytop-preview/" + name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with destination.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


if __name__ == "__main__":
    output = Path(sys.argv[1])
    print("UNSIGNED PREVIEW", package(Path(__file__).resolve().parents[1], output), output.name)
