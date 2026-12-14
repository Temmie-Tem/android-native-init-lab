"""Short ARM64 rehearsal. Only virtual taps in a private network namespace.
No phone controls or usable firmware. No host disks are attached to QEMU.
"""
import functools
import gzip
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time
import uuid

if __package__:
    from . import rehearse as model
else:
    import rehearse as model

SRC = model.HERE.parents[1]
sys.path[:0] = [str(SRC), str(SRC / "scripts/revalidation"), str(SRC / "scripts/host_tools")]
from mainline.s22plus_wdt_h0 import watchdog_owner as http

ROOT_IMAGE = model.PRIOR / "s22plus-pair-service-h0-20261206/board-vm-t__bvnf6/working.ext4"
LIB = "/usr/lib/aarch64-linux-gnu/"
FILES = (
    ("/usr/sbin/lighttpd", "lighttpd", "4fc4330bbd3dd9284cfe2e5990bba790833340f1d2510f1fcd5dae7bf2aa46ea"),
    (LIB+"libc.so.6", "lib/libc.so.6", "70fa4c4cf57eabeb96097cce47582d02379c4cd1de3db3e98ade4dd7089a1b13"),
    (LIB+"ld-linux-aarch64.so.1", "lib/ld-linux-aarch64.so.1", "1b882eddacd494b060413a8aa4f0a4754ee3f84775e68cecbf8a86092b59cca6"),
    (LIB+"libnettle.so.8.10", "lib/libnettle.so.8", "81f40d719e01fc7241e60eb8295aca2109cb15197c9080fa6d26175f6defc897"),
    (LIB+"libpcre2-8.so.0.14.0", "lib/libpcre2-8.so.0", "97b4e0f33829849a806c2d322f2febcd06c0cd5b22bff8c9422bf238ec265f75"),
)
CONFIG = b'''server.document-root = "/www"
server.bind = "@LAN@"
server.port = 8080
server.max-fds = 128
server.upload-dirs = ( "/tmp" )
server.event-handler = "linux-sysepoll"
mimetype.assign = ( ".bin" => "application/octet-stream" )
'''


@functools.cache
def network():
    # Pinned lab-only TAP fixture, not a candidate LAN plan or host interface.
    path = model.PRIOR / "s22plus-nine-hour-soak-h0-20261214/isolated-net.json"
    return json.loads(model.checked(path, "1183d028db92a43613bf164ace46966629aec50d40d63c7f5a0c5b4026e66267"))


def lan_args():
    net = network()
    return net["lan_device"], net["lan_host"], "aptlan0"


CASES = {"C": "CONTROL_OR_TIMER", "U": "BAD_SENDER", "V": "CONTROL_OR_TIMER",
         "L": "CONTROL_OR_TIMER", "A": "INVALID_STEP", "R": "BAD_PULSE",
         "F": "CONTROL_OR_TIMER", "T": "CONTROL_OR_TIMER", "S": "CONTROL_OR_TIMER",
         "H": "CONTROL_OR_TIMER", "N": "END_REQUEST", "X": "CONTROL_OR_TIMER", "D": "CONTROL_OR_TIMER", "B": "END_REQUEST"}
WORK = {"D": "CONTROL_FAIL", "H": "CONTROL_FAIL", "B": "NORMAL", "F": "WORKER_EXPIRED", "T": "THERMAL_FIXTURE", "S": "CONTROL_FAIL", "N": "NORMAL"}


def check(value, message):
    if not value:
        raise ValueError(message)


def sources(tmp):
    header = tmp / "guard.h"
    header.write_bytes((model.HERE / "guard.h").read_bytes())
    source = tmp / "preflight.c"
    definitions = "".join(f'#define FIXTURE_{k.upper()} "{v}"\n' for k,v in network().items())
    source.write_text(definitions+'#line 1\n'+(model.HERE / "preflight.c").read_text())
    return source


