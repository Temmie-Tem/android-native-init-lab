"""Bounded local fixtures on the retained base2 harness and actual packaged archive."""
import argparse
import json
import os
import re
import runpy
import sys
from build_stay import Z, D, HERE, PINS, b, prev, local_adapter, read

prev.PINS = PINS
EXTRA = """throttle bw-missing bw-block bw-fail l3-fail steady expire dark no-panel
p-id p-wet p-wireless p-no-bus p-busy p-locked p-wdt p-no-adc p-timeout
p-old p-missing p-absent p-entry-off p-drift p-stuck p-hot p-lost p-readback
p-current p-on-lost p-on-hang p-bad-exit p-late-close boundaries p-discharge p-slow-adc""".split()
DANGER = {"p-hot": (12,14), "p-lost": (4,6), "p-readback": (4,6),
          "p-current": (7,10), "p-on-lost": (7,10), "p-on-hang": (9,11)}
SPECIAL = {*DANGER, "steady", "expire"}

def time_ok(ts, case):
    if case == "steady":
        return 3552 <= ts < 3552.5
    if case == "expire":
        return 580 <= ts < 581.6
    lo, hi = DANGER[case]
    return lo < ts < hi

def add(dt, case, put):
    if case in ("steady", "expire", "login"):
        put(dt, "/", "lab,dark")
    if case == "no-panel":
        put(dt, "/", "lab,steady")


def test(log, case):
    assert not any(x in log for x in (b"BUG:", b"WARNING:", b"Oops:", b"Kernel panic", b"H0_ERROR"))
    if case not in ("boot-hot","never","stuck-freq","bad-row"):
        assert b"Y2Q_BW start" in log and b"Y2Q_LIMIT installed=1" in log
        if case == "bw-block":
            assert b"Y2Q_BW ready" not in log
        elif case in ("bw-missing", "bw-fail", "l3-fail"):
            assert b"Y2Q_BW disabled" in log
            if case == "l3-fail":
                assert log.count(b"Y2Q_SIM L3 write") == 1
        else:
            assert b"Y2Q_BW ready" in log
            for sink, peak in enumerate((799014,2399141,9600000)):
                assert f"Y2Q_SIM ICC sink={sink} peak={peak}".encode() in log
    if case == "boundaries":
        assert b"Y2Q_SIM boundaries passed" in log and b"boundaries failed" not in log
    if case == "throttle":
        levels = re.findall(rb"domain=0 level=(\d) cap=(\d+)", log)
        assert [x for x,y in levels] == list(map(lambda x: str(x).encode(), [0,1,2,3,4,5,4,3,2,1,0])), levels
        assert (b"5", b"300000") in levels and b"minimum hold_ms=1000" in log
    assert (b"stage=STAY_EXTENDED" in log) == (case in ("steady","expire"))
    if case in DANGER:
        assert b"stage=THERMAL_STOP" in log and b"Y2Q_POWER start" in log
    if case in ("boot-hot","stuck","no-udc","wet"):
        assert b"Y2Q_POWER start" not in log
        return
    assert b"Y2Q_POWER start after mux" in log
    if case != "already":
        assert log.index(b"Y2Q_MAIL trigger 6") < log.index(b"Y2Q_POWER start")
    modes = re.findall(rb"Y2Q_SIM mode=([0-9a-f]+)", log)
    if case in ("p-id","p-busy","p-locked","p-wet","p-wireless","p-wdt","p-no-bus"):
        assert not modes and b"shots=0" in log
    elif case == "p-drift":
        assert not modes and b"verified=0" in log and b"shots=5" in log
    elif case in ("p-discharge","p-slow-adc","p-no-adc","p-old","p-timeout","p-absent","p-missing","p-hot","p-current","p-lost","p-readback"):
        assert modes == [b"14"], modes
    elif case in ("p-on-lost","p-on-hang"):
        assert modes == [b"14",b"15"], modes
    elif case in ("p-bad-exit","p-late-close"):
        assert modes and modes[-1] == b"14" and b"exit matched entry" not in log
    elif case == "p-stuck":
        assert b"stage=POWER_CLOSE_TIMEOUT" in log and not modes and b"on=1 want=1 verified=1" in log
    elif case == "p-entry-off":
        assert modes == [b"05",b"04"] and b"exit matched entry" in log
    elif case in ("routed","already","steady","expire","login","no-panel","dark","throttle"):
        assert modes == [b"14",b"15",b"14",b"15"] and b"exit matched entry" in log, modes
        assert b"uv=4150000" in log and b"soc256=15360" in log and b"soc256=20480" in log
    if case in ("p-lost","p-readback","p-on-lost"):
        assert b"unverified on ownership" in log

