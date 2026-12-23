"""Run the pinned long qualification with off-only power and status checks."""
import argparse
import json
import os
import re
from build_off import D, HERE, LONG, Z, PINS, paths, local_adapter, read

REFUSE = "p-id p-wet p-wireless p-no-bus p-busy p-locked p-wdt p-drift p-slow".split()
UNCERTAIN = {
    "p-lost": b"ack=0 b7=15/14 bd=6c/6c",
    "p-readback": b"ack=1 b7=15/04 bd=6c/6c",
    "p-protect": b"ack=1 b7=15/14 bd=6c/4c",
    "p-unreadable": b"ack=1 b7=15/-- bd=6c/--",
}
DANGER = (*UNCERTAIN, "p-changed")
CASES = ["throttle","bw-missing","bw-block","bw-fail","l3-fail", *REFUSE, *UNCERTAIN,
         "p-five","p-entry-off","p-stuck","p-absent","p-missing","steady","p-changed"]


def check_off(log, case):
    assert not any(x in log for x in [b"STAY_EXTENDED", b"POWER_CLOSE", b"Y2Q_POWER", b"Y2Q_SIM shots"])
    posts = re.findall(rb"Y2Q_SIM mode=(\w+) post=(\d+)", log)
    if case in ("boot-hot", "stuck", "no-udc", "wet"):
        assert b"Y2Q_OFF start" not in log and not posts
        return
    assert log.count(b"Y2Q_OFF start after mux") == 1
    if case != "already":
        assert log.index(b"Y2Q_MAIL trigger 6") < log.index(b"Y2Q_OFF start")
    if case in REFUSE:
        assert not posts and b"Y2Q_OFF result=refused" in log
    elif case == "p-entry-off":
        assert not posts and b"Y2Q_OFF result=already_off" in log
    else:
        assert posts == [(b"04" if case == "p-five" else b"14", b"1")], posts
        assert log.index(b"Y2Q_OFF inherited") < log.index(b"Y2Q_SIM mode=")
        if case == "p-stuck":
            assert b"Y2Q_OFF result" not in log and b"first gauge" not in log
            return
        expected = b"unverified" if case in UNCERTAIN else b"off_verified"
        assert b"Y2Q_OFF result="+expected in log
        if case in DANGER:
            detail = (b"unverified "+UNCERTAIN[case] if case in UNCERTAIN else
                      b"changed ack=1 b7=15/15 bd=6c/6c")
            reason = b"Y2Q_OFF danger reason=" + detail
            assert log.index(reason) < log.index(b"stage=THERMAL_STOP") < log.index(b"Y2Q_MODEL write ")
            start, = re.findall(rb"\[\s*([0-9.]+)\] " + re.escape(reason), log)
            end, = re.findall(rb"\[\s*([0-9.]+)\] Y2Q_MODEL write ", log)
            assert 0 <= float(end) - float(start) < .25
            assert b"Y2Q_OFF sample=" not in log[log.index(reason):]
            if case in UNCERTAIN:
                assert b"first gauge" not in log
                return
            assert log.index(b"Y2Q_OFF sample=1 ") < log.index(reason)
        assert log.index(b"Y2Q_OFF result") < log.index(b"Y2Q_SIM first gauge posts=1")
    if case not in ("p-no-bus", "p-id", "p-busy"):
        assert b"Y2Q_OFF sample=1 " in log
        if case == "p-missing":
            assert b"gauge_read=0" in log
        elif case == "p-absent":
            assert b"gauge_read=1 status=0008" in log
        else:
            assert b"uv=4050000 ua=-125000 cached_mC=29500" in log
    if case == "login":
        assert b" b7=15/14 bd=6c/6c" in log
        assert log.index(b"inherited sink=2") < log.index(b"Y2Q_SIM ICC sink=0")
        assert log.index(b"inherited l3_row=1") < log.index(b"Y2Q_SIM L3 write")
        assert b"Y2Q_OFF sample=510 " in log


