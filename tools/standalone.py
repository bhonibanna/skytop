"""Assemble a private Windows CPython runtime from the clean CI toolchain."""
from pathlib import Path
import shutil
import subprocess
import sys
from package_preview import contents


def stage(root, output):
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise RuntimeError("Build on x64 Windows with CPython 3.12")
    output.mkdir()
    runtime = output / "runtime"
    runtime.mkdir()
    home = Path(sys.base_prefix)
    for name in ("python.exe", "pythonw.exe", "python312.dll", "python3.dll",
                 "vcruntime140.dll", "LICENSE.txt"):
        shutil.copy2(home / name, runtime)
    if (home / "vcruntime140_1.dll").exists():
        shutil.copy2(home / "vcruntime140_1.dll", runtime)
    for name in ("Lib", "DLLs", "tcl"):
        shutil.copytree(home / name, runtime / name, ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", "*.pdb", "site-packages", "test", "tests",
            "idlelib", "ensurepip", "venv", "tkinter.test", "turtledemo"))
    packages = runtime / "Lib" / "site-packages"
    subprocess.run([sys.executable, "-I", "-m", "pip", "--isolated", "install",
                    "--no-index", "--only-binary=:all:", "--require-hashes",
                    "--no-compile", "--find-links", str(root / "wheels"),
                    "--target", str(packages), "-r", str(root / "windows.lock")], check=True)
    # No builder paths, current directory or user packages in module resolution.
    (runtime / "python312._pth").write_text(
        ".\nLib\nDLLs\nLib/site-packages\nLib/site-packages/win32\n"
        "Lib/site-packages/win32/lib\nLib/site-packages/Pythonwin\nimport site\n",
        encoding="ascii")
    for name, data in contents(root).items():
        if name in ("SHA256SUMS", "tools/install.ps1"):
            continue
        target = (packages if name.startswith("skytop/") else output) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    shutil.copy2(root / "windows.cdx.json", output)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    stage(root, root / "standalone")
