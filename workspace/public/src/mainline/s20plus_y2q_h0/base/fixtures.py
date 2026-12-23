"""Run one bounded synthetic USB/thermal/EPSS/heap guest. No device or network."""
from build_base import D, SSH, local_adapter
import argparse
import json
import os
import re
import sys

EXTRA = ("hot", "missing", "invalid", "entry", "stale", "stuck-freq", "bad-row", "mismatch", "pet-stop", "hot-fail")
EARLY = (*EXTRA[:5], "hot-fail")

def fixtures(dt, case, put):
    node = "/reserved-memory/camera_mem_region"
    put("-c", dt, node)
    for prop in ("size", "alignment"):
        put("-tu", dt, node, prop, "0", str(2 << 20))
    put("-tu", dt, node, "rbin_size", str(800 << 20))
    put(dt, node, "ion,recyclable")
    if case == "hot-fail":
        put(dt, "/", "lab,hot")
        put(dt, "/", "lab,lost-write")
    if case in EXTRA:
        put(dt, "/", "lab," + case)


def check(log, case):
    assert b"Y2Q_BASE thermal start" in log
    assert b"WARNING:" not in log and b"BUG:" not in log
    if case != "entry":
        assert b"thermal zones=14" in log and b"Y2Q_BASE cpufreq start" in log
        assert b"Y2Q_BASE heap start" in log
        expected = b"1 released_pages=0" if case == "mismatch" else b"0 released_pages=512"
        assert b"heap written=262144 verified=262144 mismatch=" + expected in log
        if case == "stuck-freq":
            assert b"Y2Q_TEST cpufreq blocked" in log and b"cpufreq result=" not in log
        elif case == "bad-row":
            assert b"cpufreq result=-22" in log and b"cap_kHz" not in log
        else:
            assert b"domain=0 rows=3 cap_kHz=1171200" in log and b"cpufreq result=0" in log
    else:
        assert b"cpufreq start" not in log and b"heap start" not in log
    if case in EARLY:
        assert log.count(b"stage=THERMAL_STOP") == 1
        if case == "hot":
            assert log.index(b"warning peak_mC=60000") < log.index(b"warning peak_mC=70000")
    else:
        assert b"THERMAL_STOP" not in log and b"stage=TIMER_STOP" in log
    if case in ("hot-fail", "write-fail", "lost-write", "no-pon"):
        assert log.count(b"Y2Q_SERVICE exit=9") == 1
    if case == "pet-stop":
        elapsed, = re.findall(rb"watchdog expired after_ms=(\d+)", log)
        assert 30000 <= int(elapsed) <= 30200


def interval(ts, case):
    if case == "entry":
        return 0 < ts < 4
    return 8 <= ts < (9.5 if case == "stale" else 8.7)


def interrupted(o, data):
    # This is a reachability test only. The separate complete runs time the return.
    assert b"Y2Q_TEST cpufreq blocked" in data and b"cpufreq result=" not in data
    assert b"mismatch=1 released_pages=0" in data and b"thermal zones=14" in data
    assert not any(x in data for x in (b"Y2Q_MODEL write", b"H0_ERROR", b"THERMAL_STOP",
                                       b"Y2Q_SERVICE exit=", b"WARNING:", b"Kernel panic", b"Oops:"))
    assert json.loads((o/"checks.json").read_bytes())["health"] == 37
    (o/"result.json").write_text(json.dumps(dict(case="impaired", ssh=True, timed_return_tested=False))+"\n")


def run(case, folder):
    health = """test "$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor)" = conservative
test "$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq)" = 1171200
test "$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies)" = "300000 691200 1171200 "
n=0
for t in /sys/class/thermal/thermal_zone*/temp; do
    test "$(cat "$t")" = 38000
    n=$((n+1))
done
test "$n" = 14
test ! -r /sys/kernel/y2q_health
grep ' /tmp tmpfs ' /proc/mounts | grep 'nosuid,nodev' | grep 'size=32768k' >/dev/null
ps >/dev/null
ip link >/dev/null
top -b -n 1 >/dev/null
cp /bin/bench /tmp/speed
chmod 700 /tmp/speed
/tmp/speed >/tmp/result
grep 'cpu=0 xorshift_Miter_s=' /tmp/result >&2
grep 'verified_bytes=8388608' /tmp/result >&2
grep 'sha256_pipe_MiB_s=.* verify=ok' /tmp/result >&2
echo y2q-health"""
    extra = []
    if case == "impaired":
        health = "test ! -e /sys/devices/system/cpu/cpufreq/policy0\n" + health[health.index("n=0\n"):]
        extra = [
            ("    fixtures(dt, case, put)", """    fixtures(dt, case, put)
    put(dt, "/", "lab,stuck-freq")
    put(dt, "/", "lab,mismatch")"""),
            ("                checks(d, o)", """                checks(d, o)
                check_witness(data(), pair, case)
                interrupted(o, data())
                return"""),
        ]
        case = "login"
    sys.modules["login"] = local_adapter(SSH/"login.py",
        "255ec5def85ee0d8eba9a64413c57418a6dc1a79f52b1e85ae1d56a2d297a30b",
        [("echo y2q-health", health)], {})
    vm = local_adapter(SSH/"vm.py", "057984907c46607018612a01f3afff97acb178cc3b075257fe4fd9f3a710fccd", [
        ("    return dt, loads", "    fixtures(dt, case, put)\n    return dt, loads"),
        ('fail = {"lost-write":', 'fail = {"hot-fail": b"REASON_NOT_VERIFIED", "lost-write":'),
        ('== (case not in ("already", "wet",', '== (case not in ("entry", "already", "wet",'),
        ('assert b"Y2Q_SERVICE exit=" not in raw',
         'assert re.findall(rb"Y2Q_SERVICE exit=(\\d+)", raw) in ([], [b"9"])'),
        ("    raw = data()", "    raw = data()\n    check(raw, case)"),
        ("assert abs(float(ts)-RETURN.get(case, 552)) < .5, float(ts)",
         "assert (interval(float(ts), case) if case in EARLY else abs(float(ts)-RETURN.get(case, 552)) < .5), float(ts)"),
        ('if case not in RETURN:\n        check_witness', 'if case not in RETURN and case != "entry":\n        check_witness'),
    ] + extra, dict(fixtures=fixtures, check=check, interval=interval, EARLY=EARLY, interrupted=interrupted))
    assert case in (*vm.CASES, *EXTRA) and os.path.basename(folder) == folder
    vm.test(D, D/folder, case)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case")
    p.add_argument("folder")
    a = p.parse_args()
    if not __debug__:
        p.error("assertions required")
    run(a.case, a.folder)