def meter_case(out):
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        sources(tmp)
        src = tmp / "meter_wait.c"
        src.write_bytes((model.HERE / "meter_wait.c").read_bytes())
        binary = tmp / "probe"
        model.compile_arm(src, binary)
        lines = model.system_vm(tmp, binary)
        check(len(lines)==3 and lines[-1]=="N9 end","Incomplete delay test")
        for row, kind, expected in zip(lines[:2], ("blocking","async"), ("11","0")):
            label, case, mode, gap, code = row.split()
            check((label,case,mode,code)==("N9","wait",kind,expected),"Unexpected worker status")
            check(int(gap)>=901 if kind=="blocking" else 0<int(gap)<700, "Delay bound")
        out.mkdir(mode=0o700, exist_ok=False)
        (out/"result.txt").write_text("\n".join(lines)+"\n")
        print(*lines,sep="\n")


def binary_files(tmp):
    binary = tmp / "init"
    model.compile_arm(sources(tmp), binary)
    contents = {"init": binary.read_bytes()}
    for i, (source, path, digest) in enumerate(FILES):
        out = tmp / f"elf{i}"
        subprocess.run(["debugfs", "-R", f"dump {source} {out.name}", ROOT_IMAGE],
                       check=True, timeout=8, cwd=tmp, stdin=subprocess.DEVNULL,
                       capture_output=True)
        contents[path] = model.checked(out, digest)
    return contents


def pack(files, mode):
    check(mode in CASES, "Unknown fixture")
    entries = [(p, 0o40755, 0, 0, b"") for p in ("dev", "proc", "lib", "www", "tmp")]
    entries.extend([("fixture-console", 0o20600, 204, 64, b""),
                    ("dev/null", 0o20666, 1, 3, b""), ("dev/urandom", 0o20666, 1, 9, b""),
                    ("server.conf", 0o100444, 0, 0, CONFIG.replace(b"@LAN@",network()["lan_device"].encode())),
                    ("fixture-mode", 0o100400, 0, 0, mode.encode())])
    entries.extend((path, 0o100755, 0, 0, data) for path, data in files.items())
    entries.append(("TRAILER!!!", 0, 0, 0, b""))
    archive = bytearray()
    for i, (name, perm, major, minor, value) in enumerate(entries, 1):
        fields = (i, perm, 0, 0, 1, 0, len(value), 0, 0, major, minor, len(name)+1, 0)
        archive.extend(b"070701" + b"".join(b"%08x" % n for n in fields))
        archive.extend(name.encode() + b"\x00")
        archive.extend(bytes(-len(archive) % 4))
        archive.extend(value)
        archive.extend(bytes(-len(archive) % 4))
    return gzip.compress(bytes(archive), compresslevel=1, mtime=0)


def isolated():
    check(os.geteuid() == 0 and os.readlink("/proc/self/ns/net") != os.environ["OLD_NET"]
          and os.readlink("/proc/self/ns/user") != os.environ["OLD_USER"], "Need isolation")
    check(socket.if_nameindex() == [(1, "lo")], "Non-empty network namespace")
    def ip(*args):
        subprocess.run(["ip", *args], check=True, timeout=3)
    ip("link", "set", "lo", "up")
    for dev, addr in [("aptlan0", network()["lan_host"]+"/24"), ("vmusb0", network()["ctl_host"]+"/30")]:
        ip("tuntap", "add", "mode", "tap", "name", dev)
        ip("address", "add", addr, "dev", dev)
        ip("link", "set", dev, "up")
    check(Path("/proc/sys/net/ipv4/ip_forward").read_text().strip()=="0" and
          not subprocess.check_output(["ip", "route", "show", "default"]),
          "Guest network must have no forwarding or default route")


