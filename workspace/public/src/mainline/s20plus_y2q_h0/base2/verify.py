"""Check release evidence against the retained y2q inputs without printing private fields."""
import hashlib
import io
import tarfile
import json
from pathlib import Path
import re
import subprocess as sp
import os

from build2 import D, HERE, PINS, paths, sha, read, ref
from fixtures import EXTRA, check

def load(f):
    return json.loads(f.read_bytes())


def dt(tree, *args):
    return sp.check_output(["fdtget", *args[:1], tree, *args[1:]], stderr=sp.PIPE, text=True).split()


def numbers(tree, node, field):
    return list(map(int, dt(tree, "-tu", node, field)))


def board(i, failed):
    folder = D/f"release-handoff/board-{i}"
    stock, out = folder/"in.dtb", folder/"output.dtb"
    cp = next(node for node in dt(stock, "-l", "/soc") if node.startswith("qcom,cpufreq-hw"))
    notify = numbers(stock, "/soc/"+cp+"/cpu7-notify", "phandle")[0]
    for n in range(8):
        zone = f"/soc/thermal-zones/cpu-1-{n}-step"
        trip = f"{zone}/trips/cpufreq-1{n}-config"
        assert numbers(stock, trip, "temperature") == [75000]
        assert numbers(stock, trip, "hysteresis") == [5000]
        assert numbers(stock, zone+"/cooling-maps/cpufreq_cdev", "cooling-device")[0] == notify
        assert numbers(stock, zone+"/cooling-maps/cpufreq_cdev", "trip") == numbers(stock, trip, "phandle")
        assert numbers(stock, f"{zone}/trips/cpu1{n}-config", "temperature") == [110000]
    assert sum(numbers(out, "/reserved-memory/"+n, "size")[1] for n in failed) == 448 << 20
    for name in failed:
        props = dt(out, "-p", "/reserved-memory/"+name)
        assert "reusable" in props and "no-map" not in props and "reg" not in props
        assert dt(out, "-ts", "/reserved-memory/"+name, "compatible") == ["shared-dma-pool"]
    camera = "/reserved-memory/camera_mem_region"
    assert set(dt(out, "-p", camera)) == {"size", "alignment", "alloc-ranges", "rbin_size", "ion,recyclable"}
    for prop, values in {"size": [0, 1 << 30], "alignment": [0, 32 << 20],
                         "alloc-ranges": [1, 1 << 31, 0, 1 << 31], "rbin_size": [800 << 20]}.items():
        assert numbers(out, camera, prop) == numbers(stock, camera, prop) == values
    assert numbers(out, "/reserved-memory/mailbox_region", "size") == [0, 128 << 10]
    assert dt(out, "-ts", "/chosen", "bootargs") == ["rdinit=/init", "cpuidle.off=1"]
    assert dt(out, "-ts", "/", "compatible") == ["samsung,y2q", "qcom,sm8250"]
    cpus = [x for x in dt(out, "-l", "/cpus") if x.startswith("cpu@")]
    block = "/soc@0/cpufreq@18591000"
    assert "qcom,sm8250-cpufreq-epss" in dt(out, "-ts", block, "compatible")
    controller, = numbers(out, block, "phandle")
    assert len(cpus) == 8
    for idx, cpu in enumerate(cpus):
        domain = 0 if idx < 4 else 1 if idx < 7 else 2
        assert numbers(out, "/cpus/"+cpu, "qcom,freq-domain") == [controller, domain]
        opp = "/opp-table-cpu"+str((0, 4, 7)[domain])
        assert numbers(out, "/cpus/"+cpu, "operating-points-v2") == numbers(out, opp, "phandle")
        assert len(dt(out, "-l", opp)) == (17, 18, 20)[domain]
    sensors = [z for z in dt(out, "-l", "/thermal-zones") if z.startswith(("cpu", "cluster"))]
    ph, = numbers(out, "/soc@0/thermal-sensor@c263000", "phandle")
    assert sorted(numbers(out, "/thermal-zones/"+z, "thermal-sensors") for z in sensors) == [
        [ph, j] for j in range(1, 15)]


def hardware_inputs():
    saved = D.parents[1]/"inputs-run6"
    log = (saved/"dmesg.txt").read_text()
    assert "failed to set PC mode: -3" in log and "OSI mode supported" in log
    assert re.search(r"MemTotal:\s+10619680 kB", (saved/"meminfo.txt").read_text())
    assert re.search(r"0x0*1c0000000\.\.0x0*1ffffffff \(1048576 KiB\) map non-reusable camera_mem_region", log)
    assert not re.search("tsens|dcvsh|cpufreq", (saved/"irq.txt").read_text(), re.I)
    cpu = (saved/"cpu.txt").read_text()
    assert len(re.findall(r"CPU variant\s*:\s*0x1\s*CPU part\s*:\s*0xd0d\s*CPU revision\s*:\s*0", cpu)) == 4
    failed = set(re.findall(r"node (\S+) compatible matching fail", log))
    pairs = re.findall(r"(\S+) \(0x[0-9a-f]+--0x[0-9a-f]+\) overlaps with (\S+) \(", log)
    assert len(failed) == 11 and len(pairs) == log.count("OVERLAP DETECTED") == 10
    assert {n for pair in pairs for n in pair} == failed
    for i in range(6):
        board(i, failed)
    print("Six stock trip maps, six compositions, 11 released pools and 10 overlap pairs checked.")


