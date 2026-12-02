#!/usr/bin/env python3
"""One separately approved on-device BOOT comparison for the still-owned route incident."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import stat
import time

import consumed_candidate_registry_v1 as registry
import s20plus_g986n_fdt_layout_d0 as io

health = io.health
ROOT = io.ROOT
SCRIPT = Path(__file__).resolve()
SECTION = "## S20+ current BOOT comparison for the December 3 route incident"
STORE = io.RUNS/"s20plus-g986n-route-incident-boot-d0"
RUN = io.RUNS/"s20plus-g986n-usb-route-receipt-f1/run-1796252050076040770"
GUARD = io.RUNS/"s20plus-g986n-routine-actions/active-action.json"
PAIR = io.PRIVATE/"analysis/s20plus-y2q-route-receipt-final-20261203/packaged/pair.json"
PREFIX = "S20PLUS-G986N-BOOT-COMPARE-D0:"
EXPECTED = "d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc"
AP = "1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2"
HISTORY = {
    GUARD: "6cdfec173c2721a3517a9b8f00d0b464d82e5eb0c9d1c4e803fea38511f87a4b",
    PAIR: "e61118ea99d7c1c049d28c68f91efae30ea9b5a202b08ede382947e355cd141c",
    RUN/"prepared.json": "9f66ad5034264300bc4f870af7bef30b6387152c41e0753f82ae1733cf5f349a",
    RUN/"candidate-result.json": "c870aac23dd449bcec6059b44916227a5145b38234fb2828dafe4ba338067eaf",
    RUN/"rollback-intent.json": "8e6e077afdfb7d75bab405f4755a6da3338ae880730379fd2f2d4af49f7145b6",
    RUN/"rollback-result.json": "6e44d36c3e1f597b973c5a5abbb70883c6605af6d5c9227c56fba930b023ab53",
    RUN/"final-health.json": "d69f46cee54eece37d84cf2c8c767e56f5a7fb907c73df13809fd83ab00c69b3",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def template():
    expected = shlex.quote(health.EXPECTED_ROOT_STDOUT.decode().rstrip("\n"))
    return f"""set -eu