def launch(ram, stream):
    args = [model.EMULATOR, "-machine", "virt,gic-version=3,virtualization=on",
            "-cpu", "cortex-a76", "-smp", "6", "-m", "512", "-nodefaults",
            "-display", "none", "-monitor", "none", "-no-reboot", "-serial", "stdio",
            "-kernel", model.KERNEL, "-initrd", ram, "-device", "virtio-rng-device"]
    for role, dev, tail in (("lan","aptlan0","01"), ("ctl","vmusb0","02")):
        args.extend(["-netdev", f"tap,id={role},ifname={dev},script=no,downscript=no",
                     "-device", f"virtio-net-device,netdev={role},mac={network()['synthetic_prefix']}:{tail}"])
    return subprocess.Popen(args, env=dict(LD_LIBRARY_PATH=str(model.VIRT / "usr/lib/x86_64-linux-gnu"),
                            LANG="C"), stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)


def consume(path, boot):
    try:
        stream = path.open("xb")
    except FileExistsError:
        return False
    with stream:
        stream.write(hashlib.sha256(boot).digest())
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return True


def serial(log):
    text = log.read_bytes().decode(errors="replace").splitlines()
    check(not any("P9 ERROR" in s for s in text), str(text[-4:]))
    return [s for s in text if s.startswith("P9 ")]


def sample_web(boot, finish, stop, path):
    index = socket.if_nametoindex(lan_args()[2])
    digest = hashlib.sha256(boot+b"\n"+b"Z"*(65536-37)).digest()
    def guard():
        check(not stop.is_set() and time.monotonic() < finish, "No live observer")
    with path.open("xb") as stream:
        while time.monotonic()+2 < finish:
            guard()

            record = http._fixed_web(*lan_args(), index, digest, guard, prefix=True)
            stream.write(record)
            stream.flush()
            earliest = http.LAN_ROW.unpack(record)[0] + 250_000_000
            if stop.wait(max(0, (earliest-http.clock())/1e9)):
                break


