"""One finite S22+ H0 operation. Only disposable QEMU guests can be started."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

if not __package__:
    src = Path(__file__).resolve().parents[3]
    sys.path[:0] = [str(src), str(src / "scripts/revalidation"), str(src / "scripts/host_tools"),
                    str(src.parents[1] / "private/outputs/s22plus-mainline-loader-h0-20261028-1/python-deps")]
    __package__ = "mainline.s22plus_soak_h0.twelve"

from . import dhcp_vm as guest, plan, receiver, registry, wire
from s22plus_native_records_v3 import canonical, clock, host_boot, publish, read, read_bytes, verify

require = wire.require
DISK = "217428016969a404da882737b6ea11d151830eccb0be7109ce1bdbffe4c5ca7f"
START, STOP, END = "owner.json", "cancel.json", "outcome.json"
SCOPE = dict(stage="H0_ENDURANCE", physical=False, authority=False, device_actions=0)


def extents(path):
    """Digest the logical size and allocated extents of the read-only sparse fixture."""
    require(path.resolve(strict=True) == path and path.is_file(), "wrong storage fixture")
    with path.open("rb", buffering=0) as f:
        size = os.fstat(f.fileno()).st_size
        h = hashlib.sha256(size.to_bytes(8, "little"))
        pos = 0
        while pos < size:
            try:
                start = f.seek(pos, os.SEEK_DATA)
            except OSError as exc:
                if exc.errno != errno.ENXIO:
                    raise
                break
            pos = f.seek(start, os.SEEK_HOLE)
            require(start < pos <= size, "invalid extent")
            h.update(start.to_bytes(8, "little") + (pos-start).to_bytes(8, "little"))
            f.seek(start)
            while f.tell() < pos:
                block = f.read(min(1 << 20, pos-f.tell()))
                require(block, "truncated extent")
                h.update(block)
        return h.hexdigest()


def environment(root, row):
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization as ser
    x = root / "vm"
    vm = guest.v.vm
    info = read(x / "build.json")
    kernel = vm.session_kernel(info)
    vm.checked(kernel, row["kernel"])
    args = vm.command(x, 8, kernel)
    require(args[args.index("-drive")+1] == f"if=none,id=d,file={vm.DISK},format=raw,readonly=on"
            and extents(vm.DISK) == DISK, "storage binding")
    data = vm.checked(x / "init.cpio.gz", row["image"])
    entries, _ = registry.boards.inspect.initramfs_entries(data)
    members = {e["name"]: e["data"] for e in entries}
    for key in ("binding", "wifi.key", "client.crt", "server.crt", "server.key"):
        path = key if key == "wifi.key" else "identity/" + key
        require(members[path] == read_bytes(x / "keys" / key), "guest identity drift")
    now = datetime.now(timezone.utc)
    def public(key):
        return key.public_key().public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)
    for role in ("client", "server"):
        cert = x509.load_pem_x509_certificate(members[f"identity/{role}.crt"])
        private = ser.load_pem_private_key(read_bytes(x / "keys" / (role+".key")), password=None)
        require(public(cert) == public(private) and cert.not_valid_before_utc <= now and
                now + timedelta(seconds=row["seconds"]+600) < cert.not_valid_after_utc, "TLS identity or expiry")
    require(shutil.disk_usage(root).free > 256 << 20 and all(shutil.which(n) for n in
            ("unshare", "dnsmasq", "ip", "ssh", "mount")), "VM host prerequisites")


def unused(root):
    return not any(os.path.lexists(root / n) for n in
                   (START, STOP, END, "dhcp.log", "guest.log", *guest.CASES))


@contextmanager
def locked(directory, *, wait=False):
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield
    finally:
        os.close(fd)


def package(name):
    row = registry.catalog()[name]
    require(row["kind"] == "vm" and __debug__, "VM only, assertions required")
    return registry.location(name, "vm").parent, row


def preflight(name):
    root, row = package(name)
    require(unused(root), "prior evidence or stop, never restart")
    require(row == registry.match(name), "changed registry")
    environment(root, row)
    return root, row


def identity(name, row):
    return dict(**SCOPE, name=name, case=row["case"], binding=registry.sha(canonical(row)))


def owner(root, name, row):
    ticket = read(root / START)
    require(all(ticket[k] == v for k, v in identity(name, row).items()) and
            ticket["end_ns"] == ticket["start_ns"] + (row["seconds"] + 230)*plan.NS, "wrong owner")
    return ticket


def status(name):
    root, row = package(name)
    if not (root / START).exists():
        return dict(state="UNUSED" if unused(root) else "CONFLICT", name=name)
    ticket = owner(root, name, row)
    case = root / row["case"]
    progress = len(list(case.glob("step-*.json")))
    result = dict(name=name, steps=progress, consumed=True)
    if (root / END).exists():
        end = read(root / END)
        require(end["owner"] == registry.sha(canonical(ticket)), "wrong terminal owner")
        return dict(result, state=end["state"], recorded_only=True)
    try:
        with locked(root):
            state = "INTERRUPTED"
    except BlockingIOError:
        state = "STOP_REQUESTED" if (root / STOP).exists() else "RUNNING"
    return dict(result, state=state)


def stop(name):
    root, row = package(name)
    with locked(root / "vm", wait=True):
        ticket = owner(root, name, row)
        require(not (root / END).exists() and ticket["host"] == host_boot(), "no active VM")
        publish(root / STOP, dict(owner=registry.sha(canonical(ticket)), at=clock()))
    return status(name)


def verify_evidence(name):
    root, row = package(name)
    ticket = owner(root, name, row)
    require(row == registry.match(name) and not (root / STOP).exists(), "wrong VM or cancelled")
    case = row["case"]
    proof = guest.verify(root, case)
    d = root / case
    grant = read(d / "switch-consumed.json")
    received = read(verify(grant["received"]))["at"]
    permit = read(d / "consumed.json")["at"]
    last = read(d / f"step-{proof['steps']-1:08x}.json")["at"]
    require(ticket["start_ns"] <= received <= permit <= last < ticket["end_ns"] and
            proof["archive"] == row["image"] and proof["done"] is (case == "normal"), "outside operation")
    if row["profile"] == "full":
        window = reserve(ticket["start_ns"], ticket["start_ns"])
        observed = window.observe(received, grant["guest_ms"], permit)
        require(last < observed.end, "late progress")
        proof["modeled_spare_ns"] = window.margins()["spare_ns"]
    if (root / END).exists():
        end = read(root / END)
        require(end["owner"] == registry.sha(canonical(ticket)) and end["state"] == "VERIFIED"
                and end["proof"] == registry.sha(canonical(proof)), "outcome differs")
    return proof


def replay(name):
    root, row = package(name)
    require(status(name)["state"] == "VERIFIED", "not a verified terminal operation")
    return verify_evidence(name)


def reserve(opened, now):
    end = opened + plan.BUDGET * plan.NS
    return receiver.Recovery.departure_check(opened, now, end, end)


# Set this in a single-threaded helper before exec. Even a supervisor killed
# before prctl runs is detected by the parent comparison. unshare --kill-child
# in turn owns PID 1 of the private guest namespace.
_PARENT_GUARD = """
import ctypes, os, signal, sys
if (ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) != 0
        or os.getppid() != int(sys.argv[1])):
    os._exit(125)
