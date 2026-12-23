"""Run the full long-off harness, plus ladder, limit and LLCC register tests."""
import argparse
import os
import re
import runpy
from build_ladder import HERE, TOOLS, D, LONG, PINS, paths, read, local_adapter, app
read(TOOLS/"qualify_mem.py","bc3c2663b3f0e1d13362eaebbb435590c03977db04355552b06b407926312ba3")
app.D = D
from qualify_mem import parent

ARGS = {"keep-clk":" clk_ignore_unused", "keep-pd":" pd_ignore_unused",
        "keep-both":" clk_ignore_unused pd_ignore_unused"}
EXTRA = [*ARGS, "llcc-live", "llcc-drift", "llcc-timeout", "llcc-stuck", "no-period"]


def check(log, case):
    parent.check_off(log,case)
    assert b"Y2Q_MEM " not in log and b"Y2Q_MAP EL=1 M=1 C=1 I=1" in log
    first = log.index(b"pre-smp first")
    assert first < log.index(b"early_initcall sample") < log.index(b"smp after")
    assert re.search(rb"pre-smp first .*hop_ns=[1-9]\d* MB_s=[1-9]\d* ok=1",log)
    if case == "no-period":
        assert b"ps=0/0 mccc_Hz=0" in log
    else:
        assert b"ps=1302/1302 mccc_Hz=768049155" in log
    assert log.index(b"late_initcalls before") < log.index(b"sync_state before") < log.index(b"sync_state after")
    assert log.index(b"clocks before") < log.index(b"clocks ignored" if "clk_ignore" in ARGS.get(case,"") else b"clocks after")
    assert log.index(b"genpd before") < log.index(b"genpd ignored" if "pd_ignore" in ARGS.get(case,"") else b"genpd queued")
    assert log.index(b"late_initcalls after") < log.index(b"basic_setup after")
    if case != "no-udc":
        assert log.index(b"rpmh-rsc probe-before") < log.index(b"rpmh-rsc probe-after")
    if case in ("never","boot-hot"):
        assert b"Y2Q_CPUSS start" not in log
        return
    assert b"epss before" in log
    if case not in ("bad-row","stuck-freq"):
        assert b"epss after rc=0" in log
    if case in ("entry","blip"):
        assert b"Y2Q_CPUSS skipped thermal guard" in log
        return
    assert log.count(b"Y2Q_CPUSS start") == 1
    if case == "llcc-stuck":
        assert b"Y2Q_CPUSS done" not in log
        return
    writes, rc = {"llcc-live":(0,-22),"llcc-drift":(5,-22),"llcc-timeout":(5,-110)}.get(case,(5,0))
    marker = f"Y2Q_CPUSS model writes={writes} rc={rc}".encode()
    assert log.index(b"cpuss before") < log.index(marker) < log.index(b"cpuss after")
    if rc == 0:
        assert log.count(b"status=1 attr0=0fff0000 attr1=30000018") == 4
        assert log.count(b"Y2Q_CPUSS upstream activate") == 1


def harness(test, health):
    h = parent.harness(test,health)
    def adapter(path,pin,changes,bindings):
        if path.name == "vm.py":
            changes = [*changes, ('cpuidle.off=1 rdinit=/init"]',
                                  'cpuidle.off=1 rdinit=/init" + flags.get(case,"")]')]
            bindings = dict(bindings, flags=ARGS)
        return local_adapter(path,pin,changes,bindings)
    h.local_adapter = adapter
    return h


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("--prefix", default="release")
    args = parser.parse_args()
    if args.case == "limit":
        runpy.run_path(str(parent.Z/"limit.py"), run_name="__main__")
        return
    health = parent.health + """grep 'mccc_period_ps=1302 mccc_Hz=768049155' /tmp/status >&2
grep 'Max data size.*134217728.*134217728' /proc/self/limits >&2
memlat 0 64 >/tmp/lat
grep 'cpu=0 KiB=65536 latency_ns=.* stream_MiB_s=.* verify=ok' /tmp/lat >&2
if memlat 9 1; then exit 7; fi
"""
    sub = parent.between
    suite = local_adapter(LONG/"qualify.py", parent.pin, [
        ("from build_stay import", "from build_off import"),
        (sub('EXTRA = """', "def test(log"), "EXTRA = CASES\n\n"),
        (sub('    if case == "boundaries":', '    if case == "throttle":'), ""),
        (sub('    assert (b"stage=STAY_EXTENDED"', "def harness():"), "    check_off(log, case)\n\n"),
        (sub("test -w /sys/kernel/y2q_pulse", "echo y2q-health"), health),
        (sub('    return local_adapter(Z/"fixtures.py"', "def check_stay(v):"),
         "    return off_harness(test, health)\n\n"),
        ('"pulse_store"', '"status_show"'),
    ], dict(CASES=parent.CASES + EXTRA, check_off=check, off_harness=harness))
    suite.HERE, suite.D = HERE, D
    if args.case == "verify":
        parent.verify_exclusions()
        for mode in PINS:
            obj = paths(D, mode)[1]
            assert b"CONFIG_QCOM_LLCC=y" in (obj/".config").read_bytes()
            image = (obj/"arch/arm64/boot/Image").read_bytes()
            assert b"Y2Q_STEP" in image and b"Y2Q_MEM " not in image
            assert (b"lab,llcc-drift" in image) == (mode == "model")
        for name in ["impaired","login"]:
            err = (D/f"release-{name}/health.err").read_bytes()
            assert re.search(rb"cpu=0 KiB=65536 latency_ns=\d+\.\d+ stream_MiB_s=\d+\.\d+ verify=ok",err)
    suite.qualify(args.case, args.prefix)


if __name__ == "__main__":
    assert __debug__
    os.environ["TMPDIR"] = str(D/"tmp")
    os.umask(0o077)
    main()
