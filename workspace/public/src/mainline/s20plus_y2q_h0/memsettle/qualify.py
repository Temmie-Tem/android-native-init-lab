"""Use memladder's return, safety, SSH and memory checks on the shared VM."""
import os
import re
import sys
from build_settle import D, FLAGS, HERE, LADDER, read

read(LADDER/"qualify_ladder.py", "0d8c6a1349d9726cbbc7f94b1bb005863d1efddee324645c33061a3ff9028796")
import qualify_ladder as suite

base_check = suite.check
suite.HERE = HERE
cases = {
    "settle-flat": FLAGS["a"], "settle-reverse": FLAGS["a"], "settle-persistent": FLAGS["a"],
    "keep-hf": FLAGS["b"], "display-only": FLAGS["c"],
    "keep-list": "y2q_keep=gcc_disp_hf_axi_clk,gcc_disp_xo_clk",
    "bad-settle": "y2q_settle=41", "bad-list": "y2q_keep=*,gcc_disp_hf_axi_clk",
}
suite.EXTRA += list(cases)
suite.ARGS.update({k: " "+v for k,v in {**cases, "login":FLAGS["a"]}.items()})
gpu, hf, sf, xo = names = [b"gcc_"+s+b"_clk" for s in
                          (b"gpu_memnoc_gfx", b"disp_hf_axi", b"disp_sf_axi", b"disp_xo")]


def check(log, case):
    if case in ("bad-settle", "bad-list"):
        assert b"bad=1" in log and b"clocks ignored" in log
        assert b"Y2Q_GATE " not in log and b"Y2Q_RESTORE" not in log
        # Use the existing full bypass path checks after proving rejection.
        base_check(log, "keep-clk")
        return
    base_check(log, case)
    assert b"bad=0" in log
    if "clk_ignore" in suite.ARGS.get(case,""):
        return
    gated = re.findall(rb"Y2Q_GATE n=\d+ name=(\w+) op=disable on=0 ", log)
    recovered = re.findall(rb"Y2Q_RESTORE end name=(\w+) rc=(-?\d+) on=(\d)", log)
    expected = {"keep-hf":[gpu,sf,xo], "display-only":[hf,sf,xo], "keep-list":[gpu,sf]}.get(case, names)
    assert gated == expected, gated
    elapsed, = re.findall(rb"Y2Q_GATES .*elapsed_us=(\d+) timeout=0",log)
    assert int(elapsed) < 3200000
    if suite.ARGS.get(case,"").strip() != FLAGS["a"]:
        assert b"settle_ms=0" in log and not recovered
        assert set(re.findall(rb"Y2Q_KEEP name=(\w+) live=1", log)).intersection(names) == set(names)-set(gated)
        return
    windows = re.findall(rb"Y2Q_GATE .*windows=(\d+) us=(\d+) low_us=(\d+) slow=(\d+)", log)
    assert len(windows) == 4 and all(int(n)>3 and int(us)>=40000 for n,us,_,_ in windows)
    if case == "settle-flat":
        assert not recovered and all(int(s)==0 for _,_,_,s in windows)
        return
    assert 15000 <= int(windows[1][2]) <= 41000 and int(windows[1][3]) >= 3
    assert b"pre=7500 post=7500 min=220 last=220" in log
    one = [(hf,b"0",b"1")]
    expect = {"settle-reverse":[(hf,b"-5",b"0"),(gpu,b"0",b"1")],
              "settle-persistent":one+[(gpu,b"0",b"1")]}.get(case,one)
    assert recovered == expect, recovered
    last = re.findall(rb"Y2Q_RESTORE end .*last=(\d+)", log)
    assert last[-1] == (b"220" if case=="settle-persistent" else b"7500")


if __name__ == "__main__":
    assert __debug__ and suite.D == suite.parent.D == D
    os.environ["TMPDIR"] = str(D/"tmp")
    os.umask(0o077)
    suite.check = check
    suite.main()
