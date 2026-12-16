"""H0 isolated RAM admission probe. No target transport or recovery actions."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
OUT = SRC.parents[1]/"private/outputs"
ROOT = OUT/"s22plus-v2-soak12h-reg-h0-20261217"
SOAK = SRC/"mainline/s22plus_soak_h0"
sys.path.insert(0, str(HERE.parent/"v2"))
from lab import machine
from lab.files import SCOPE, put, publish, sha, require


def build(folder, user):
    handoff = (SOAK/"twelve/handoff.inc").read_text()
    decoder = handoff[handoff.index("static int command_from"):handoff.index("static void return_owner")]
    put(folder/"credential.inc", decoder.encode())
    binary = folder/"guest"
    cmd = ["aarch64-linux-gnu-gcc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
           "-static", "-I", folder, HERE/"ram_guard_test.c", "-o", binary]
    if user:
        cmd.insert(1, "-DUSER_MODE")
    subprocess.run(cmd, env=dict(PATH="/usr/bin:/bin", TMPDIR=str(folder)), timeout=30, check=True)
    abi = subprocess.check_output(["file", "-b", binary], text=True).strip()
    require("ARM aarch64" in abi and "statically linked" in abi, "ARM64 ABI")
    return binary, abi


def verify(raw, user):
    rows = raw.decode("ascii").splitlines()
    stamps = [int(s.split()[1]) for s in rows if s.startswith("RAM_SWITCH ")]
    require(len(stamps) == 1 and (stamps[0] == 70000 if user else 60000 <= stamps[0] < 105000),
            "promotion outside startup window")
    cases = [s for s in rows if s.startswith(("RAM_CASE", "RAM_DONE", "RAM_FAIL"))]
    require(cases == [f"RAM_CASE {i} {int(i == 0)}" for i in range(22)]+["RAM_DONE 22"],
            "missing phase result or invalid transition")
    return dict(switch_ms=stamps[0], promotions=1, refusals=21, duplicate_promotion=False)


def offline_assets():
    # Separate diskless test platform. Never install or substitute V2 assets.
    home = ROOT/"vmdeps/independent"
    bundle = home/"assets"
    expected = {
        "Image": "be89d978265aed1d56dc97edb5b42d3a452e6bb3a474ec386b0e3eb76ea4a448",
        "qemu-system-aarch64": "93e5fe433083b02c1b894c77c22ee200d02428a5d11ddf3cb534abb465ff03d4",
        "lib/libpmem.so.1": "42404eb68147fa7c997ca804c42cc2f97c951018f063a5f73e9c111b0de52ec3",
        "lib/librdmacm.so.1": "2ad0454633a41af3813630f48ea9d025ae2ef97c03d647287d424a3915c42d0e",
        "lib/libslirp.so.0": "0b6387b6e42a354d5e2921eb5b6f20b739f68634639a0cdf3eefcff0e7755173",
        "lib/libdaxctl.so.1": "a037c5d34f91db014601eb05c45f6c7e7339ff96184cd69c15eca80787d41a18",
        "lib/libndctl.so.6": "3e910e1cf1108864a7d4e3431d047b2b95025e28aa75479b2b65b2566d3fe14e",
    }
    require({str(p.relative_to(bundle)) for p in bundle.rglob("*") if p.is_file()} == set(expected),
            "unexpected standalone VM assets")
    for path, digest in expected.items():
        require((bundle/path).resolve() == bundle/path and sha((bundle/path).read_bytes()) == digest,
                "standalone VM identity")
    return home, expected


def qualify(mode):
    user = mode == "user"
    ROOT.mkdir(mode=0o700, exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(dir=ROOT, prefix="user-" if user else "system-"))
    print(folder.name, flush=True)
    files = [HERE/"ram_guard.h", HERE/"ram_guard_test.c", Path(__file__).resolve(),
             SOAK/"guard.h", SOAK/"twelve/handoff.inc"]
    pins = {str(p.relative_to(SRC)):sha(p.read_bytes()) for p in files}
    binary, abi = build(folder, user)
    assets = None
    log = folder/"serial.log"
    if user:
        # Only the tool, its system libraries and guest are visible.
        cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--as-pid-1",
               "--uid", "0", "--gid", "0", "--ro-bind", "/usr", "/usr",
               "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
               "--proc", "/proc", "--dev", "/dev", "--ro-bind", binary, "/guest",
               "--clearenv", "--", "/usr/bin/qemu-aarch64", "/guest"]
        with log.open("xb") as out:
            subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                           check=True, timeout=20)
    else:
        if mode == "standalone":
            home, assets = offline_assets()
        else:
            home = OUT/"s22plus-platform-v2"
            assets = machine.assets(home)
        put(folder/"ram.cpio", machine.initramfs(binary.read_bytes(), b"RAM"))
        end = machine.boot(home, folder, machine.clock()+115*10**9, lambda: False)
        require(end["reason"] == "EXIT" and end["exit_code"] == 0, "VM exit")
    raw = log.read_bytes()
    result = verify(raw, user)
    require(all(sha((SRC/p).read_bytes()) == h for p, h in pins.items()), "source drift")
    publish(folder/"qualification.json", dict(SCOPE, **result, mode=mode, user_mode=user, assets=assets,
            source=pins, abi=abi, executable=sha(binary.read_bytes()), raw=sha(raw)))
    print(abi, result)


if __name__ == "__main__":
    if sys.argv[1:] not in (["system"], ["user"], ["standalone"]):
        raise SystemExit("choose system, standalone or user")
    os.umask(0o077)
    qualify(sys.argv[1])
