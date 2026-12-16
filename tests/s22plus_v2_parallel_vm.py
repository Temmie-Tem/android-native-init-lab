"""H0-only FYG8 scheduling comparison. Isolated QEMU, no drives or physical links.

From the repository root use python3 -I -B tests/s22plus_v2_parallel_vm.py
with no arguments for the full suite, or specify individual case names.
"""
from concurrent.futures import ThreadPoolExecutor
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"workspace/public/src"
sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended/lan"))
from baseline import OUT, codec, require, sha, unpack
import vm

HERE = Path(__file__).resolve()
SOURCE = HERE.with_name("s22plus_v2_parallel_guest.c")
FIXTURE = OUT/"s22plus-v2-link-qualification-20261216/01/build/vm"
LAB = OUT/"s22plus-v2-parallel-h0-20261216"
ORDER = "+0A1B2C3D4E5F6Gwrapdoligh"
# Exact worker exit codes. None means not started.
CASES = dict(serial=(0, 0), serial_absent=(40, None), parallel=(0, 0),
             wifi_first=(0, 0), usb_first=(0, 0), absent=(40, 0),
             usb_crash=(137, 0), wifi_crash=(0, 137), usb_stall=(137, 0),
             no_dhcp=(0, 83), ack_loss=(0, 83), neither=(40, 83),
             staged=(0, 0), staged_absent=(40, 0))
NO_OFFER = {"no_dhcp", "neither"}


def section(text, a, b):
    start = text.index(a)
    return text[start:text.index(b, start)]


def prepare(d, selected):
    c = vm.checked(FIXTURE/"owner.c", "a46e6ddabc1d763b2c6f0913409296de160805693c7de12c04be91c591c306b3").decode()
    h = vm.checked(FIXTURE/"phase_peer.h", "6b8002c4a9af6f725288b66d25a1038461480a3e044e0f46f311d7c2044afaf2").decode()
    inc = SRC/"native-init"
    vm.checked(inc/"s22plus_fyg8_max77705_result_parser.inc.c",
               "8c02d0e9e55aed5dcea65d0ced830ba03985886517c73774cec7f2cf9cc1da4c")
    functions = (section(c, "static int acknowledged(", "#include \"phase_peer.h\"")
                + section(c, "static void must(", "static int station_ready(")
                + section(c, "static void board_station(void){", "/* Private mount tree")
                + section(h, "static void apt_mac(", "static int apt_call_observed("))
    (d/"fixture.inc").write_text(functions)
    subprocess.run(["aarch64-linux-gnu-gcc", "-DBACKUP_VM", "-static", "-s", "-O2",
                    "-I", d, "-I", inc, "-Wall", "-Werror", "-Wno-unused-function",
                    SOURCE, "-o", d/"init"], check=True)
    require(b"ARM aarch64" in subprocess.check_output(["file", d/"init"]), "guest ABI")
    raw = vm.checked(FIXTURE/"init.cpio.gz","3ce84a785433c9a68ea6fac7fe75c8ad0d8466726474b7cb3b5b1d68222c3d15")
    model = unpack(raw)
    # Copy only the station test tools. No preexisting keys, service, transport or real firmware.
    members = ["network/"+k for k in ("busybox", "check_lease", "station", "lease", "ssid", "iw", "wpa_cli")]
    entries = {}
    for name in ("run", "network", "proc", "dev", "sys", "config"):
        entries[name] = (b"", stat.S_IFDIR | 0o755, 0, 0, 0)
    entries.update({k: model[k] for k in members + ["tool"]})
    names, up = model["setup"][0].split(b'done\n')
    require(up.startswith(b'"$b" ifconfig usb0 '), "VM link setup changed")
    for name, code in (("names", names+b"done\n"), ("usb-up", b"#!/network/busybox sh\nset -eu\nb=/network/busybox\n"+up),
                       ("init", (d/"init").read_bytes())):
        entries[name] = (code, stat.S_IFREG | 0o555, 0, 0, 0)
    for case in selected:
        dest = d/case
        dest.mkdir(mode=0o700)
        for name, data in (("vm-only", case.encode()), ("vm-key", secrets.token_bytes(32)), ("diag", b"diag=normal\n")):
            entries[name] = (data, stat.S_IFREG | 0o400, 0, 0, 0)
        seen = set()
        for name in entries:
            require("/" not in name or name.rsplit("/", 1)[0] in seen, "missing cpio parent")
            seen.add(name)
        archive = codec().archive(entries)
        require(unpack(archive) == entries, "fixture drift")
        (dest/"init.cpio.gz").write_bytes(archive)


