"""H0 only. Use the pinned V2 ARM64 lab with neither NICs nor backing disks."""
import ipaddress
import secrets
import stat
import subprocess
import uuid
import json
import os
from pathlib import Path
import sys
import tempfile

TESTS = Path(__file__).resolve().parent
SRC = TESTS.parent / "workspace/public/src"
sys.path[:0] = [str(SRC/"platform/v2"), str(TESTS)]
from lab import machine
import s22plus_v2_usb_regression as lab
from s22plus_v2_firmware_namespace_vm import MODULE, INIT

sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended/link02"))
import build_link02 as build
import receiver
from build_link02 import part, only, require
from s22plus_early_station_v1 import MODULES
from s22plus_native_records_v3 import pin

FW = lab.OUT/"s22plus-firmware-mount-vm-ykpaaojb"


def boot(home, name, image, seconds=35):
    d = home/name
    d.mkdir(mode=0o700)
    (d/"ram.cpio").write_bytes(image)
    machine.assets(home)
    result = machine.boot(home, d, machine.clock() + seconds * 10**9, lambda: False)
    lab.require(result["reason"] == "EXIT" and result["exit_code"] == 0, name+" VM failed")
    return (d/"serial.log").read_bytes().splitlines()


def firmware(home):
    # Replay the exact three firmware_namespace_vm guests, including its
    # synthetic asynchronous lookup module. No host kbuild or module load.
    lab.require(lab.sha(FW/"result.json") == "4d7d21417956f7261752a1d0f07076d789318be830dd877af2124b03eefc1105",
                "firmware trial drift")
    meta = json.loads((FW/"result.json").read_bytes())
    lab.require(meta["test"] == lab.sha(TESTS/"s22plus_v2_firmware_namespace_vm.py")
                and (FW/"lookup.c").read_text() == MODULE and (FW/"init.c").read_text() == INIT
                and lab.sha(FW/"lookup.ko") == meta["module"]
                and meta["kernel"] == machine.inventory()["Image"], "firmware harness mismatch")
    for i, (name, visible, rc) in enumerate([("shared", 1, 0), ("private_alias", 0, -2),
                                              ("private_source", 0, 0)]):
        ram = FW/(name+".cpio.gz")
        lab.require(lab.sha(ram) == meta["cases"][name]["ram"], "firmware RAM drift")
        marks = [s for s in boot(home, name, ram.read_bytes()) if s.startswith(b"FW_")]
        lab.require(marks == [f"FW_RESULT {i} alias_in_pid1={visible} request={rc}".encode(),
                              b"FW_END"], "wrong lookup "+name)
        print(name, rc, flush=True)


def setup():
    lab.require(__debug__ and sys.flags.isolated, "use python3 -I -B")
    os.umask(0o077)
    home = Path(tempfile.mkdtemp(dir=lab.OUT, prefix="s22plus-v2-link02-vm-"))
    print(home.name, flush=True)
    machine.install(home, lab.build.PERF_KERNEL, lab.vm.QROOT)
    return home


# No real LAN addresses, credentials, modules or firmware in the test guest.
VIRTUAL = lab.vm.checked(lab.LINK.parent/"vm/peer_constants.h",
                         "208f35fcf50f7693b8855759aeb4f01aed306d7387b2a19a6b2063adca6e854b")
LAN = ipaddress.IPv4Interface(VIRTUAL.split(b'APT_HOST_IP "')[1].split(b'"')[0].decode()+"/24")
STATION = LAN.ip+50
FAULTS = dict(group_kill_failed=1, init_kill_failed=2, missed_reap=4,
              down_fork_failed=8, down_failed=16, down_readback=16)
WRITTEN = {"write_no_accept", "configured_no_accept", *FAULTS}
PASSED = {
    "no_identity": "DIAG_NO_WRITE_OBS_FAIL", "initial_read_error": "DIAG_NO_WRITE_OBS_FAIL",
    "dwell_change": "DIAG_NO_WRITE_GATE", "missing_udc": "DIAG_NO_UDC",
    "usb_error": "DIAG_NO_UDC", "wrong_peer": "DIAG_NO_UDC",
    **dict.fromkeys(WRITTEN, "DIAG_WRITE_NO_ACCEPT"),
}


