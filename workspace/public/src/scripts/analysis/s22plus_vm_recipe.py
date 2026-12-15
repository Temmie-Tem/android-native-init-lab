"""Compile selected study arms into fresh ARM64 VM fixtures. No BOOT package or launch."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

SRC = Path(__file__).resolve().parents[2]
SESSION = SRC / "mainline/s22plus_wdt_h0/session"
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"scripts/host_tools"),
                str(SRC/"scripts/analysis"), str(SESSION),
                str(SRC.parents[1]/"private/outputs/s22plus-mainline-loader-h0-20261028-1/python-deps")]
from s22plus_platform import archive, studies
from s22plus_platform.archive import need, read, digest, read_bytes, identity
from mainline.s22plus_wdt_h0.session import build
from s22plus_native_records_v3 import publish

FIXTURES = archive.HERE / "vm-comparators.json"
OUT = archive.cycle.ROOT / "workspace/private/outputs/s22plus-platform-vm-h0"
SCOPE = dict(authority=False, device_actions=0, vm_only=True, launched=False)


def options(spec):
    need(spec.get("idle_mode") == "deep" and spec.get("performance") == "current", "unsupported carrier")
    cpu, panel = spec.get("cpu"), spec.get("panel_power")
    need((cpu is None) != (panel is None), "select one VM workload")
    if panel is not None:
        need(panel in archive.owner.PANEL_POWER, "unknown panel")
    else:
        need(cpu in build.CPU_TESTS, "missing CPU workload")
    seconds = build.LONG.get(cpu)
    need(seconds == archive.sustain.DURATIONS.get(cpu) and
         spec["panel_window"] == (seconds+32 if seconds else 82), "guest and decoder disagree")
    return dict(idle_mode="deep", performance="current", cpu=cpu, panel_power=panel)


def inputs(recipe, study, arms):
    plan = studies.compile_plan(recipe)
    items = [p for p in plan if p["id"] == study]
    need(len(items) == 1 and "when" not in items[0], "use an unconditional study")
    groups = items[0]["combinations"]
    selected = arms or list(groups)
    need(len(set(selected)) == len(selected) and set(selected) <= groups.keys(), "unknown or repeated arm")
    guests = archive.reference()["guests"]
    fixtures = read(FIXTURES)
    result = []
    for arm in selected:
        keys = groups[arm]
        need(len(keys) == 1 and keys[0] in fixtures, "ambiguous or missing reference")
        key = keys[0]
        spec = guests[key]
        result.append(dict(arm=arm, composition=key, builder=options(spec), expected=fixtures[key]))
    return result


def inspect(folder):
    """Measure the actual VM members, including the synthetic panel response."""
    info = read(folder / "build.json")
    need(info["target"] == archive.TARGET and info["vm"] is True and info["sealed"] is False
         and info["device_actions"] == 0 and not info.get("authority"), "not an offline guest")
    ram = read_bytes(folder / "init.cpio.gz", maximum=archive.LIMIT)
    need(digest(ram) == info["initramfs"], "archive changed")
    rows, _ = archive.decode.initramfs_entries(ram)
    members = {r["name"]: digest(r["data"]) for r in rows}
    need(len(members) == len(rows) and {"disk.ko", "station-fixture", "model-panel-result"} <= members.keys()
         and not {"g0q_ml030.ko", "identity/client.key", build.PANEL_MODULE}.intersection(members)
         and not archive.decode.block_nodes(rows), "mixed VM and board")
    for name in ("init", "transport"):
        need(members[name] == digest(read_bytes(folder / name, maximum=archive.LIMIT)) and
             "ARM aarch64" in subprocess.check_output(["file", "-b", folder / name], text=True, timeout=15),
             "not the expected ARM64 object")
    need(all(members[k] == v for k, v in info["components"].items()), "component mismatch")
    # Keys, certificates and instance binding are fresh. Never compare secret values or expose them.
    volatile = {"wifi.key", "identity/server.key", "identity/client.crt", "identity/server.crt", "identity/binding"}
    stable = sorted((r["name"], r["mode"], r["rdev"], members[r["name"]]) for r in rows
                    if r["name"] not in volatile)
    return dict(stable_members=identity(stable), init=members["init"], transport=members["transport"],
                panel=members["model-panel-result"], kernel=info["kernel"], dtb=info["board_dtb"],
                options={k: info[k] for k in archive.OPTIONS if k in info})


def generate(label, recipe, study, arms):
    import re
    need(__debug__ and re.fullmatch("[a-z][a-z0-9-]{0,47}", label), "new canonical VM label required")
    jobs = inputs(recipe, study, arms)
    folder = OUT / label
    need(folder.resolve() == folder, "indirect output")
    folder.mkdir(mode=0o700, parents=True)
    publish(folder / "inputs.json", dict(SCOPE, jobs=jobs, recipe=identity(recipe), study=study))
    results = []
    for i, job in enumerate(jobs):
        path = folder / f"vm-{i+1}"
        build.build(path, vm=True, **job["builder"])
        actual = inspect(path)
        spec = archive.reference()["guests"][job["composition"]]
        different = sorted(k for k in set(actual) | set(job["expected"]) if actual.get(k) != job["expected"].get(k))
        need(actual["options"] == {k: v for k, v in spec.items() if k != "family"}, "compiler options drift")
        report = dict(arm=job["arm"], actual=actual, different=different, reproduced=not different)
        publish(folder / f"comparison-{i+1}.json", report)
        results.append(report)
    return dict(SCOPE, results=results, reproduced=all(r["reproduced"] for r in results))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("study")
    parser.add_argument("--recipe", type=Path, default=studies.DEFAULT)
    parser.add_argument("--arm", action="append")
    args = parser.parse_args()
    result = generate(args.label, read(args.recipe.absolute()), args.study, args.arm)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["reproduced"] else 2)
