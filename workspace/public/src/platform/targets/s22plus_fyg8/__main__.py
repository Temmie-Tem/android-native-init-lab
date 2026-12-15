"""Offline FYG8 study CLI. Deliberately no device-action command."""
from pathlib import Path
import argparse
import json
import os
import sys

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parents[1]/"v2")]
import study
import virt
from lab.files import label


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("vm", "stage", "verify", "report"):
        cmd = actions.add_parser(name)
        cmd.add_argument("name", type=label)
        if name == "stage":
            cmd.add_argument("--vm", required=True, type=label)
    args = parser.parse_args()
    if args.action == "vm":
        result = virt.run(study.HOME, study.VM/args.name)
    elif args.action == "stage":
        result = study.stage(args.name, args.vm)
    elif args.action == "verify":
        result = study.verify(args.name)
    else:
        result = study.short_report(args.name)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