def guest(home, board):
    src = (board/"owner.c").read_text()
    require(src == build.render((lab.LINK/"owner.c").read_text()), "unexpected owner")
    header = (board/"board.inc").read_text()
    fake = (SRC/"mainline/s22plus_canary_h0/max77705_route_fake.c").read_text()
    # Same physical route model as usb_boot_analysis.fake_bus. Only the
    # low-level transport and clock are fake. No BACKUP_VM compilation.
    helpers = (src[:src.index('#include "board.inc"')]
               + part(fake, "#define MX_FAKE", '#include "max77705-usb-route.h"')
               + "static int w12_route_authorized;\n"
               + part(header, "static uint64_t deadline;", "static _Noreturn void park")
               + header[header.index("/* ---- rendered max77705-usb-route.h"):]
               + part(src, "static int drop(", "#include <sys/sysinfo.h>")
               + part(src, '#include "s22plus_fyg8_max77705_result_parser.inc.c"', "static int station_ready(")
               + part(src, "int address_matches(", "/* Private mount tree"))
    (home/"fixture.inc").write_text(helpers)
    (home/"phase_peer.h").write_bytes((board/"phase_peer.h").read_bytes())
    (home/"peer_constants.h").write_text(
        f'#define APT_CONTROL_PORT 48479\n#define APT_NET_IF "wlan0"\n#define APT_HOST_IP "{STATION}"\n'
        f'#define MASK "{LAN.netmask}"\n#define GATEWAY "{LAN.ip}"\nstatic unsigned char apt_key[32];\n')
    missing = part(header, "    while((e=one_entry(", "    if(strcmp(udc,canary_udc))")
    (home/"udc.inc").write_text(missing)
    peer = part(src, "static int accept_peer(", '#include "s22plus_fyg8_max77705_result_parser.inc.c"')
    (home/"accept.inc").write_text(
        f'static const char canary_device_ip[]="{ipaddress.IPv4Address(0)}", canary_host_ip[]=GATEWAY;\n'
        + only(peer, "usb_tick();", "{ticks++;usb_tick();}"))
    failure = part(src, "/* LINK_02.", "static int w12_session(void)")
    (home/"failure-vm.inc").write_text(only(failure, 'syscall(SYS_finit_module,f,"",0)', 'load_module(f)'))
    (home/"session.inc").write_text(part(src, "static int w12_session(void)", "int session_watchdog("))
    subprocess.run([*lab.CC, "-I", home, TESTS/"s22plus_v2_link02_guest.c", "-o", home/"guest"],
                   check=True, timeout=45)
    require(b"ARM aarch64" in subprocess.check_output(["file", home/"guest"]), "wrong guest ISA")
    entries = {}

    def add(name, data=b"", mode=stat.S_IFREG|0o555):
        for parent in reversed(Path(name).parents):
            if str(parent) != ".":
                entries.setdefault(str(parent), (b"", stat.S_IFDIR|0o755, 0, 0, 0))
        entries[name] = (data, mode, 0, 0, 0)

    for path in ("run", "dev", "proc", "sys/bus/pci/drivers/brcmfmac", "network/lib"):
        add(path, mode=stat.S_IFDIR|0o755)
    pci = "sys/bus/pci/devices/0000:01:00.0"
    add(pci+"/net/wlan0")
    add(pci+"/driver", b"/sys/bus/pci/drivers/brcmfmac", stat.S_IFLNK|0o777)
    add("sys/class/net/wlan0/device", ("/"+pci).encode(), stat.S_IFLNK|0o777)
    add(pci+"/vendor", b"0x14e4\n")
    add(pci+"/device", b"0x4441\n")
    add("sys/module/firmware_class/parameters/path", b"", stat.S_IFREG|0o600)
    add("network/ssid", b"fixture\n")
    for i, module in enumerate(MODULES):
        add("network/modules/"+module+".ko", bytes([48+i]))
    for name in ("init", "transport", "network/busybox", "network/iw", "network/wpa_cli", "network/wpa_supplicant"):
        add(name, (home/"guest").read_bytes())
    ram = lab.unpack(lab.vm.checked(lab.LINK/"init.cpio.gz", build.RAM))
    for name in ("station", "lease", "check_lease"):
        entries["network/"+name] = ram["network/"+name]
    entries["box"] = ram["network/busybox"]
    creds = {}
    for name, key in (("identity/binding", "binding"), ("wifi.key", "wifi_key")):
        data = secrets.token_bytes(32)
        add(name, data, stat.S_IFREG|0o400)
        (home/key).write_bytes(data)
        creds[key] = pin(home/key)
    image = lab.codec().archive(entries)
    (home/"guest.cpio.gz").write_bytes(image)
    identity = receiver.Identity.from_delivery(dict(**creds, runtime_sources={
        "initramfs": pin(home/"guest.cpio.gz", maximum=128 << 20)}))
    return image, identity