def authenticate(raw, key, role):
    require(len(raw) == 77 and raw[:9] == b"H0-VIRT-"+role and
            hmac.compare_digest(hmac.digest(key, raw[:45], "sha256"), raw[45:]), "invalid VM signal")
    return uuid.UUID(raw[9:45].decode())


def listen(proc, sock):
    signals = {}
    end = time.monotonic()+40
    while True:
        require(time.monotonic() < end, "VM deadline")
        if b"U" not in signals and proc.poll() is None:
            try:
                conn = socket.create_connection(("172.31.246.2", 24001), timeout=.12,
                                                source_address=("172.31.246.1", 0))
            except OSError:
                pass
            else:
                with conn:
                    conn.settimeout(2)
                    signals[b"U"] = conn.recv(77, socket.MSG_WAITALL)
                    require(conn.recv(1) == b"", "extra TCP data")
        try:
            raw, peer = sock.recvfrom(256)
        except socket.timeout:
            if proc.poll() is not None:
                return signals
        else:
            require(peer[0] == "192.168.73.51" and b"W" not in signals, "unexpected datagram")
            signals[b"W"] = raw


def run(d):
    case = d.name
    require(case in CASES and d.resolve() == d and d.parent.parent == LAB
            and os.geteuid() == 0 and os.readlink("/proc/self/ns/net") != os.environ["HOST_NETWORK"]
            and os.readlink("/proc/self/ns/mnt") != os.environ["HOST_MOUNT"], "isolated VM only")
    vm.isolated_network()
    subprocess.run(["mount", "-t", "tmpfs", "-o", "mode=0700,nosuid,nodev", "tmpfs", "/run"], check=True)
    kernel = vm.session_kernel(json.loads((FIXTURE/"build.json").read_bytes()))
    require(sha(kernel) == "3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c", "kernel changed")
    cmd = vm.command(d, 2, kernel)
    k = cmd.index("-drive")
    del cmd[k:k+4]
    if CASES[case][0] == 40:
        require("ifname=vmusb0" in cmd[-3], "unexpected NIC")
        del cmd[-4:]
    require("-drive" not in cmd and "-blockdev" not in cmd and cmd.count("-netdev") in (1, 2), "wrong VM")
    dhcp = ["dnsmasq", "--conf-file=/dev/null", "--user=root", "--group=root", "--no-daemon",
            "--no-hosts", "--no-resolv", "--port=0", "--interface=aptlan0", "--bind-interfaces",
            "--dhcp-range=192.168.73.51,192.168.73.51,255.255.255.0,1800s", "--no-ping",
            "--dhcp-leasefile=/run/fixture.leases", "--log-facility=-", "--dhcp-broadcast", "--dhcp-authoritative"]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock, (d/"serial.log").open("xb") as out, (d/"dhcp.log").open("xb") as log:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"aptlan0\0")
        sock.bind(("192.168.73.1", 24002))
        sock.settimeout(.05)
        server = guest = None
        try:
            if case not in NO_OFFER:
                server = subprocess.Popen(dhcp, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
            guest = subprocess.Popen(cmd, stdout=out, stderr=out, stdin=subprocess.DEVNULL,
                                     env=dict(LD_LIBRARY_PATH=str(vm.QROOT/"usr/lib/x86_64-linux-gnu"), LANG="C"))
            signals = listen(guest, sock)
            require(guest.wait(timeout=2) == 0 and (not server or server.poll() is None), "VM process failure")
        finally:
            for p in (guest, server):
                if p and p.poll() is None:
                    p.kill()
                    p.wait()
    for role, data in signals.items():
        (d/(role.decode()+".bin")).write_bytes(data)
    verify(d)


def verify(d):
    case = d.name
    log = (d/"serial.log").read_text(errors="replace").replace("\r", "")
    exits = re.findall(r"LAB_EXIT (usb|wifi) (\d+)", log)
    events = re.findall(r"LAB_EVENT (\w+) (\d+)", log)
    times = {n:int(t) for n,t in events}
    stages = "".join(re.findall(r"LAB_STAGE (.)", log))
    u,w = CASES[case]
    wanted = {"usb":u, **({"wifi":w} if w is not None else {})}
    require("LAB_ERROR" not in log and len(exits) == len(wanted) and
            {n:int(v) for n,v in exits} == wanted, "unexpected worker completion")
    names = {"parent", "usb_start", "config_linked", "done"}
    if w is not None:
        names.add("wifi_start")
    if u == 40:
        names.add("usb_missing")
    if case == "usb_stall":
        names.add("deadline")
    if u == 0:
        names.add("usb_sent")
    if w == 0:
        names.add("wifi_sent")
    require(len(events) == len(names) and set(times) == names and
            all(times["parent"] <= t <= times["done"] for t in times.values()), "invalid VM timeline")
    if case == "serial":
        require(times["usb_sent"] <= times["wifi_start"], "serialization failed")
    if case in ("staged", "staged_absent"):
        require(times["config_linked"] <= times["wifi_start"], "started before local configuration")
    if case in ("wifi_first","usb_first","staged"):
        first = "usb" if case == "usb_first" else "wifi"
        second = "usb" if first == "wifi" else "wifi"
        require(max(times["usb_start"], times["wifi_start"]) <= times[first+"_sent"] <
                times[second+"_sent"], "workers did not overlap in requested order")
    expected = ORDER if w == 0 else ORDER[:ORDER.index("d")+1] if w == 83 else ""
    require(stages == expected, "wrong progress or measurement after failure")
    require((b"DHCPACK" in (d/"dhcp.log").read_bytes()) == (w == 0), "lease mismatch")
    key = unpack((d/"init.cpio.gz").read_bytes())["vm-key"][0]
    boots = set()
    for role, rc in ((b"W",w),(b"U",u)):
        path = d/(role.decode()+".bin")
        require(path.is_file() == (rc == 0), "unexpected witness")
        if rc != 0:
            continue
        raw = path.read_bytes()
        boots.add(authenticate(raw, key, role))
        for bad,k,r in ((raw[:-1],key,role),(raw[:-1]+bytes([raw[-1]^1]),key,role),
                        (raw,bytes(32),role),(raw,key,b"X")):
            try:
                authenticate(bad,k,r)
            except ValueError:
                continue
            raise ValueError("invalid witness accepted")
    require(len(boots) == int(u == 0 or w == 0), "different boots or missing witness")
    result = dict(case=case, events_ms=times, exits=wanted, station_events=len(stages),
                  usb=u==0, wifi=w==0, physical=False, workload=False, authority=False,
                  archive_sha256=sha(d/"init.cpio.gz"), serial_sha256=sha(d/"serial.log"),
                  dhcp_sha256=sha(d/"dhcp.log"))
    (d/"result.json").write_text(json.dumps(result, indent=2))


def main(selected):
    require(__debug__ and sys.flags.isolated and set(selected) <= CASES.keys()
            and len(selected) == len(set(selected)), "isolated Python and valid cases required")
    LAB.mkdir(mode=0o700, exist_ok=True)
    require(LAB.resolve()==LAB, "indirect lab directory")
    d = Path(tempfile.mkdtemp(prefix="run-", dir=LAB))
    print(d.name, flush=True)
    prepare(d, selected)
    def launch(name):
        env = dict(os.environ, HOST_NETWORK=os.readlink("/proc/self/ns/net"),
                   HOST_MOUNT=os.readlink("/proc/self/ns/mnt"))
        cmd = ["unshare", "--user", "--map-root-user", "--net", "--mount", "--pid", "--fork",
               "--kill-child", "--mount-proc", sys.executable, "-I", "-B", HERE, "--guest", d/name]
        with (d/name/"runner.log").open("xb") as log:
            rc = subprocess.run(cmd, env=env, stdout=log, stderr=log, timeout=60).returncode
        print(name, rc, flush=True)
        return rc
    with ThreadPoolExecutor(max_workers=3) as pool:
        codes = list(pool.map(launch, selected))
    require(not any(codes), "inspect retained VM logs")
    (d/"suite.json").write_text(json.dumps(dict(guest=sha(SOURCE), runner=sha(HERE),
        init=sha(d/"init"), fixture=sha(d/"fixture.inc"), physical=False,
        cases={c:sha(d/c/"result.json") for c in selected}),indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:2] == ["--guest"]:
        require(__debug__ and sys.flags.isolated and len(sys.argv)==3, "invalid VM invocation")
        run(Path(sys.argv[2]))
    else:
        main(sys.argv[1:] or list(CASES))
