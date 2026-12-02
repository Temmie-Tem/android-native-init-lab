#!/usr/bin/env python3
"""One separately approved diagnostic BOOT comparison; the original owner stays consumed."""
import json
import os
from pathlib import Path
import re
import shlex
import types

import s20plus_g986n_fdt_layout_d0 as io

SCRIPT = Path(__file__).resolve()
PRIOR = SCRIPT.with_name("s20plus_g986n_route_incident_boot_d0.py")
PRIOR_SHA = "efeb14ff517c2c15cc05f3ce9b4af2a5fc9c0a9859d45ef2a5e101d30d05faa9"
# Reuse immutable admission, ticket, lease, publication and replay checks;
# give this profile its own namespace, scope, store and activation.
owner = types.ModuleType("_s20_boot_compare_staged_owner")
owner.__file__ = str(PRIOR)
exec(compile(io.checked(PRIOR, PRIOR_SHA), str(PRIOR), "exec"), vars(owner))
old_store = owner.STORE
owner.HISTORY = {**owner.HISTORY,
    old_store/"read-intent.json": "767133037879a5a264fadf88e7325d84800bc8f272874b8adb161ab78d96689e",
    old_store/"capture.json": "908b4e413d9447c3055ea80a7af18cf3a9f885246a2124e96829173feb59fd91",
}
owner.SCRIPT = SCRIPT
owner.SECTION = "## S20+ staged current BOOT comparison after the December 3 fd check"
owner.STORE = io.RUNS/"s20plus-g986n-route-incident-boot-staged-d0"
owner.PREFIX = "S20PLUS-G986N-BOOT-STAGED-D0:"
health = io.health

IDENTITY_STEPS = ("link", "node", "device-number", "sysfs-device", "geometry", "partition-name")
STAGES = (
    "target", "boot-before", "root-health",
    *("before-open/"+k for k in IDENTITY_STEPS),
    "open-boot", "held-type", "held-device-number",
    *("before-hash/"+k for k in IDENTITY_STEPS),
    "hash", "close-fd",
    *("after-hash/"+k for k in IDENTITY_STEPS),
    "boot-after", "digest-format", "compare",
)


def mark(stage):
    return f"echo S{STAGES.index(stage):02d}"


def identity_steps(phase):
    checks = (
        'test -L "$link"\ntest "$(/system/bin/readlink -f "$link")" = "$node"',
        'test -b "$node"\ntest ! -L "$node"',
        """test "$(/system/bin/stat -c '%t:%T' "$node")" = 103:7""",
        'test -L "$sys"\ntest "$(/system/bin/cat "$sys/dev")" = 259:7',
        'test "$(/system/bin/cat "$sys/partition")" = 23\ntest "$(/system/bin/cat "$sys/size")" = 131072',
        '\n'.join('/system/bin/grep -qx '+s+' "$sys/uevent"'
                  for s in ("PARTNAME=boot", "DEVNAME=sda23", "DEVTYPE=partition")),
    )
    return "\n".join(mark(phase+"/"+key)+"\n"+check for key,check in zip(IDENTITY_STEPS,checks,strict=True))


def template():
    expected = shlex.quote(health.EXPECTED_ROOT_STDOUT.decode().rstrip("\n"))
    return f"""set -eu
export LC_ALL=C
{mark("target")}
test "$(/system/bin/getprop ro.product.model)" = SM-G986N
test "$(/system/bin/getprop ro.product.device)" = y2q
test "$(/system/bin/getprop ro.product.name)" = y2qksx
test "$(/system/bin/getprop ro.build.version.incremental)" = G986NKSS8IYC2
test "$(/system/bin/getprop sys.boot_completed)" = 1
same_boot() {{ test "$(/system/bin/cat /proc/sys/kernel/random/boot_id)" = {io.ZERO_BOOT}; }}
{mark("boot-before")}
same_boot
{mark("root-health")}
actual=$(
{health.ROOT_READ_SCRIPT})
test "$actual" = {expected}
link=/dev/block/bootdevice/by-name/boot
node=/dev/block/sda23
sys=/sys/dev/block/259:7
{identity_steps("before-open")}
{mark("open-boot")}
exec 3<"$node"
{mark("held-type")}
test -b /proc/self/fd/3
{mark("held-device-number")}
test "$(/system/bin/stat -Lc '%t:%T' /proc/self/fd/0 <&3)" = 103:7
{identity_steps("before-hash")}
{mark("hash")}
line=$(/system/bin/sha256sum <&3)
{mark("close-fd")}
exec 3<&-
{identity_steps("after-hash")}
{mark("boot-after")}
same_boot
{mark("digest-format")}
set -- $line
test "$#" = 2
test "$2" = -
case "$1" in *[!0-9a-f]*|'') exit 4;; esac
test "${{#1}}" -eq 64
{mark("compare")}
if [ "$1" = {owner.EXPECTED} ]; then echo BOOT_MATCH; else echo BOOT_DIFFERENT; fi
"""


