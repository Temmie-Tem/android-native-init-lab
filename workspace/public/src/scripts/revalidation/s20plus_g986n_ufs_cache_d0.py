#!/usr/bin/env python3
"""Read fixed RAM-backed stock UFS facts in the foreground S20+ session."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import stat

import consumed_candidate_registry_v1 as registry
import s20plus_g986n_fdt_layout_d0 as io

health = io.health
ROOT = io.ROOT
HERE = Path(__file__).resolve()
PARENT = io.RUNS / "s20plus-g986n-ufs-cache-v2-d0"
SECTION = "## S20+ foreground stock UFS cached fields D0"
GUARDS = (io.RUNS / "s20plus-g986n-routine-actions/active-action.json",
          io.RUNS / "s20plus-g986n-autonomous-research/active-campaign.json",
          ROOT / registry.RESEARCH_PENDING)
FIELDS = ("gear", "man_id", "capabilities")
CAPTURE_LIMIT = 512


def template():
    expected = shlex.quote(health.EXPECTED_ROOT_STDOUT.decode().rstrip("\n"))
    return f"""set -eu
export LC_ALL=C
test "$(/system/bin/getprop ro.product.model)" = SM-G986N
test "$(/system/bin/getprop ro.product.device)" = y2q
test "$(/system/bin/getprop ro.product.name)" = y2qksx
test "$(/system/bin/getprop ro.build.version.incremental)" = G986NKSS8IYC2
test "$(/system/bin/getprop sys.boot_completed)" = 1
test "$(/system/bin/cat /proc/sys/kernel/random/boot_id)" = {io.ZERO_BOOT}
actual=$(
{health.ROOT_READ_SCRIPT})
test "$actual" = {expected}
host=
for i in 0 1 2 3; do
    path=/sys/devices/platform/soc/1d84000.ufshc/host$i/scsi_host/host$i
    if [ -d "$path" ]; then
        test -z "$host"
        test "$(/system/bin/readlink -f "$path")" = "$path"
        host=$path
    fi
done
sample() {{
    if [ ! -e "$1" ]; then printf '%s\n' missing; return; fi
    test -f "$1" && test ! -L "$1" || exit 2
    test "$(/system/bin/readlink -f "$1")" = "$1"
    test "$(/system/bin/stat -f -c %t "$1")" = 62656572
    /system/bin/od -An -v -tx1 -N "$2" "$1"
}}
set -o pipefail
for key in gear man_id capabilities; do
    if [ -z "$host" ]; then printf '%s\n' missing; else sample "$host/$key" 10; fi
done
sample /sys/firmware/devicetree/base/qcom,msm-id 9
if [ -n "$host" ]; then
    lun=${{host%/scsi_host/*}}
    index=${{lun##*/host}}
    sample "$lun/target$index:0:0/$index:0:0:0/model" 18 | /system/bin/tr '\n' ' '; printf '\n'
else
    printf '%s\n' missing
fi
for key in show_hba power_mode; do
    path=/sys/kernel/debug/1d84000.ufshc/$key
    if [ ! -e "$path" ]; then printf '%s\n' missing; continue; fi
    test -n "$host" && test -f "$path" && test ! -L "$path" || exit 2
    test "$(/system/bin/readlink -f "$path")" = "$path"
    test "$(/system/bin/stat -f -c %t "$path")" = 64626720
    if [ "$key" = show_hba ]; then
        /system/bin/head -c 256 "$path" | /system/bin/sed -n '6p'
    else
        /system/bin/head -c 192 "$path" | /system/bin/sed -n '1p'
    fi
