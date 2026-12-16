from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from tools.package_preview import FILES, MODULES, package


class Preview(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        for name in FILES + tuple(f"skytop/{m}.py" for m in MODULES):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"MZtest")

    def test_allowlist_and_repeatability(self):
        (self.root / "skytop" / "secret.py").write_text("excluded")
        (self.root / ".env").write_text("excluded")
        first = self.root / "a.zip"
        self.assertEqual(package(self.root, first), package(self.root, self.root / "b.zip"))
        with ZipFile(first) as archive:
            self.assertFalse(any("secret" in s or ".env" in s for s in archive.namelist()))
            self.assertIn(b"licenses/Freefall-MIT.txt", archive.read("Skytop-preview/SHA256SUMS"))
        with self.assertRaises(FileExistsError):
            package(self.root, first)

    def test_missing_or_malformed_native_build(self):
        dll = self.root / "skytop" / "skytop_capture.dll"
        dll.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            package(self.root, self.root / "invalid.zip")
        dll.unlink()
        with self.assertRaises(ValueError):
            package(self.root, self.root / "absent.zip")
