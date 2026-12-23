"""Run all memladder fixtures plus CCF restore, refusal and no-gain controls."""
import os
import re
import sys
from build_clk import HERE, LADDER, D, PINS, paths, read

read(LADDER/"qualify_ladder.py", "0d8c6a1349d9726cbbc7f94b1bb005863d1efddee324645c33061a3ff9028796")
import qualify_ladder as suite

base_check = suite.check
suite.HERE = HERE
suite.EXTRA += ["gate-flat", "gate-fail", "gate-fixed", "gate-parent"]


def check(log, case):
    base_check(log, case)
    assert re.search(rb"Y2Q_LEAF level=[123] contiguous=[01]", log)
    assert b"Y2Q_FINE running " in log
    if "clk_ignore_unused" in suite.ARGS.get(case, ""):
        assert b"Y2Q_GATE" not in log and b"Y2Q_RESTORE" not in log
        return
    if case == "gate-parent":
        # Children run first. The parent now has the retained restore reference.
        assert log.index(b"Y2Q_RESTORE end") < log.index(b"Y2Q_LIVE name=lab_gate refs=1 ignore=0")
        assert b"Y2Q_PARENT child=lab_child parent=lab_gate drop=lab_gate" in log
        assert log.count(b" name=lab_gate op=parent-disable on=0 ") == 1
    else:
        assert b"Y2Q_LIVE name=lab_gate refs=0 ignore=0" in log
        assert log.count(b" name=lab_gate op=disable on=0 ") == 1
    if case == "gate-flat":
        assert b"pre=7000 post=7000 repeat=0" in log and b"Y2Q_RESTORE" not in log
        return
    assert log.count(b"Y2Q_RESTORE begin") == log.count(b"Y2Q_RESTORE end") == 1
    assert log.index(b"pre=7000 post=220 repeat=220") < log.index(b"Y2Q_RESTORE begin name=lab_gate")
    rc, on = (-5, 0) if case == "gate-fail" else (0, 1)
    speed = 220 if case in ("gate-fail", "gate-fixed") else 7000
    result = f"Y2Q_RESTORE end name=lab_gate rc={rc} on={on} cpu=".encode()
    assert log.index(result) < log.index(b"Y2Q_GATES callbacks=") < log.index(b"clocks after")
    assert re.search(result + rb"\d+" + f" MB_s={speed} again={speed}".encode(), log)
    if case == "login":
        for stage in ("heap-check", "fill-start", "fill-end", "verify-start", "verify-end",
                      "heap-exit", "mapped", "registered", "limits", "bw-start"):
            assert b"Y2Q_FINE "+stage.encode()+b" " in log
        assert re.findall(rb"Y2Q_FINE voted state=(\d+)", log) == [b"0"]  # one VM domain


if __name__ == "__main__":
    assert __debug__ and suite.D == suite.parent.D == D
    os.environ["TMPDIR"] = str(D/"tmp")
    os.umask(0o077)
    if sys.argv[1] == "verify":
        for mode in PINS:
            image = (paths(D, mode)[1]/"arch/arm64/boot/Image").read_bytes()
            assert (b"lab,gate-fail" in image) == (mode == "model")
            assert b"Y2Q_GATE " in image and b"Y2Q_RESTORE end" in image
    suite.check = check
    suite.main()