def run_case(folder, tmp, files, mode, intent):
    import concurrent.futures
    import threading
    folder.mkdir(mode=0o700)
    ram = tmp / "guest.gz"
    # Re-entry is a fresh VM boot with exactly the same bytes as the first trial.
    image = pack(files, {"X": "N", "H": "S", "D": "B"}.get(mode, mode))
    ram.write_bytes(image)
    ident = hashlib.sha256(image).hexdigest()
    if mode=="X":
        previous = json.loads((folder.parent/"N/result.json").read_bytes())
        check(previous["initrd_sha256"]==ident, "Different re-entry image")
    log = folder / "serial.txt"
    web = folder / "web.bin"
    stop = threading.Event()
    with socket.socket() as listener, log.open("xb") as stream:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"vmusb0\0")
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((network()["ctl_host"], 47649))
        listener.listen(1)
        listener.settimeout(.1)
        proc = launch(ram, stream)
        try:
            start = time.monotonic()
            while True:
                serial(log)
                check(proc.poll() is None and time.monotonic() < start+(83 if mode in ("B","D") else 22), "Guest start failed")
                try:
                    conn, peer = listener.accept()
                    break
                except TimeoutError:
                    pass
            with conn, concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                conn.settimeout(2)
                boot = conn.recv(36, socket.MSG_WAITALL)
                check(peer[0]==network()["ctl_device"] and str(uuid.UUID(boot.decode())).encode()==boot,
                      "Bad synthetic guest identity")
                allowed = consume(intent, boot)
                check(allowed == (mode!="X"), "Duplicate fixture or missing initial consumption")
                if not allowed:
                    check(intent.read_bytes()!=hashlib.sha256(boot).digest(), "Same guest")
                # Validate the pinned service and the boot body before lowering the short timer.
                expected = hashlib.sha256(boot+b"\n"+b"Z"*(65536-37)).digest()
                if mode in WORK:
                    time.sleep(.4)
                    http._fixed_web(*lan_args(), socket.if_nametoindex(lan_args()[2]), expected, lambda: None, prefix=True)
                sent = time.monotonic()
                conn.sendall(b"Y" if allowed else b"X")
                conn.settimeout(.1)
                seconds = {"N":90, "B":1300}.get(mode, 0)
                late_loss = False
                disconnected = False
                seq = 2
                task = None
                try:
                    while True:
                        lines = serial(log)
                        now = time.monotonic()
                        check(proc.poll() is None and now-sent < (790 if mode=="D" else seconds+16 if seconds else 18),
                              "Guest outcome timeout")
                        if task is None and seconds and "P9 switched" in lines:
                            task = pool.submit(sample_web, boot, sent+seconds-1, stop, web)
                        if task is not None and task.done():
                            task.result()
                        if any(s.startswith("P9 guardian ") for s in lines) and (
                                mode not in WORK or any(s.startswith("P9 work ") for s in lines)):
                            break
                        try:
                            raw = conn.recv(4, socket.MSG_PEEK)
                        except TimeoutError:
                            continue
                        if not raw:
                            time.sleep(.03)
                            continue
                        if len(raw)<4:
                            continue
                        check(conn.recv(4, socket.MSG_WAITALL)==struct.pack(">I",seq),
                              "Control sequence mismatch")
                        if mode=="D" and seq==155:
                            check(not late_loss and now-sent>=769, "Early interruption")
                            # Withhold this response while keeping the socket open.
                            late_loss = True
                            continue
                        if mode=="H" and seq==3:
                            conn.shutdown(socket.SHUT_RDWR)
                            disconnected = True
                            continue
                        conn.sendall(struct.pack(">I", seq if mode!="S" else seq+1))
                        seq += 1
                finally:
                    stop.set()
                if task is not None:
                    task.result()
            check(late_loss == (mode=="D"), "No delayed response exercised")
            check(disconnected == (mode=="H"), "Control interruption not exercised")
            result = evaluate(mode, lines, boot, web, seq, now-sent)
            result["initrd_sha256"] = ident
            (folder / "result.json").write_text(json.dumps(result, indent=2)+"\n")
            print(mode, result, flush=True)
            return result
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=8)