done
"""


def decode(output):
    lines = output.split(b"\n")
    if len(lines) != 8 or lines.pop() != b"":
        raise ValueError("invalid field count")
    facts = {}
    for name, line in zip((*FIELDS, "dt_soc", "lu0_model"), lines[:5], strict=True):
        if line.rstrip(b" ") == b"missing":
            facts[name] = None
            continue
        if not re.fullmatch(rb"(?:[ \t]+[0-9a-f]{2}){1,18}[ \t]*", line):
            raise ValueError("invalid od record")
        raw = bytes.fromhex(line.decode())
        if name == "lu0_model":
            if not re.fullmatch(rb"[A-Za-z0-9 ._+/-]{1,16}\n", raw):
                raise ValueError("invalid SCSI product field")
            facts[name] = raw[:-1].decode().strip()
        elif name == "dt_soc":
            if len(raw) != 8 or int.from_bytes(raw[:4], "big") != 356:
                raise ValueError("unexpected SoC record")
            facts[name] = int.from_bytes(raw[4:], "big")
        else:
            length = {"gear": "{1,8}", "man_id": "{4}", "capabilities": "{8}"}[name]
            if not re.fullmatch(("[0-9a-f]" + length + "\n").encode(), raw):
                raise ValueError("invalid cached value")
            facts[name] = int(raw[:-1], 16)
    hci, mode = lines[5:]
    facts["hci_version"] = None
    if hci != b"missing":
        version = re.fullmatch(rb"hba->ufs_version = 0x([0-9a-f]{1,8})", hci)
        if not version:
            raise ValueError("invalid cached HCI version")
        facts["hci_version"] = int(version[1], 16)
    facts["power_mode"] = None
    if mode != b"missing":
        modes = rb"((?:INVALID|FAST|SLOW|FASTAUTO|SLOWAUTO) MODE)"
        number_pair = rb"\[([0-9]{1,3}),([0-9]{1,3})\]"
        pattern = (rb"UFS current power mode \[RX, TX\]:gear=" + number_pair + rb", lane=" + number_pair
                   + rb", pwr=\[" + modes + b"," + modes + rb"\], rate = ([AB])")
        match = re.fullmatch(pattern, mode)
        if not match:
            raise ValueError("invalid cached power mode")
        facts["power_mode"] = dict(zip(("gear_rx", "gear_tx", "lanes_rx", "lanes_tx", "mode_rx", "mode_tx", "rate"),
                                       [int(x) for x in match.groups()[:4]] + [x.decode() for x in match.groups()[4:]],
                                       strict=True))
    return facts


def identity():
    section, transport = [], []
    contract = io.checked(io.TARGET_CONTRACT).decode()
    for heading, dest in ((SECTION, section), (io.HEADING, transport)):
        marker = heading + "\n"
        if contract.count(marker) != 1:
            raise ValueError("invalid scope")
        dest.append(io.sha((marker + contract.split(marker)[1].split("\n## ", 1)[0]).encode()))
    rules = io.checked(ROOT / "AGENTS.md")
    details = io.sha(io.checked(ROOT / "docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md"))
    if re.findall(rb"The incorporated details have SHA-256:\n`([0-9a-f]{64})`", rules) != [details.encode()]:
        raise ValueError("common contract mismatch")
    return dict(owner=io.sha(io.checked(HERE)), transport=io.sha(io.checked(io.SCRIPT)), registry=io.sha(
        io.checked(Path(registry.__file__).resolve())), health=io.sha(io.checked(io.health_path)),
        inventory=health.INVENTORY_HELPER_SHA256, section=section[0], transport_section=transport[0],
        common=io.sha(rules), details=details, tiers=io.sha(io.checked(ROOT / "docs/operations/DEVICE_ACTION_RISK_TIERS.md")),
        remote=io.sha(template().encode()))


def admit(subject):
    if ROOT != io.CANONICAL or subject != identity() or PARENT.resolve(strict=True) != PARENT:
        raise ValueError("changed observation")
    st = PARENT.stat()
    if not stat.S_ISDIR(st.st_mode) or stat.S_IMODE(st.st_mode) != 0o700 or st.st_uid != os.geteuid():
        raise ValueError("invalid evidence root")
    p = PARENT / "activation.json"
    if (stat.S_IMODE(p.stat().st_mode) != 0o400 or p.stat().st_uid != os.geteuid()
            or io.checked(p) != health._json_bytes(dict(subject=subject, review="PASS_GO"))):
        raise ValueError("review does not bind observation")
    registry.require_no_f1_owner(ROOT)
    if any(os.path.lexists(p) for p in GUARDS):
        raise ValueError("pending owner")


def collect(subject, owner, counts):
    tool = health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB))

    def run(kind, args, seconds, limit):
        admit(subject)
        if health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB)) != tool:
            raise ValueError("changed adb")
        counts.append(kind)
        cmd = [tool["path"], *args]
        if kind == "root":
            reason, rc, out, err = io.root_capture(cmd, seconds, limit)
            io.save_root_receipt(owner, reason, rc, out, err)
            if reason != "completed":
                raise ValueError("root capture " + reason)
            return rc, out, err
        return health.base.bounded_command(cmd, seconds, limit)

    def inventory():
        return health.parse_inventory(health._decode_inventory(run("inventory", ["devices", "-l"], 10, 32768), "inventory"))

    rows = inventory()
    selected = health.select_exact_target(rows)
    serial = selected["serial"]
    port = health._parse_devpath(run("devpath", ["-s", serial, "get-devpath"], 10, 32768))
    health._validate_devpath_binding(selected, port)

    def snapshot():
        return health.parse_public_snapshot(run("snapshot", ["-s", serial, "exec-out", "sh", "-c",
                                                              health.PUBLIC_SHELL_ARGUMENT], 20, 8192))

    pre = snapshot()
    health._validate_snapshot_binding(pre, selected)
    boot = pre["boot_id"]
    if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot) or template().count(io.ZERO_BOOT) != 1:
        raise ValueError("invalid boot")
    root = shlex.quote(template().replace(io.ZERO_BOOT, boot))
    raw = run("root", ["-s", serial, "shell", "su", "-c", root], 25, CAPTURE_LIMIT)
    facts = decode(health._successful_stdout(raw, label="root", maximum=CAPTURE_LIMIT))
    if snapshot() != pre:
        raise ValueError("boot changed")
    final = inventory()
    last = health.select_exact_target(final)
    health._validate_devpath_binding(last, port)
    if last["serial"] != serial or health.base.sanitized_inventory(final) != health.base.sanitized_inventory(rows):
        raise ValueError("selection changed")
    admit(subject)
    return dict(facts=facts, subject=subject, boot_id_sha256=io.sha(boot.encode()),
                serial_sha256=io.sha(serial.encode()), topology_sha256=io.sha(port.encode()),
                **io.command_counts(counts))


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--review-input", action="store_true")
    modes.add_argument("--connected", action="store_true")
    args = parser.parse_args()
    subject = identity()
    if args.review_input:
        print(json.dumps(subject, sort_keys=True))
        return 0
    with registry.target_session_lease(ROOT, research_read_only=True):
        admit(subject)
        path = PARENT / ("d0-" + secrets.token_hex(12))
        path.mkdir(mode=0o700)
        health._fsync_directory(PARENT)
        fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
        with health.EvidenceOwner(path, fd, health._directory_identity(os.fstat(fd))) as owner:
            counts = []
            try:
                result = collect(subject, owner, counts)
            except Exception as exc:
                owner.publish_json("failure.json", dict(reason=type(exc).__name__, commands=counts, **io.command_counts(counts)))
                print("READ_CLOSED", path)
                return 1
            owner.publish_json("result.json", result)
            print(result["facts"], path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
