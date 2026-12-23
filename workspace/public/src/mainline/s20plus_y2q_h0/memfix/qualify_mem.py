"""Use long-off's exact USB/charger/loader checks and exercise the memory stages."""
import os
import re
import sys
import argparse
from build_mem import D, OFF, HERE, LONG, PINS, paths, local_adapter
sys.path.insert(0, str(OFF))
parent = local_adapter(OFF/"qualify_off.py",
    "f9b4ea2dae048bbaafe3b661434523649d99fe670b4e112fab41c7026c3a54c3", [
        # PID 1 writes to a tty. printk and the tty can drain in either order.
        # Require both markers after the raw kernel reason and check the
        # synchronous stop-before-store ordering in the actual PID 1 source.
        ('assert log.index(reason) < log.index(b"stage=THERMAL_STOP") < log.index(b"Y2Q_MODEL write ")',
         '''assert log.index(reason) < log.index(b"stage=THERMAL_STOP")
            assert log.index(reason) < log.index(b"Y2Q_MODEL write ")
            guardian = (D/"candidate/return.h").read_bytes()
            assert guardian.index(b'"THERMAL_STOP"') < guardian.index(b'int fd = open_store') < guardian.index(b'write(fd, "download')'''),
    ], {})
parent.D = D

extra = ("mem-read", "mem-echo")


def check(log, case):
    parent.check_off(log, case)
    if case in ("boot-hot","never","stuck-freq","bad-row","bw-missing","bw-block"):
        return
    if case in ("entry", "blip"):
        assert b"level=5 cap=300000" in log and b"Y2Q_MEM end rc=-11" in log
        assert b"Y2Q_MEM start stage=" not in log and b"Y2Q_MEM irq" not in log
        return
    assert b"Y2Q_MEM speed stage=0 inherited" in log
    if case in extra or case in ("bw-fail","l3-fail"):
        assert b"Y2Q_MEM stages done" not in log and b"Y2Q_BW disabled" in log
        if case == "mem-read":
            assert b"Y2Q_MEM start stage=" not in log
        if case == "mem-echo":
            assert b"matched=0" in log and b"start stage=3" not in log
        return
    for i in range(1,5):
        before = log.index(b"Y2Q_MEM speed stage=%d before" % i)
        sent = log.index(b"Y2Q_MEM sent stage=%d rc=0" % i)
        after = log.index(b"Y2Q_MEM speed stage=%d after" % i)
        assert before < sent < after
    assert b"Y2Q_MEM end rc=0" in log and b"matched=0" not in log
    for name in (b"SH4",b"SH0",b"MC0",b"ACV"):
        assert b"Y2Q_MEM irq "+name in log


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("--prefix", default="release")
    args = parser.parse_args()
    if args.case=="limit":
        import runpy
        runpy.run_path(str(parent.Z/"limit.py"), run_name="__main__")
        return

    health = parent.health + """memlat 0 1 >/tmp/lat
grep 'cpu=0 KiB=1024 latency_ns=.* stream_MiB_s=.* verify=ok' /tmp/lat >&2
if memlat 9 1; then exit 7; fi
"""
    sub = parent.between
    suite = local_adapter(LONG/"qualify.py", parent.pin, [
        ("from build_stay import", "from build_off import"),
        (sub('EXTRA = """', "def test(log"), "EXTRA = CASES\n\n"),
        ('"bw-fail", "l3-fail"', '"bw-fail", "l3-fail", "mem-echo", "mem-read", "entry", "blip"'),
        (sub('    if case == "boundaries":', '    if case == "throttle":'), ""),
        (sub('    assert (b"stage=STAY_EXTENDED"', "def harness():"), "    check_off(log, case)\n\n"),
        (sub("test -w /sys/kernel/y2q_pulse", "echo y2q-health"), health),
        (sub('    return local_adapter(Z/"fixtures.py"', "def check_stay(v):"),
         "    return off_harness(test, health)\n\n"),
        ('"pulse_store"', '"status_show"'),
    ], dict(CASES=parent.CASES + list(extra), check_off=check, off_harness=parent.harness))
    suite.HERE, suite.D = HERE, D
    if args.case == "verify":
        parent.D = D
        parent.verify_exclusions()
        for mode in PINS:
            obj = paths(D, mode)[1]
            image = (obj/"arch/arm64/boot/Image").read_bytes()
            assert b"Y2Q_MEM speed" in image
            assert (b"lab,mem-echo" in image) == (mode == "model")
        assert b"KiB=1024 latency_ns" in (D/"release-login/health.err").read_bytes()
    suite.qualify(args.case, args.prefix)


if __name__ == "__main__":
    assert __debug__
    os.environ["TMPDIR"] = str(D/"tmp")
    os.umask(0o077)
    main()
