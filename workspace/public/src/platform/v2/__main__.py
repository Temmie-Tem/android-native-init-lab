"""V2 Linux VM research. Only trusted local ARM64-virt inputs, no handset transport."""
import argparse
import json
import os
from pathlib import Path
import sys

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base))
sys.dont_write_bytecode = True
from lab import core, machine, plan
from lab.files import SCOPE, read, require, direct


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, help="dedicated local VM workspace")
    commands = parser.add_subparsers(required=True, dest="action")
    setup = commands.add_parser("setup")
    setup.add_argument("--kernel", required=True, type=Path)
    setup.add_argument("--qemu-root", type=Path, required=True)
    for verb in ("plan", "start", "status", "pause", "cancel", "resume", "verify"):
        command = commands.add_parser(verb)
        if verb != "plan":
            command.add_argument("name")
        if verb in ("plan", "start"):
            command.add_argument("recipe", type=Path)
        if verb in ("start", "resume"):
            command.add_argument("--units", type=int)
    args = parser.parse_args()
    if args.action == "plan":
        return plan.compile_study(read(args.recipe.absolute()))
    if not args.home:
        require(base.parts[-4:] == ("public", "src", "platform", "v2"), "provide --home for standalone use")
        args.home = base.parents[3]/"private/outputs/s22plus-platform-v2"
    home = direct(args.home.absolute())
    if args.action == "setup":
        return dict(SCOPE, assets=machine.install(home, args.kernel, args.qemu_root))
    root = core.directory(home, args.name)
    if args.action == "status":
        return core.status(root)
    if args.action in ("pause", "cancel"):
        return core.control(root, args.action)
    if args.action == "start":
        require(args.units is None or args.units > 0, "positive limit required")
        core.create(home, args.name, read(args.recipe.absolute()))
    return core.drive(home, root, args.action, getattr(args, "units", None))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        answer = cli()
    except Exception as exc:
        answer = dict(SCOPE, state="REFUSED_OR_UNRESOLVED", error=type(exc).__name__)
        if type(exc) is ValueError:
            answer["reason"] = str(exc)[:150]
    print(json.dumps(answer, indent=2, allow_nan=False))
    raise SystemExit(2 if answer.get("state") in {"REFUSED_OR_UNRESOLVED", "STOPPED", "INTERRUPTED"} else 0)