export LC_ALL=C
test "$(/system/bin/getprop ro.product.model)" = SM-G986N
test "$(/system/bin/getprop ro.product.device)" = y2q
test "$(/system/bin/getprop ro.product.name)" = y2qksx
test "$(/system/bin/getprop ro.build.version.incremental)" = G986NKSS8IYC2
test "$(/system/bin/getprop sys.boot_completed)" = 1
same_boot() {{ test "$(/system/bin/cat /proc/sys/kernel/random/boot_id)" = {io.ZERO_BOOT}; }}
same_boot
actual=$(
{health.ROOT_READ_SCRIPT})
test "$actual" = {expected}
link=/dev/block/bootdevice/by-name/boot
node=/dev/block/sda23
sys=/sys/dev/block/259:7
identity() {{
    test -L "$link" && test "$(/system/bin/readlink -f "$link")" = "$node" &&
    test -b "$node" && test ! -L "$node" &&
    test "$(/system/bin/stat -c '%t:%T' "$node")" = 103:7 &&
    test -L "$sys" && test "$(/system/bin/cat "$sys/dev")" = 259:7 &&
    test "$(/system/bin/cat "$sys/partition")" = 23 &&
    test "$(/system/bin/cat "$sys/size")" = 131072 &&
    /system/bin/grep -qx PARTNAME=boot "$sys/uevent" &&
    /system/bin/grep -qx DEVNAME=sda23 "$sys/uevent" &&
    /system/bin/grep -qx DEVTYPE=partition "$sys/uevent"
}}
identity
exec 3<"$node"
test -b /proc/self/fd/3
test "$(/system/bin/stat -Lc '%t:%T' /proc/self/fd/3)" = 103:7
identity
line=$(/system/bin/sha256sum <&3)
exec 3<&-
identity
same_boot
set -- $line
test "$#" = 2
test "$2" = -
case "$1" in *[!0-9a-f]*|'') exit 4;; esac
test "${{#1}}" -eq 64
if [ "$1" = {EXPECTED} ]; then echo BOOT_MATCH; else echo BOOT_DIFFERENT; fi
"""


def subject():
    require(ROOT==io.CANONICAL, "expected canonical checkout")
    common=io.checked(ROOT/"AGENTS.md")
    details=io.checked(ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    require(re.findall(rb"The incorporated details have SHA-256:\s*`([0-9a-f]{64})`",common)==[io.sha(details).encode()],
            "common details pin differs")
    text=io.checked(io.TARGET_CONTRACT).decode()
    require(text.count(SECTION+"\n")==1, "missing incident scope")
    section=text.split(SECTION+"\n",1)[1].split("\n## ",1)[0]
    for path,digest in HISTORY.items():
        io.checked(path,digest)
    pair=json.loads(io.checked(PAIR))["archives"]["rollback"]
    require(pair["ap"]["sha256"]==AP and pair["decoded_boot"]=={"size":67108864,"sha256":EXPECTED},
            "reference image differs")
    require(not os.path.lexists(RUN/"terminal.json"), "incident no longer pending")
    registry.require_no_f1_owner(ROOT)
    for path in (ROOT/registry.RESEARCH_PENDING,io.RUNS/"s20plus-g986n-autonomous-research/active-campaign.json"):
        require(not os.path.lexists(path), "foreign pending work")
    files=[SCRIPT,Path(io.__file__),Path(registry.__file__),io.health_path,Path(health.base.__file__),
           ROOT/"docs/operations/DEVICE_ACTION_RISK_TIERS.md"]
    values=[io.sha(common),io.sha(details),io.sha(section.encode()),io.sha(template().encode()),
            *[io.sha(io.checked(path)) for path in files]]
    return io.sha(json.dumps(values).encode())


def ensure_store():
    require(STORE.resolve(strict=True)==STORE and STORE.is_dir() and STORE.stat().st_uid==os.geteuid()
            and stat.S_IMODE(STORE.stat().st_mode)==0o700,"invalid private owner directory")


def publish(name, value):
    ensure_store()
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW
    with os.fdopen(os.open(STORE/name,flags,0o400),"wb") as f:
        f.write(health._json_bytes(value));f.flush();os.fsync(f.fileno())
    health._fsync_directory(STORE)


def admit():
    ensure_store()
    binding=subject()
    path=STORE/"activation.json"
    require(path.stat().st_uid==os.geteuid() and stat.S_IMODE(path.stat().st_mode)==0o400
            and io.checked(path)==health._json_bytes(dict(review="PASS_GO",subject=binding)),
            "missing exact activation")
    return binding


def fresh(ticket):
    now=int(time.time())
    require(type(ticket["issued"]) is int and ticket["issued"]<=now<ticket["expires"]==ticket["issued"]+900,
            "approval expired")


def collect(ticket):
    reference=json.loads(io.checked(RUN/"final-health.json",HISTORY[RUN/"final-health.json"]))["health"]
    tool=health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB))

    def checked_call(args,timeout,cap):
        require(admit()==ticket["subject"],"changed incident scope")
        fresh(ticket)
        require(health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB))==tool,"ADB changed")
        return health.base.bounded_command([tool["path"],*args],timeout,cap)

    def inventory():
        data=checked_call(["devices","-l"],10,32768)
        return health.parse_inventory(health._decode_inventory(data,"inventory"))

    rows=inventory()
    target=health.select_exact_target(rows)
    serial=target["serial"]
    require(io.sha(serial.encode())==reference["serial_sha256"],"different phone")
    port=health._parse_devpath(checked_call(["-s",serial,"get-devpath"],10,32768))
    health._validate_devpath_binding(target,port)
    require(io.sha(port.encode())==reference["topology_sha256"],"different connector")

    def snapshot():
        result=checked_call(["-s",serial,"exec-out","sh","-c",health.PUBLIC_SHELL_ARGUMENT],20,8192)
        return health.parse_public_snapshot(result)

    pre=snapshot()
    health._validate_snapshot_binding(pre,target)
    boot=pre["boot_id"]
    require(re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",boot)
            and io.sha(boot.encode())==reference["boot_id_sha256"],"different returned boot")
    root=shlex.quote(template().replace(io.ZERO_BOOT,boot))
    require(admit()==ticket["subject"],"changed incident scope")
    fresh(ticket)
    require(health._validate_adb_receipt(health.base.tool_receipt(health.base.DEFAULT_ADB))==tool,"ADB changed")
    # O_EXCL + fsync before opening BOOT. No retry on any subsequent outcome.
    publish("read-intent.json",ticket)
    fresh(ticket)
    reason,rc,out,err=io.root_capture([tool["path"],"-s",serial,"shell","su","-c",root],30,256)
    publish("capture.json",dict(reason=reason,rc=rc,stdout_size=len(out),stderr_size=len(err),
                                stdout_sha256=io.sha(out),stderr_sha256=io.sha(err)))
    require(reason=="completed" and rc==0 and not err and out in (b"BOOT_MATCH\n",b"BOOT_DIFFERENT\n"),
            "boot comparison incomplete")
    require(snapshot()==pre,"returned Android changed")
    end=inventory()
    last=health.select_exact_target(end)
    health._validate_devpath_binding(last,port)
    require(last["serial"]==serial and health.base.sanitized_inventory(end)==health.base.sanitized_inventory(rows),
            "inventory changed")
    return dict(current_boot_match=out==b"BOOT_MATCH\n",historical_transfer_proved=False,
                first_return_scan_recovered=False,guard_released=False,subject=ticket["subject"],
                android_boot_sha256=reference["boot_id_sha256"])


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--review-input",action="store_true");mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--compare",metavar="ATTENDED_APPROVAL")
    args=parser.parse_args()
    if args.review_input:
        print(subject());return
    with registry.target_session_lease(ROOT):
        binding=admit()
        require(not os.path.lexists(STORE/"read-intent.json"),"one-shot comparison already reserved")
        if args.prepare:
            now=int(time.time())
            ticket=dict(subject=binding,issued=now,expires=now+900,nonce=secrets.token_hex(16))
            key=io.sha(health._json_bytes(ticket))
            publish("ticket-"+key+".json",ticket)
            print(json.dumps(dict(approval=PREFIX+key,expires=ticket["expires"])))
            return
        match=re.fullmatch(re.escape(PREFIX)+r"([0-9a-f]{64})",args.compare)
        require(match is not None,"missing exact attended approval")
        raw=io.checked(STORE/("ticket-"+match[1]+".json"),match[1])
        ticket=json.loads(raw)
        require(ticket["subject"]==binding,"ticket subject differs")
        fresh(ticket)
        result=collect(ticket)
        publish("result.json",result)
        print(json.dumps(result))


if __name__=="__main__":
    main()