def evaluate(mode, lines, boot, web, seq, elapsed):
    timers = [s for s in lines if s.startswith("P9 timer ")]
    check(timers==["P9 timer "+str(i) for i in range(8)], "Missing timer checks")
    check(not any(s.startswith("P9 ERROR") for s in lines), "Guest error")
    guard, = [s.split() for s in lines if s.startswith("P9 guardian ")]
    check(guard[2] == CASES[mode], "Wrong terminal outcome")
    check(lines.count("P9 early")==1 and lines.count("P9 refused")==int(mode=="X") and
          lines.count("P9 verified")==int(mode not in "CUX") and
          lines.count("P9 switched")==int(mode not in "CVUX"), "Wrong handoff phases")
    phases = [s for s in lines if s in ("P9 early","P9 verified","P9 switched","P9 refused")]
    check(phases == sorted(phases, key=("P9 early","P9 verified","P9 switched","P9 refused").index),
          "Reordered timer handoff")
    if mode in "VL":
        check(7.9<=elapsed<10, "Stall did not trigger the short control deadline")
    work = [s.split() for s in lines if s.startswith("P9 work ")]
    check(len(work)==int(mode in WORK), "Unexpected worker state")
    result = dict(guardian=guard[2], elapsed_s=round(elapsed,3), control_responses=seq-2,
                  consumed=mode!="X", work="none", real_hardware=False)
    if work:
        w, = work
        check(w[2]==WORK[mode] and int(w[4])>0, "Unexpected work result")
        result.update(work=w[2], worker_ms=int(w[3]), failed_workers=int(w[6]))
    if mode=="H":
        check(seq==3 and 10000<=result["worker_ms"]<10700, "No control drop after first response")
    if mode=="D":
        marks = [s.split() for s in lines if s.startswith("P9 progress ")]
        check(len(marks)==1 and marks[0][2]=="154" and int(marks[0][3])>825000 and
              seq==155 and 772000<=result["worker_ms"]<776000 and
              result["failed_workers"]>0 and int(guard[3])>830000,
              "Loss after the old fallback was not exercised")
    if mode=="F":
        check(result["failed_workers"]>0, "Workers failed to expire")
    if mode in ("N", "B"):
        seconds = 90 if mode=="N" else 1300
        check(seconds*1000<=result["worker_ms"]<seconds*1000+500 and seq==seconds//5+1
              and not result["failed_workers"] and int(w[5])==seq, "Short CPU trial")
        meters = [list(map(int,s.split()[2:])) for s in lines if s.startswith("P9 meter ")]
        check([r[0] for r in meters]==list(range(1,seconds//60+1)), "Gauge slots")
        previous = [0]*4
        for row in meters:
            check(len(row)==5 and all(b>a for a,b in zip(previous,row[1:])), "Worker progress")
            previous = row[1:]
        if mode=="B":
            marks = [s.split() for s in lines if s.startswith("P9 progress ")]
            check([int(m[2]) for m in marks]==[154,255,256,257] and
                  all(int(a[3])<int(b[3]) for a,b in zip(marks, marks[1:])), "Step rollover")
            check(int(guard[3])>825000 and seq-2>256, "Old bound not exercised")
        rows = list(http.LAN_ROW.iter_unpack(web.read_bytes()))
        digest = hashlib.sha256(boot+b"\n"+b"Z"*(65536-37)).digest()
        check(all(a<b<c<a+2_000_000_000 and port and d==digest for a,b,c,port,d in rows),
              "Different payload or timing")
        check(len(rows)>0 and rows[-1][2]-rows[0][0]>=(seconds-5)*1_000_000_000 and
              all(a[0]+250_000_000<=b[0] and a[2]<=b[0]<a[2]+1_000_000_000 for a,b in zip(rows, rows[1:])),
              "HTTP interval interrupted")
        result.update(bodies=len(rows), body_bytes=len(rows)*65536,
                      web_s=round((rows[-1][2]-rows[0][0])/1e9,3))
    return result


def suite(out, selected):
    isolated()
    model.checked(model.KERNEL, "3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c")
    model.checked(model.EMULATOR, "15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    out.mkdir(mode=0o700, exist_ok=False)
    results = {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        files = binary_files(tmp)
        check(selected in ("B", "D", "".join(CASES)[:-2]), "Invalid VM suite")
        for mode in selected:
            intent = out / ("fixture-" + ("N" if mode=="X" else mode))
            results[mode] = run_case(out/mode, tmp, files, mode, intent)
    (out/"results.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__ == "__main__":
    if len(sys.argv)==3 and sys.argv[2]=="meter":
        meter_case(Path(sys.argv[1]))
    elif sys.argv[1:2] == ["--guest-suite"]:
        suite(Path(sys.argv[2]), sys.argv[3])
    else:
        if len(sys.argv) not in (2,3) or (len(sys.argv)==3 and sys.argv[2] not in ("short","boundary","late")):
            raise SystemExit("Expected a fresh result directory and optional short, boundary, late or meter")
        selected = {"short": "".join(CASES)[:-2], "boundary": "B", "late": "D"}.get(
            sys.argv[2] if len(sys.argv)==3 else "short")
        os.umask(0o077)
        env = dict(os.environ, OLD_NET=os.readlink("/proc/self/ns/net"),
                   OLD_USER=os.readlink("/proc/self/ns/user"))
        subprocess.run(["unshare", "--user", "--map-root-user", "--net", "--mount",
                        "--pid", "--fork", "--mount-proc", sys.executable,
                        str(Path(__file__).resolve()), "--guest-suite", sys.argv[1],
                        selected], env=env, check=True, timeout=1720)
