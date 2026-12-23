"""Run the fixed safety suite and exercise the lab interface over real VM SSH."""
import os
import re
import sys
from build_step import HERE, LADDER, D, PINS, paths, read, local_adapter

read(LADDER/"qualify_ladder.py","0d8c6a1349d9726cbbc7f94b1bb005863d1efddee324645c33061a3ff9028796")
import qualify_ladder as suite

parent = suite.parent
suite.HERE = HERE
suite.EXTRA = ["llcc-live", "llcc-drift", "llcc-timeout", "llcc-stuck"]
suite.ARGS.clear()
original_adapter = suite.local_adapter
parent.health += r"""
if test -e /sys/devices/system/cpu/cpufreq/policy0; then
    ctl=/sys/kernel/y2q_step
    test -w "$ctl"
    if echo 2841600 >"$ctl" 2>/dev/null; then exit 5; fi
    if echo 'cpu extra' >"$ctl" 2>/dev/null; then exit 6; fi
    if printf cpu >"$ctl" 2>/dev/null; then exit 8; fi
    memrun 0 1 >/tmp/profile
    grep '^end ' /tmp/profile >&2
    grep '^cpu=0 KiB=1024 ' /tmp/profile >&2
    grep '^ddr request_kBps=' /tmp/profile >&2
    grep '^llcc request_kBps=' /tmp/profile >&2
    grep 'l3_read_kHz=1612800' /tmp/profile >&2
    echo cpu >"$ctl"
    if echo cpu >"$ctl" 2>/dev/null; then exit 9; fi
    /bin/busybox sleep 1
    test "$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq)" = 1920000
    status | grep 'step=cpu applied=cpu .*cpu_high=1' >&2
    # Leave the last lease running. The independent console checker
    # verifies its expiry and the return to the original cap after SSH.
else
    if echo cpu >/sys/kernel/y2q_step 2>/dev/null; then exit 10; fi
fi
"""


def harness(test, health):
    h = parent.harness(test,health)
    def adapter(path,pin,changes,bindings):
        if path.name == "vm.py" and sys.argv[1] == "login":
            changes = [*changes, ('    fixtures(dt, case, put)',
                '    fixtures(dt, case, put)\n    put(dt, "/", "lab,step-big")')]
        if path.name == "login.py" and sys.argv[1] == "login":
            changes = [(a,b.replace('1536000 1804800 "', '1536000 1804800 1862400 1920000 "'))
                       for a,b in changes]
        return local_adapter(path,pin,changes,bindings)
    h.local_adapter = adapter
    return h


def adapter(path,pin,changes,bindings):
    if path.name == "qualify.py":
        changes = [*changes, ('assert b"Y2Q_BW request kBps=4067426/9599713/39321600" in log',
            'assert all(f"Y2Q_SIM ICC sink={i} peak={v}".encode() in log for i,v in enumerate((4067426,9599713,39321600)))')]
    return original_adapter(path,pin,changes,bindings)


def check(log,case):
    parent.check_off(log,case)
    assert b"Y2Q_GATE " not in log and b"Y2Q_STEP n=" not in log
    if case == "login":
        # The periodic worker and delayed expiry race to withdraw the same
        # lease. Require a single timed withdrawal and the low cap afterward.
        start = re.findall(rb"\[\s*([0-9.]+)\] Y2Q_STEP begin=cpu ",log)
        end = re.findall(rb"\[\s*([0-9.]+)\] Y2Q_STEP end=cpu reason=(?:expired|guard)",log)
        assert len(start)==2 and len(end)==1 and 29.99 <= float(end[0])-float(start[-1]) < 30.6
        tail = log[log.rindex(b'Y2Q_STEP end=cpu reason='):]
        assert b"Y2Q_LIMIT domain=0 level=0 cap=1804800 result=1" in tail
        assert b"Y2Q_STEP applied=off" in tail and b"cap=1920000" not in tail
        assert b"Y2Q_STEP applied=opp" in log
        assert b"Y2Q_SIM L3 write index=3" in log
        assert b"Y2Q_LIMIT domain=0 level=0 cap=1920000" in log
    if case in ("never","boot-hot","entry","blip"):
        assert b"Y2Q_CPUSS start" not in log
        return
    assert log.count(b"Y2Q_CPUSS start") == 1
    if case == "llcc-stuck":
        assert b"Y2Q_CPUSS done" not in log
        return
    writes, rc = {"llcc-live":(0,-22),"llcc-drift":(5,-22),"llcc-timeout":(5,-110)}.get(case,(5,0))
    assert f"Y2Q_CPUSS model writes={writes} rc={rc}".encode() in log
    if not rc:
        assert log.count(b"status=1 attr0=0fff0000 attr1=30000018") == 4


if __name__ == "__main__":
    assert __debug__ and D == suite.D == parent.D
    os.environ["TMPDIR"] = str(D/"tmp")
    os.umask(0o077)
    suite.check, suite.harness, suite.local_adapter = check, harness, adapter
    if sys.argv[1] == "verify":
        err = (D/"release-login/health.err").read_bytes()
        assert re.findall(rb"^end (\w+)",err,re.M) == [b"off",b"base",b"llcc",b"ddr",b"l3",b"cpu",b"opp",b"off"]
        assert err.count(b"cpu=0 KiB=1024 latency_ns=") == 8
        for name,rows in (("ddr",(5931,6881)),("llcc",(12298,14236))):
            for row in rows:
                val = row*1048576//1000
                assert f"{name} request_kBps={val} icc_read_kBps={val}".encode() in err
        for mode in PINS:
            image = (paths(D,mode)[1]/"arch/arm64/boot/Image").read_bytes()
            assert b"Y2Q_GATE " not in image and b"Y2Q_FINE " not in image and b"Y2Q_STEP n=" not in image
            assert (b"lab,step-big" in image) == (mode == "model")
    suite.main()