os.execv('/usr/bin/unshare', sys.argv[2:])
"""


def guarded(argv):
    require(argv[0] == "unshare" and "--kill-child" in argv and "--pid" in argv, "wrong namespace")
    return [sys.executable, "-I", "-S", "-c", _PARENT_GUARD, str(os.getpid()), *argv]


def live(root, ticket):
    require(not os.path.lexists(root / STOP), "cancelled")
    require(clock() < ticket["end_ns"] and host_boot() == ticket["host"], "VM deadline or reboot")


def supervise(root, ticket):
    argv, env, _ = guest.launch(root, ticket["case"])
    src = plan.HERE.parents[2]
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.pathsep.join(map(str, (
        src, src / "scripts/revalidation", src / "scripts/host_tools",
        src.parents[1] / "private/outputs/s22plus-mainline-loader-h0-20261028-1/python-deps"))))
    env["S22_H0_VM_TUPLE"] = ticket["binding"]
    with (root / "guest.log").open("xb") as log:
        live(root, ticket)
        proc = subprocess.Popen(guarded(argv), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        try:
            while proc.poll() is None:
                live(root, ticket)
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
            live(root, ticket)
            require(proc.returncode == 0, "isolated guest failed")
        finally:
            if proc.poll() is None:
                # unshare --kill-child owns a fresh PID namespace including QEMU.
                proc.kill()
                proc.wait()


def run(name):
    root, row = package(name)
    with locked(root):
        require(preflight(name) == (root, row) and unused(root), "unexpected guest")
        now = clock()
        ticket = dict(identity(name, row), start_ns=now, host=host_boot(),
                      end_ns=now+(row["seconds"]+230)*plan.NS)
        publish(root / START, ticket)
        result = dict(owner=registry.sha(canonical(ticket)), state="INCOMPLETE")
        try:
            supervise(root, ticket)
            proof = verify_evidence(name)
            with locked(root / "vm", wait=True):
                terminal = dict(result, state="VERIFIED", proof=registry.sha(canonical(proof)))
                live(root, ticket)
                publish(root / END, terminal)
            return dict(state="VERIFIED", evidence=proof)
        except BaseException as exc:
            with locked(root / "vm", wait=True):
                if not os.path.lexists(root / END):
                    result.update(error=type(exc).__name__)
                    if os.path.lexists(root / STOP):
                        result["state"] = "CANCELLED"
                    publish(root / END, result)
            raise


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="action")
    for action in ("check", "board-rehearse", "vm-run", "status", "vm-stop", "replay", "propose"):
        cmd = sub.add_parser(action)
        cmd.add_argument("name")
        if action == "propose":
            cmd.add_argument("kind", choices=("vm", "board"))
            cmd.add_argument("--case", choices=guest.CASES)
    args = parser.parse_args()
    name = args.name
    if args.action == "propose":
        row = registry.describe(name, args.kind, case=args.case)
        return dict(proposal={name: row}, registered=False)
    if args.action == "board-rehearse":
        from . import transport_lab
        return dict(real_time=False, transport="socketpair", tests=transport_lab.rehearse(name))
    if args.action == "check":
        row = registry.catalog()[name]
        if row["kind"] == "vm":
            _, row = preflight(name)
            return dict(name=name, case=row["case"], seconds=row["seconds"], state="H0_VM_PRECHECKED")
        row = registry.match(name)
        return dict(name=name, modules=len(row["modules"]), seconds=row["seconds"], state="H0_BOARD_MATCH",
                    operational=False, live_admission="NOT_ESTABLISHED")
    return {"vm-run": run, "status": status, "vm-stop": stop, "replay": replay}[args.action](name)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(json.dumps(dict(SCOPE, **cli()), indent=2))
    except Exception as exc:
        print(json.dumps(dict(SCOPE, state="REFUSED_OR_INCOMPLETE", error=type(exc).__name__,
                              reason=str(exc) if type(exc) is ValueError else "inspect local evidence")))
        raise SystemExit(2)
