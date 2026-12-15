"""Detect edits to V1 in place. This check never writes files or changes device policy."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]


def differences(root, files):
    for name, sha in files.items():
        path = root / name
        if (not path.is_relative_to(root) or path.resolve() != path or not path.is_file()
                or hashlib.sha256(path.read_bytes()).hexdigest() != sha):
            yield name


def main():
    record = json.loads((HERE / "baseline.json").read_text())
    if record["schema"] != "s22plus-legacy-baseline-1" or not record["files"]:
        raise ValueError("invalid V1 baseline")
    changed = list(differences(ROOT, record["files"]))
    print(json.dumps(dict(commit=record["commit"], files=len(record["files"]), changed=changed)))
    return int(bool(changed))


if __name__ == "__main__":
    raise SystemExit(main())