def verify_matrix(folder, rows, identity, window):
    require(rows and rows[-1] == b"VM_END" and not any(b"VM_ERROR" in s for s in rows), "guest failure")
    boots = [s.split()[1] for s in rows if s.startswith(b"BOOT ")]
    require(len(boots) == 1, "one boot")
    boot_id = uuid.UUID(boots[0].decode())

    def records(tag):
        fields = [s.decode().split()[1:] for s in rows if s.startswith(tag+b" ")]
        by_case = {k: rest for k, *rest in fields}
        require(len(by_case) == len(fields), "duplicate guest result")
        return by_case

    paths, edges, hup, wires = map(records, (b"PATH", b"EDGE", b"HUP", b"WIRE"))
    expected = dict(sleep=10, early=10, late_arrival=10, floor=11, recovery=11, pair=12,
                    close=12, fork=13, tls=14, bridge=15, ack=16, success=0, late=12,
                    usb_error=11, missing_udc=11, wrong_peer=12, no_identity=12, initial_read_error=12,
                    dwell_change=12, short_lease=12, hung=12, **dict.fromkeys(sorted(WRITTEN), 12))
    failures = set(PASSED) | {"late", "short_lease", "hung"}
    require(paths.keys() == hup.keys() == expected.keys() and set(edges) == failures
            and wires.keys() == PASSED.keys() and rows.count(b"DETACHED") == len(PASSED)+2
            and rows.count(b"CUTOFF 128") == 1
            and rows.count(b"WRONG_PEER_CLOSED") == 1, "incomplete matrix")
    stages = {}
    for row in rows:
        if row.startswith(b"STAGE "):
            _, case, stage = row.decode().split()
            stages[case] = stages.get(case, "")+stage
    order = "0A1B2C3D4E5F6Gwrapdoligh"
    require(rows.count(b"UP") == len(PASSED)+2, "wlan0 was not observed up before teardown")
    require(stages == {**dict.fromkeys(PASSED, order), "hung": order[:-5], "short_lease": order[:-4]},
            "local ACKs or lease cutoff")
    summary = {}
    capture = receiver.raw.prepare_capture_dir(folder)
    handles = {}
    for i, (name, rc) in enumerate(expected.items()):
        admitted = name in failures or rc >= 12 or rc == 0
        accepted = admitted and name not in failures
        require(list(map(int, paths[name])) == [rc, int(admitted or name == "recovery"), int(admitted),
                int(accepted), int(accepted and rc != 12), int(name in failures)], "predicate "+name)
        status, elapsed = map(int, hup[name])
        require(status == rc, "original rc lost")
        result = dict(rc=rc, elapsed_ms=elapsed, poll_hup=True, diagnostic=name in failures)
        rx = receiver.Receiver(identity, None, LAN, window)
        if name in failures:
            code, err, writes, end, ticks, faults = map(int, edges[name])
            require(code == rc and err == {"usb_error": 13, "missing_udc": 2}.get(name, 0)
                    and writes == int(name in WRITTEN or name in ("hung", "short_lease"))
                    and ticks == (285 if rc == 12 and name not in ("late", "wrong_peer") else 0)
                    and end < 135000, "route, timer or errno "+name)
            if name == "late":
                require(end >= 115000, "late entry clock regressed")
            if name == "hung":
                require(132500 <= end and 42500 <= elapsed < 45000, "hung process budget")
            require(faults == FAULTS.get(name, 0), "unexpected cleanup fault mask "+name)
            if name == "missed_reap":
                require(end >= 133750, "namespace timeout not exercised")
            result.update(usb_errno=err, writes=writes, ticks=ticks, exit_ms=end,
                          cleanup_fault=bool(faults), cleanup_fault_mask=faults)
        if name in wires:
            packet = bytes.fromhex(wires[name][0])
            at = (140 if folder.name == "matrix" else 210)*receiver.SECOND
            handle = receiver.preserve(capture, i, at, (str(STATION), 40000), packet, identity.image)
            handles[name] = handle
            require(rx.accept(handle) and not rx.accept(handle), "unbound or duplicate "+name)
            require(rx.record_boot == boot_id and rx.boot is None and rx.boot_provenance == "guest-asserted",
                    "incorrect boot attribution "+name)
            snap = rx.record
            require(snap.start == 32000 and snap.when == (32000 if name in ("usb_error", "wrong_peer") else 90000)
                    and snap.rc == rc and snap.usb_errno == err and snap.writes == writes
                    and snap.adapter == (3 if name == "no_identity" else 0)
                    and snap.have_last == int(name not in ("no_identity", "initial_read_error"))
                    and snap.gate == (10 if name == "dwell_change" else writes)
                    and snap.dispatch == 35200*writes
                    and snap.udc == (8 if name == "configured_no_accept" else int(name == "dwell_change" or writes))
                    and snap.echo == 6*writes and snap.status == 0, "snapshot mismatch "+name)
        result.update(rx.report(authenticated_usb=name == "success"))
        require(not result["capture_saturated"] and result["retained"] == int(name in wires),
                "unexpected capture count")
        require(result["result"] == PASSED.get(name, "ATTACHED" if not rc else "DIAG_ABSENT"),
                "wrong classification "+name)
        summary[name] = result
    return summary, boot_id, handles


