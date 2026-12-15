"""Emit a minimal CycloneDX component inventory from the resolved Windows wheels."""
import email
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile


def inspect_wheels(directory):
    components = []
    names = set()
    for path in sorted(directory.glob("*.whl")):
        with zipfile.ZipFile(path) as wheel:
            metadata, = [name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")]
            info = email.message_from_bytes(wheel.read(metadata))
        name = re.sub("[-_.]+", "-", info["Name"]).lower()
        version = info["Version"]
        if name in names or not re.fullmatch("[a-z0-9.-]+", name) or not re.fullmatch("[0-9.]+", version):
            raise ValueError("Unexpected or duplicate component")
        names.add(name)
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        components.append({"type": "library", "name": name, "version": version,
                           "purl": f"pkg:pypi/{name}@{version}",
                           "hashes": [{"alg": "SHA-256", "content": digest}]})
    if not components:
        raise ValueError("No wheels")
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "components": components}


if __name__ == "__main__":
    inventory = inspect_wheels(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    for item in inventory["components"]:
        print(f"{item['name']}=={item['version']} --hash=sha256:{item['hashes'][0]['content']}")
