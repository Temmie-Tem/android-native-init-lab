"""Real ARM64 reader with synthetic sysfs in a diskless virt machine."""
from pathlib import Path
import secrets
import subprocess
from lab import machine
from lab.files import load, mkdir, put, publish, read, require, sha

HERE = Path(__file__).resolve().parent
CASES = {"missing": (1, 0), "duplicate": (1, 0), "malformed": (2, 0),
         "unit": (3, 0), "warm": (4, 0), "hot": (4, 2), "gap": (5, 2), "full": (0, 901)}
LABELS = ("cpu0 cpu1 cpu2 cpu3 cpu4-top cpu4-bottom cpu5-top cpu5-bottom cpu6-top "
          "cpu6-bottom cpu7-top cpu7-middle cpu7-bottom cpuss0 cpuss1 cpuss3 cpuss4").split()
FREQ = [300000, 300000, 1804800, 710400, 710400, 2496000, 844800, 844800, 2995200]


def fixture(case):
    require(case in CASES, "unknown test")
    files = {}
    for i, name in enumerate(LABELS + (["cpu0"] if case == "duplicate" else [])):
        if case == "missing" and i == 9:
            continue
        z = f"sys/class/thermal/thermal_zone{i}"
        files[z+"/type"] = name+"-thermal"
        files[z+"/temp"] = str(36000+i*100)
    if case in ("malformed", "warm"):
        files["sys/class/thermal/thermal_zone16/temp"] = "45000" if case == "warm" else "35000x"
    for i, (cpu, group) in enumerate(zip((0, 4, 7), ("0 1 2 3", "4 5 6", "7"))):
        root = f"sys/devices/system/cpu/cpu{cpu}/cpufreq/"
        files[root+"related_cpus"] = group
        files[root+"scaling_driver"] = "qcom-cpufreq-hw"
        files[root+"scaling_governor"] = "schedutil"
        for j, key in enumerate(("scaling_cur_freq", "cpuinfo_cur_freq", "scaling_max_freq")):
            files[root+key] = str(FREQ[i*3+j])
    if case == "unit":
        files[root+"cpuinfo_cur_freq"] = "844800000"
    dirs = {str(p) for f in files for p in Path(f).parents if str(p) != "."}
    data = bytearray()
    # The Linux initramfs reader accepts concatenated newc archives.
    for n, name in enumerate(sorted(dirs)+sorted(files)+["TRAILER!!!"], 16):
        body = (files[name]+"\n").encode() if name in files else b""
        mode = 0o40700 if name in dirs else (0o100600 if body else 0)
        fields = (n, mode, 0, 0, 1, 0, len(body), 0, 0, 0, 0, len(name)+1, 0)
        data += b"070701"+b"".join(b"%08x" % x for x in fields)+name.encode()+b"\0"
        data += bytes(-len(data) % 4)
        data += body
        data += bytes(-len(data) % 4)
    return bytes(data)


def sources():
    return {name: sha(load(HERE/name)) for name in ("meter.h", "meter.c", "virt.c", "virt.py")}


def build(directory):
    env = dict(PATH="/usr/bin:/bin", LANG="C", TMPDIR=str(directory))
    obj, exe = directory/"meter.o", directory/"init"
    for args in (["-c", HERE/"meter.c", "-o", obj], ["-static", HERE/"virt.c", obj, "-o", exe]):
        subprocess.run(["/usr/bin/aarch64-linux-gnu-gcc", "-O2", "-std=gnu11",
                        "-Wall", "-Wextra", "-Werror", *args], check=True, timeout=45, env=env)
    for p in (obj, exe):
        b = load(p)
        require(b[:6] == b"\x7fELF\x02\x01" and b[18:20] == b"\xb7\x00", "wrong ELF")
    return load(exe)


def parse(log, case, token):
    lines = log.replace(b"\r\n", b"\n").decode("ascii").splitlines()
    err, n = CASES[case]
    require(len(lines) == n+2 and lines[0] == f"BEGIN {token} {case}" and
            lines[-1] == f"END {token} {err} {n}", "unexpected VM terminal: "+case)
    times = []
    for i, line in enumerate(lines[1:-1]):
        ms = int(line.split()[2])
        want = ["READ", i+1, ms, *range(36000, 37700, 100)]
        if i % 50 == 0:
            want += FREQ
        require(line == " ".join(map(str, want)) and ms > 0 and
                (not times or (0 < ms-times[-1] < 750 and abs(ms-times[0]-i*200) < 200)),
                "VM stream or timing mismatch")
        times.append(ms)
    return dict(samples=n, fault=err, elapsed_ms=times[-1]-times[0] if times else 0,
                max_gap_ms=max((b-a for a, b in zip(times, times[1:])), default=0), serial=sha(log))


def ram(exe, case, token):
    return fixture(case)+machine.initramfs(exe, f"V2 {token} {case}\n".encode())


def run(home, directory):
    mkdir(directory)
    inputs = dict(source=sources(), assets=machine.assets(home), nonce=secrets.token_hex(16))
    publish(directory/"inputs.json", inputs)
    exe = build(directory)
    for case in CASES:
        d = directory/case
        mkdir(d)
        put(d/"ram.cpio", ram(exe, case, inputs["nonce"]))
        start = machine.clock()
        limit = start+(210 if case == "full" else 30)*10**9
        result = machine.boot(home, d, limit, lambda: False)
        publish(d/"exit.json", dict(start=start, case=case, nonce=inputs["nonce"],
                                    ram=sha(load(d/"ram.cpio")), serial=sha(load(d/"serial.log")), **result))
        check(d, case, inputs["nonce"], exe)
    summary = replay(home, directory)
    publish(directory/"verified.json", summary)
    return summary


def check(d, case, nonce, exe):
    result = read(d/"exit.json")
    require(result["reason"] == "EXIT" and type(result["exit_code"]) is int and
            result["exit_code"] == 0 and all(type(result[k]) is int and result[k] > 0
                                            for k in ("start", "ended")), "VM exit")
    elapsed = result["ended"]-result["start"]
    require(0 < elapsed < (210 if case == "full" else 30)*10**9 and
            result["case"] == case and result["nonce"] == nonce, "VM exit identity or deadline")
    archive = load(d/"ram.cpio")
    require(archive == ram(exe, case, nonce) and sha(archive) == result["ram"], "VM initramfs changed")
    raw = load(d/"serial.log")
    sample = parse(raw, case, nonce)
    require(sample["serial"] == result["serial"] and
            elapsed >= (sample["elapsed_ms"] + (1000 if case == "gap" else 0))*10**6,
            "serial or host duration mismatch")
    return dict(**sample, host_ns=elapsed, exit_sha256=sha(load(d/"exit.json")))


def replay(home, directory):
    record = read(directory/"inputs.json")
    require(record["source"] == sources() and record["assets"] == machine.assets(home),
            "VM dependencies changed")
    exe = load(directory/"init")
    return dict(scope="SYNTHETIC_SYSFS", device_authority=False, inputs=record,
                object_sha256=sha(load(directory/"meter.o")), guest_sha256=sha(exe),
                cases={c: check(directory/c, c, record["nonce"], exe) for c in CASES})
