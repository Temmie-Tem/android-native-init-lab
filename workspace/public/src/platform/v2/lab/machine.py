"""ARM64 build and fixed QEMU transport. No networking, drives or device passthrough."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time

from .plan import limits, REGISTRY, SERIAL_BOUND
from .files import SOURCE, direct, fingerprint, load, mkdir, put, read, require, sha, sync

PINS = SOURCE / "targets/arm64-virt.json"
LIBS = ("libpmem.so.1", "libfdt.so.1", "librdmacm.so.1", "libslirp.so.0", "libndctl.so.6", "libdaxctl.so.1")
QEMU = "qemu-system-aarch64"


def inventory():
    pins = read(PINS)
    require(pins["schema"] == "arm64-virt-assets-v2" and set(pins["libraries"]) == set(LIBS),
            "unexpected emulator bundle")
    return {QEMU: pins["emulator"], "Image": pins["kernel"], **pins["libraries"]}


def checked(path, expected):
    data = load(path, 128 << 20)
    require(sha(data) == expected, "asset digest differs: "+path.name)
    return data


def install(home, kernel, sysroot):
    """Copy only predeclared artifacts to a V2-owned directory, never link to donor scripts."""
    src = {"Image": kernel, QEMU: sysroot/"usr/bin"/QEMU}
    src.update({name: sysroot/"usr/lib/x86_64-linux-gnu"/name for name in LIBS})
    data = {key: checked(src[key].resolve(strict=True), expected) for key, expected in inventory().items()}
    direct(home).mkdir(mode=0o700, exist_ok=True)
    sync(home.parent)
    path = home/"assets"
    mkdir(path)
    mkdir(path/"lib")
    for key, body in data.items():
        put((path/"lib" if key in LIBS else path)/key, body, 0o500 if key == QEMU else 0o400)
    return assets(home)


def assets(home):
    directory = home/"assets"
    for key, expected in inventory().items():
        checked((directory/"lib" if key in LIBS else directory)/key, expected)
    require({f.name for f in (directory/"lib").iterdir()} == set(LIBS), "unexpected library")
    return fingerprint(read(PINS))


def build(binary):
    guest = SOURCE/"guest"
    source = [guest/"init.c", guest/"work.c"]
    with tempfile.TemporaryDirectory(dir=binary.parent) as scratch:
        output = Path(scratch)/"probe"
        env = {"LANG": "C", "PATH": "/usr/bin:/bin", "TMPDIR": scratch}
        subprocess.run(["/usr/bin/aarch64-linux-gnu-gcc", "-O2", "-static", "-std=gnu11",
                        f"-DLAB_MAX_SECONDS={limits(read(REGISTRY))}U",
                        "-Wall", "-Wextra", "-Werror", *source, "-o", output], check=True,
                       env=env, timeout=45, stdin=subprocess.DEVNULL)
        description = subprocess.check_output(["/usr/bin/file", "-b", output], env=env, timeout=10)
        require(b"ARM aarch64" in description and b"statically linked" in description, "unexpected ABI")
        blob = load(output)
        require(blob[:6] == b"\x7fELF\x02\x01" and blob[18:20] == b"\xb7\x00", "not ARM64")
        put(binary, blob)
        return sha(blob)


def initramfs(binary, request):
    """Uncompressed newc. Only /init, its bounded input and a virtual serial device."""
    raw = bytearray()
    for ino, (name, mode, major, minor, body) in enumerate((
            (b"serial", 0o20600, 204, 64, b""), (b"study", 0o100400, 0, 0, request),
            (b"init", 0o100500, 0, 0, binary), (b"TRAILER!!!", 0, 0, 0, b"")), 1):
        fields = (ino, mode, 0, 0, 1, 0, len(body), 0, 0, major, minor, len(name)+1, 0)
        raw += b"070701" + b"".join(b"%08x" % x for x in fields) + name + b"\0"
        raw += bytes(-len(raw) % 4)
        raw += body
        raw += bytes(-len(raw) % 4)
    return bytes(raw)


def command(home, ram):
    directory = home/"assets"
    return [str(directory/QEMU), "-machine", "virt,gic-version=3,virtualization=on",
            "-smp", "2", "-cpu", "cortex-a76", "-m", "512", "-nodefaults", "-no-reboot",
            "-display", "none", "-monitor", "none", "-nic", "none", "-serial", "stdio",
            "-kernel", str(directory/"Image"), "-initrd", str(ram)]


def clock():
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


# Use a short isolated child between fork and exec. No inherited code or Python paths.
# Check that the supervisor did not exit just before PR_SET_PDEATHSIG.
BIND = """
import os, sys, ctypes, signal
if ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0) != 0 or os.getppid()!=int(sys.argv[1]):
    os._exit(125)
os.execve(sys.argv[3],sys.argv[3:],dict(LANG="C",LD_LIBRARY_PATH=sys.argv[2]))
"""


def boot(home, folder, until, cancelled):
    argv = command(home, folder/"ram.cpio")
    wrapper = [sys.executable, "-I", "-S", "-c", BIND, str(os.getpid()), str(home/"assets/lib"), *argv]
    require(clock() < until and not cancelled(), "stopped before emulator")
    with (folder/"serial.log").open("xb", buffering=0) as log:
        proc = subprocess.Popen(wrapper, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                env={"LANG": "C"}, close_fds=True)
        reason = "EXIT"
        try:
            while True:
                if cancelled():
                    reason = "CANCELLED"
                elif clock() >= until:
                    reason = "TIMEOUT"
                elif os.fstat(log.fileno()).st_size > SERIAL_BOUND:
                    reason = "OVERFLOW"
                elif proc.poll() is not None:
                    break
                else:
                    time.sleep(0.05)
                    continue
                break
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            os.fsync(log.fileno())
    return dict(reason=reason, exit_code=proc.returncode, ended=clock())