def verify_multiboot(identity, window, first, second):
    _, boot_a, frames_a = first
    _, boot_b, frames_b = second
    require(boot_a != boot_b, "two distinct VM boots required")
    for case, classification in PASSED.items():
        a, b = frames_a[case], frames_b[case]
        rx = receiver.Receiver(identity, None, LAN, window)
        require(rx.consume([a, a, b, a]) == "DIAG_AMBIGUOUS_MULTIBOOT"
                and rx.record_boot == boot_a and rx.boot_provenance == "guest-asserted",
                "lost conflicting guest assertion "+case)
        for witness, match, mismatch in ((boot_a, a, b), (boot_b, b, a)):
            bound = receiver.Receiver(identity, witness, LAN, window)
            require(not bound.accept(mismatch) and bound.result() == "DIAG_ABSENT"
                    and bound.accept(match) and not bound.accept(mismatch)
                    and bound.result() == classification and bound.record_boot == witness
                    and bound.boot_provenance == "corroborated", "witness mismatch "+case)
    return dict(result="DIAG_AMBIGUOUS_MULTIBOOT", distinct_boots=2, cases=sorted(PASSED))


def run(board):
    home = setup()
    image, identity = guest(home, board)
    window = receiver.Window(0, 2100*receiver.SECOND, home/"closed.json")
    trials = []
    for name in ("matrix", "second"):
        rows = boot(home, name, image, 100)
        trials.append(verify_matrix(home/name, rows, identity, window))
        print(name, "PASS", len(trials[-1][0]), flush=True)
    multiboot = verify_multiboot(identity, window, *trials)
    result = trials[0][0]
    firmware(home)
    report = dict(authority=False, device_actions=0, guest=lab.sha(home/"guest"),
                  expected_fault_masks=FAULTS, cutoff_fault_mask=128,
                  vm_image=identity.image, owner=lab.sha(board/"owner.c"),
                  logs={n: lab.sha(home/n/"serial.log") for n in
                        ("matrix", "second", "shared", "private_alias", "private_source")},
                  cases=result, second=trials[1][0], multiboot=multiboot)
    (home/"result.json").write_text(json.dumps(report, indent=2)+"\n")
    print("PASS", len(result), "cases, hung exit", result["hung"]["exit_ms"], flush=True)
    return home


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