def decode(reason, rc, out, err):
    """Retain only complete, in-order stage markers and an independently valid verdict."""
    remaining = out
    count = 0
    for i in range(len(STAGES)):
        marker = f"S{i:02d}\n".encode()
        if not remaining.startswith(marker):
            break
        remaining = remaining[len(marker):]
        count += 1
    verdict = None
    if count==len(STAGES) and reason=="completed" and type(rc) is int and rc==0 and not err:
        verdict = {b"BOOT_MATCH\n":True,b"BOOT_DIFFERENT\n":False}.get(remaining)
    return dict(last_device_stage_entered=STAGES[count-1] if count else None,
                markers=count, current_boot_match=verdict)


def collect(ticket):
    phase="historical-binding"
    capture=None
    def check():
        owner.require(owner.admit()==ticket["subject"],"changed incident scope")
        owner.fresh(ticket)
        owner.require(health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB))==tool,
                      "ADB changed")

    def call(args,limit_seconds,limit_bytes):
        check()
        return health.base.bounded_command([tool["path"],*args],limit_seconds,limit_bytes)

    def inventory():
        return health.parse_inventory(health._decode_inventory(call(["devices","-l"],10,32768),"inventory"))

    def snapshot():
        return health.parse_public_snapshot(call(["-s",serial,"exec-out","sh","-c",health.PUBLIC_SHELL_ARGUMENT],20,8192))

    try:
        reference=json.loads(io.checked(owner.RUN/"final-health.json",owner.HISTORY[owner.RUN/"final-health.json"]))["health"]
        tool=health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB))
        phase="initial-inventory"
        rows=inventory()
        target=health.select_exact_target(rows)
        serial=target["serial"]
        owner.require(io.sha(serial.encode())==reference["serial_sha256"],"different phone")
        phase="connector"
        port=health._parse_devpath(call(["-s",serial,"get-devpath"],10,32768))
        health._validate_devpath_binding(target,port)
        owner.require(io.sha(port.encode())==reference["topology_sha256"],"different connector")
        phase="initial-snapshot"
        pre=snapshot()
        health._validate_snapshot_binding(pre,target)
        boot=pre["boot_id"]
        owner.require(re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",boot)
                      and io.sha(boot.encode())==reference["boot_id_sha256"],"different returned boot")
        cmd=[tool["path"],"-s",serial,"shell","su","-c",shlex.quote(template().replace(io.ZERO_BOOT,boot))]
        phase="reserve-read"
        check()
        owner.publish("read-intent.json",ticket)
        phase="root-dispatch"
        owner.fresh(ticket)
        reason,rc,out,err=io.root_capture(cmd,30,256)
        phase="root-capture"
        capture=decode(reason,rc,out,err)
        owner.publish("capture.json",dict(reason=reason,rc=rc,stdout_size=len(out),stderr_size=len(err),
                      stdout_sha256=io.sha(out),stderr_sha256=io.sha(err),
                      last_device_stage_entered=capture["last_device_stage_entered"],markers=capture["markers"]))
        owner.require(capture["current_boot_match"] is not None,"BOOT comparison incomplete")
        phase="return-snapshot"
        owner.require(snapshot()==pre,"returned Android changed")
        phase="return-inventory"
        end=inventory()
        last=health.select_exact_target(end)
        health._validate_devpath_binding(last,port)
        owner.require(last["serial"]==serial and health.base.sanitized_inventory(end)==health.base.sanitized_inventory(rows),
                      "inventory changed")
        return dict(current_boot_match=capture["current_boot_match"], historical_transfer_proved=False,
                    first_return_scan_recovered=False,guard_released=False,subject=ticket["subject"],
                    android_boot_sha256=reference["boot_id_sha256"])
    except Exception:
        # Preserve an individual failed preflight as well as any consumed root attempt.
        # The reviewed parent permits a fresh preflight only while no read intent exists.
        import secrets
        owner.publish("failure-"+secrets.token_hex(12)+".json", dict(host_phase=phase,
                      ticket_sha256=io.sha(health._json_bytes(ticket)),
                      last_device_stage_entered=capture["last_device_stage_entered"] if capture else None,
                      read_reserved=os.path.lexists(owner.STORE/"read-intent.json"),current_boot_match=None))
        raise


owner.template, owner.collect = template, collect

if __name__=="__main__":
    owner.main()
