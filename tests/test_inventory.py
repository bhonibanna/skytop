import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile
from tools.inventory import inspect_wheels


class Inventory(unittest.TestCase):
    def test_identity_and_digest(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        with self.assertRaises(ValueError):
            inspect_wheels(folder)
        wheel = folder / "a.whl"
        with zipfile.ZipFile(wheel, "w") as z:
            z.writestr("test.dist-info/METADATA", "Name: Demo_Pkg\nVersion: 1.0\n")
        entry, = inspect_wheels(folder)["components"]
        self.assertEqual(entry["purl"], "pkg:pypi/demo-pkg@1.0")
        self.assertEqual(entry["hashes"][0]["content"], hashlib.sha256(wheel.read_bytes()).hexdigest())
        (folder / "dup.whl").write_bytes(wheel.read_bytes())
        with self.assertRaises(ValueError):
            inspect_wheels(folder)

    def test_windows_lock_matches_development_versions(self):
        root = Path(__file__).resolve().parents[1]
        required = {line.split(";")[0].lower() for line in
                    (root / "requirements.txt").read_text().splitlines() if line}
        pins = (root / "windows.lock").read_text().splitlines()
        self.assertEqual({line.split()[0] for line in pins}, required)
        for line in pins:
            self.assertRegex(line, r"^[a-z0-9.-]+==[0-9.]+ --hash=sha256:[0-9a-f]{64}$")
