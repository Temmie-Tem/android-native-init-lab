"""Read-only inventory of the frozen V1 snapshot and its five shared successors."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
ARCHIVE = HERE.relative_to(ROOT) / "originals"


def differences(root, files):
    for name, sha in files.items():
        path = root / name
        if (not path.is_relative_to(root) or path.resolve() != path or not path.is_file()
                or hashlib.sha256(path.read_bytes()).hexdigest() != sha):
            yield name


def inventory(record, shared):
    files = record["files"]
    if (record["schema"] != "s22plus-legacy-baseline-1" or len(files) != 105
            or len(shared) != 5 or not shared.keys() <= files.keys()
            or len({Path(name).name for name in shared}) != len(shared)):
        raise ValueError("invalid V1 baseline or shared file list")
    # Never substitute a successor digest for the original digest.
    originals = dict(files)
    for name in shared:
        saved = ARCHIVE / (Path(name).name + ".original")
        originals[str(saved)] = originals.pop(name)
    return originals


def main():
    record = json.loads((HERE / "baseline.json").read_text())
    shared = json.loads((HERE / "shared-v183.json").read_text())
    originals = inventory(record, shared)
    changed = list(differences(ROOT, originals))
    current = list(differences(ROOT, shared))
    print(json.dumps(dict(commit=record["commit"], files=len(originals), archived=len(shared),
                          changed=changed, shared_changed=current)))
    return int(bool(changed or current))


if __name__ == "__main__":
    raise SystemExit(main())
