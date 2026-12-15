"""Run one finite S22+ evidence study. No handset, scheduling, grant or lease operations."""
import argparse
import json
import os
from pathlib import Path
import sys

src = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(src / "scripts" / name) for name in ("analysis", "host_tools", "revalidation")] + [
    str(src), str(src.parents[1] / "private/outputs/s22plus-mainline-loader-h0-20261028-1/python-deps")]
sys.dont_write_bytecode = True
from s22plus_platform import archive, campaign, integration, studies


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="action")
    for verb in ("start", "resume", "stop", "status", "verify", "compile", "handoff"):
        cmd = sub.add_parser(verb)
        if verb == "handoff":
            cmd.add_argument("--worker", action="store_true", help="read worker and prior close status only")
            cmd.add_argument("--exposed", nargs="*", help="current client method names for schema comparison")
        if verb not in ("compile", "handoff"):
            cmd.add_argument("name")
        if verb in ("start", "compile"):
            cmd.add_argument("--recipe", type=Path, default=studies.DEFAULT)
        if verb in ("start", "resume"):
            cmd.add_argument("--units", type=int)
    args = parser.parse_args()
    if args.action == "handoff":
        return integration.handoff(args.exposed, args.worker)
    if args.action in ("compile", "start"):
        source = archive.read(args.recipe.absolute())
        if args.action == "compile":
            return dict(campaign.SCOPE, plan=studies.compile_plan(source))
        archive.need(args.units is None or args.units > 0, "positive limit")
        campaign.create(args.name, source)
    if args.action == "status":
        return campaign.status(args.name)
    if args.action == "stop":
        return campaign.stop(args.name)
    return campaign.drive(args.name, args.action, getattr(args, "units", None))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(json.dumps(cli(), indent=2, allow_nan=False))
    except Exception as error:
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        location = next((f for f in reversed(frames) if Path(f.filename).parent == Path(__file__).parent), frames[-1])
        print(json.dumps(dict(campaign.SCOPE, state="UNRESOLVED", error=type(error).__name__,
                              location=f"{Path(location.filename).name}:{location.lineno}")))
        raise SystemExit(2)
