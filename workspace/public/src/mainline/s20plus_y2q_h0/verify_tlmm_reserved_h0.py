"""Exercise sparse boundary receipts in the actual GPIO, TLMM and flush call paths."""
import argparse
from pathlib import Path

import verify_tlmm_gpio_h0 as old
import verify_tlmm_direction_h0 as direction
from build_tlmm_reserved_h0 import OUT, prior
from tlmm_reserved_h0 import decode, EXTRA, EVENTS


def model(mode, out):
    setup = '    if mode == "range-defer":'
    hook = "    device = reg('x0')"
    more = r"""
    reach(symbols['y2q_direction_before'], lambda: reg('x1') == 24)
    reach(mmio)
    save('before24')
    reach(symbols['y2q_direction_return'], lambda: reg('x0') == 24)
    resume, caller_sp = reg('x30'), reg('sp')
    reach(resume, lambda: reg('sp') == caller_sp)
    save('returned24')
"""
    mmio, _ = direction.load_instruction(OUT/"kernel-build")
    m = prior.base.local_adapter(Path(old.__file__),
        "608e64564b7bd37f332f51a273efabcd482d4c0fce1122021e98b08d754631ec", [
        (setup, '    vm.dt_change(dt, "-ti", "/pinctrl@f100000", "gpio-reserved-ranges", "20", "4", "40", "4")\n' + setup),
        ('if {mode != "no-tlmm"!r}:', """if {mode == "no-tlmm"!r}:
    reach(symbols['y2q_flush'], lambda: reg('x0') == work and reg('x1') in (6, 7))
    (Path({str(out)!r})/'return-flag').write_text(str(reg('x1')))
if {mode != "no-tlmm"!r}:"""),
        ('    for name, rc, wait, outer in snapshots:', '    if mode == "no-tlmm":\n        true_return = (out/"return-flag").read_text() == "7"\n        snapshots = [("outer-return", [], true_return, true_return)]\n    for name, rc, wait, outer in snapshots:'),
        ('if mode == "no-tlmm":\n            assert any', 'if mode == "no-tlmm" and not outer:\n            assert any'),
        (hook, hook + '\n    mmio = '+str(mmio)+'\n'+more),
        ('needed = {"y2q_open",', 'needed = {"y2q_direction_before", "y2q_direction_return", "y2q_open",'),
        ('    (out / "observations.json").write_text', '''    if callback:
        for name, present in (("before24", EXTRA[:2]), ("returned24", EXTRA)):
            raw = (out/(name+".ram")).read_bytes()
            at = raw.index(tag)
            assert raw.count(tag) == 1 and raw[:at] == baseline[:at] and raw[at+240:] == baseline[at+240:]
            rows = decode(raw[at:at+240], nonce)
            assert any(set(row["worker"]).issuperset(present) for row in rows)
            if name == "before24":
                assert not any(EXTRA[2] in row["worker"] for row in rows)
            results[name] = dict(slots=rows, **outcomes(rows))
        assert any(set(EXTRA).issubset(row["worker"]) for row in results["callback-receipt"]["slots"])
    (out / "observations.json").write_text''')], {"EXTRA": EXTRA})
    m.OUT, m.decode, m.EVENTS = OUT, decode, EVENTS
    m.run(out, mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("ready", "range-defer", "other-tlmm", "no-tlmm"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    model(args.mode, args.out)