health = """test ! -e /sys/kernel/y2q_pulse
test ! -e /bin/heartbeat
test ! -w /sys/kernel/y2q_status
status > /tmp/status
grep 'off_attempt=off_verified.*charger_read=1 mode=20 charging_enabled=0' /tmp/status >&2
grep 'gauge_read=1 status=0000 soc256=12800 uv=4050000 ua=-125000 cached_mC=29500' /tmp/status >&2
grep 'cooling_level=0' /tmp/status >&2
if test -e /sys/devices/system/cpu/cpufreq/policy0; then
    grep 'bw_paths=1 bw_rc=0 l3_inherited_row=1 l3_read_row=[012] l3_read_kHz=[1-9]' /tmp/status >&2
    for p in ddr llcc l3; do
        grep "^$p request_kBps=[1-9].*icc_read_kBps=[1-9].*rc=0" /tmp/status >&2
    done
else
    grep 'bw_paths=0' /tmp/status >&2
fi
status >/dev/null
"""

pin = "49a731cc86ef55c881a995a0e30533e07b20ef1a86f3724ad9df70df303081e6"
text = read(LONG/"qualify.py", pin).decode()


def between(a, b):
    return text[text.index(a):text.index(b, text.index(a))]


def harness(test, health):
    # A stop on dispatch can precede enumeration. Later drift still owes ACM.
    skip = json.dumps(("boot-hot", *UNCERTAIN))
    byte = r"(?:[0-9a-f]{2}|--)"
    suffix = f" b7={byte}/{byte} bd={byte}/{byte}"
    return local_adapter(Z/"fixtures.py",
        "11aadbf588a6b39221c521b8c1b2303ab58fe7bfd9d004065bd4cd7f18212779", [
            ("def check(log, case):", "def check(log, case):\n    test(log, case)"),
            ("EARLY = (", "EARLY = DANGER + ("),
            ('        else:\n            assert b"confirmed hot peak_mC=70000"',
             '        elif case not in DANGER:\n            assert b"confirmed hot peak_mC=70000"'),
            ("def interval(ts, case):", """def interval(ts, case):
    if case == "p-changed": return 10 <= ts < 12
    if case in DANGER: return 4 < ts < 6"""),
            ('and case != "boot-hot":', f'and case not in {skip}:'),
            ("th=[0NLGH] flags=[0-9a-f]{2}", "th=[0NLGHB] flags=[0-9a-f]{2}"+suffix),
            ('echo y2q-health"""', health+'"""'),
        ], dict(test=test, DANGER=DANGER))


def verify_exclusions():
    for mode in PINS:
        obj = paths(D, mode)[1]
        syms = {line.split()[-1] for line in (obj/"System.map").read_text().splitlines()}
        assert not syms.intersection(("pulse_store","sample_power","permit_on","battery_temp","start_conversion"))
        image = (obj/"arch/arm64/boot/Image").read_bytes()
        assert b"y2q_status" in image and b"y2q_pulse" not in image
        assert b"Y2Q_OFF inherited" in image and b"Y2Q_POWER" not in image
    init = (D/"candidate/ramfs/init").read_bytes()
    assert b"STAY_EXTENDED" not in init and b"POWER_CLOSE" not in init
    assert "/bin/heartbeat" not in (D/"candidate/initramfs.list").read_text()


if __name__ == "__main__":
    assert __debug__
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("--prefix", default="release")
    args = parser.parse_args()
    suite = local_adapter(LONG/"qualify.py", pin, [
        ("from build_stay import", "from build_off import"),
        (between('EXTRA = """', "def test(log"), "EXTRA = CASES\n\n"),
        (between('    if case == "boundaries":', '    if case == "throttle":'), ""),
        (between('    assert (b"stage=STAY_EXTENDED"', "def harness():"), "    check_off(log, case)\n\n"),
        (between("test -w /sys/kernel/y2q_pulse", "echo y2q-health"), health),
        (between('    return local_adapter(Z/"fixtures.py"', "def check_stay(v):"),
         "    return off_harness(test, health)\n\n"),
        ('"pulse_store"', '"status_show"'),
    ], dict(CASES=CASES, check_off=check_off, off_harness=harness))
    if args.case == "verify":
        verify_exclusions()
    suite.qualify(args.case, args.prefix)