def rollback():
    record = load(D/"packaged/pair.json")["archives"]["rollback"]
    path = Path(record["ap"]["path"]).resolve(strict=True)
    assert path.is_relative_to(D.parents[1])
    ap = path.read_bytes()
    assert ap[-41:] == hashlib.md5(ap[:-41]).hexdigest().encode() + b"  AP.tar\n"
    with tarfile.open(fileobj=io.BytesIO(ap[:-41]), mode="r:") as package:
        member, = package.getmembers()
        assert member.isfile() and member.name == record["only_member"]["name"] == "boot.img.lz4"
        assert not any(ap[package.offset:-41])
        frame = package.extractfile(member).read()
    boot = sp.check_output(["lz4", "-dc"], input=frame)
    assert len(boot) == 64 << 20
    for label, raw in [("ap", ap), ("only_member", frame), ("decoded_boot", boot)]:
        assert len(raw) == record[label]["size"] and hashlib.sha256(raw).hexdigest() == record[label]["sha256"]
    print("Original rollback AP, member and decoded BOOT match.")


def proof():
    h = load(D/"release-handoff/cases.json")
    all_cases = {r["case"] for r in h if r["unflatten_returned"]}
    assert len(h) == 97 and len(all_cases) == 74
    assert {f"grid-{i:02}" for i in range(64)} | {f"board-{i}" for i in range(6)} <= all_cases
    assert all(r["entered_kernel"] == r["unflatten_returned"] == (not r["expected_abort"]) for r in h)
    limit = load(D/"size-limit/cases.json")
    assert len(limit) == 11 and sum(r["unflatten_returned"] for r in limit) == 6
    assert (D/"capacity/initrd.gz").stat().st_size == 4 << 20
    for mode in PINS:
        obj = paths(D, mode)[1]
        read(obj/".config", PINS[mode][0])
        cfg = (obj/".config").read_bytes()
        assert all(b"CONFIG_"+x+b"=y\n" in cfg for x in (
            b"ARM64_ERRATUM_1508412", b"THERMAL", b"CPU_FREQ_DEFAULT_GOV_CONSERVATIVE", b"TMPFS"))
        assert not any(b"CONFIG_"+x+b"=y\n" in cfg for x in (
            b"WATCHDOG", b"QCOM_WDT", b"NVMEM", b"ARM_QCOM_CPUFREQ_HW", b"BLOCK", b"MODULES"))
        symbols = {line.split()[-1] for line in (obj/"System.map").read_text().splitlines()}
        assert {"monitor", "test_heap", "probe_epss", "y2q_download_store", "acm_bind", "ncm_bind",
                "thermal_zone_device_enable", "cpufreq_register_driver"} <= symbols
        assert ("pet_test" in symbols) == (mode == "model")
        assert (b"Y2Q_TEST" in (obj/"arch/arm64/boot/Image").read_bytes()) == (mode == "model")
    assert load(D/"release-impaired/result.json") == dict(case="impaired", ssh=True, timed_return_tested=False)
    for name in ("impaired", "login"):
        assert load(D/f"release-{name}/checks.json") == {
            "health": 37, "wrong": 255, "password": 255, "wrong-server": 255,
            "interactive": 23, "network": 0, "password_explicit": -18}
    cases = "routed already crash hang kill wet no-udc stuck no-enumeration write-fail lost-write no-pon login".split()
    results = {}
    for name in [*EXTRA, *cases]:
        directory = D/f"release-{name}"
        row = load(directory/"result.json")
        assert row["case"] == name and not row["model_only"]
        raw = (directory/"console.log").read_bytes()
        check(raw, name)
        assert row["restart"] == (name not in {"no-pon", "write-fail", "lost-write", "hot-fail"})
        if b"Y2Q_SERVICE exit=9" in raw and name != "kill":
            stop = b"stage=THERMAL_STOP" if b"stage=THERMAL_STOP" in raw else b"stage=TIMER_STOP"
            if b"stage=OBSERVATION_LOST" in raw:
                stop = b"stage=OBSERVATION_LOST"
            assert raw.index(b"Y2Q_SERVICE exit=9") > raw.index(stop)
        results[name] = row
    summary = dict(cases=results, handoff=len(h), capacity=len(limit), impaired_ssh=True,
                   sources={f.name: sha(f) for f in HERE.iterdir() if f.is_file()},
                   ap=sha(D/"packaged/AP.tar.md5"))
    (D/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print("Checked", len(results), "full cases, impaired login and both loader matrices.")


if __name__ == "__main__":
    os.umask(0o077)
    assert __debug__
    hardware_inputs()
    rollback()
    proof()