def harness():
    health = '''grep 'cluster_cpu=0 read_MiB_s=.* write_MiB_s=.*copy_MiB_s=.*verify=ok' /tmp/result >&2
test "$(printf 'z\\\\na\\\\n' | sort | head -1 | sed s/a/b/ | tail -1 | awk '{print $1}')" = b
test ! -w /sys/kernel/y2q_power
test -w /sys/kernel/y2q_pulse
if printf 'bad\\\\n' >/sys/kernel/y2q_pulse; then exit 7; fi
heartbeat
echo y2q-health'''
    return local_adapter(Z/"fixtures.py","11aadbf588a6b39221c521b8c1b2303ab58fe7bfd9d004065bd4cd7f18212779",[
        ('    if case in EXTRA:', '    add(dt, case, put)\n    if case in EXTRA:'),
        ('    if case in EARLY:', '''    test(log, case)
    if case in DANGER:
        return
    if case in EARLY:'''),
        ('def interval(ts, case):','def interval(ts, case):\n    if case in SPECIAL: return time_ok(ts, case)'),
        ('if case in EARLY else abs', 'if case in EARLY or case in SPECIAL else abs'),
        ('dict(fixtures=fixtures,', 'dict(SPECIAL=SPECIAL, fixtures=fixtures,'),
        ('and case != "boot-hot":', 'and case not in ("boot-hot", "p-lost", "p-readback"):'),
        ('echo y2q-health"""', health+'"""'),
        ('    assert case in (*vm.CASES, *EXTRA)', '    assert case in (*vm.CASES, *EXTRA)')
    ],dict(add=add, test=test, time_ok=time_ok, SPECIAL=SPECIAL, DANGER=DANGER))


def check_stay(v):
    """Check the paths that the board worker actually opens in each resulting tree."""
    for i in range(6):
        tree = D/f"release-handoff/board-{i}/output.dtb"

        def node(name):
            return v.dt(tree, "-ts", "/__symbols__", name)[0]

        def enabled(path):
            return ("status" not in v.dt(tree, "-p", path) or
                    v.dt(tree, "-ts", path, "status") == ["okay"])

        gem, mc, l3 = (v.numbers(tree, node(n), "phandle")[0]
                       for n in ("gem_noc", "mc_virt", "epss_l3"))
        assert all(enabled(node(n)) for n in ("cpu0", "gem_noc", "mc_virt", "epss_l3", "pm8150_0"))
        assert v.numbers(tree, node("cpu0"), "interconnects") == [gem,2,0,mc,1,0,l3,0,l3,1]
        mon, = ("/soc@0/"+name for name in v.dt(tree, "-l", "/soc@0")
                if name.startswith("pmu@") and "qcom,sm8250-cpu-bwmon" in
                v.dt(tree, "-ts", "/soc@0/"+name, "compatible"))
        assert enabled(mon) and v.numbers(tree, mon, "interconnects") == [gem,2,3,gem,12,3]
        assert v.dt(tree, "-ts", "/aliases", "i2c0")[0].endswith("/i2c@980000")
        assert not any(n.endswith("@4") for n in v.dt(tree, "-l", node("pm8150_0").rsplit("/", 1)[0]))
    for mode in PINS:
        obj = v.paths(D, mode)[1]
        assert b"CONFIG_INTERCONNECT_QCOM_OSM_L3=y\n" in (obj/".config").read_bytes()
        syms = {line.split()[-1] for line in (obj/"System.map").read_text().splitlines()}
        assert {"apply_ceiling", "bandwidth_thread", "qcom_osm_l3_set", "charger_thread",
                "pulse_store", "y2q_register_l3"} <= syms
        assert ("y2q_l3_fixture" in syms) == (mode == "model")
    log = (D/"release-login/console.log").read_bytes()
    assert b"Y2Q_SIM L3 write index=2" in log
    assert b"Y2Q_BW request kBps=4067426/9599713/39321600" in log
    assert b"cluster_cpu=0 read_MiB_s=" in (D/"release-login/health.err").read_bytes()
    print("Verified board paths, split model symbols, loaded votes and SSH bench.")


def qualify(step, prefix):
    if step == "limit":
        runpy.run_path(str(Z/"limit.py"), run_name="__main__")
        return
    h = harness()
    h.EXTRA = (*h.EXTRA, *EXTRA)
    if step == "verify":
        sys.modules["fixtures"] = h
        verify = local_adapter(Z/"verify.py", "bfb3c141d2022d5b7b8d75e4d569c02a5dc30191985ac01581432c82041fc795", [], {})
        verify.HERE = HERE
        verify.hardware_inputs()
        verify.rollback()
        check_stay(verify)
        verify.proof()
        return
    h.run(step, prefix+"-"+step)


if __name__ == "__main__":
    assert __debug__
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("--prefix",default="release")
    args = parser.parse_args()
    qualify(args.case, args.prefix)
