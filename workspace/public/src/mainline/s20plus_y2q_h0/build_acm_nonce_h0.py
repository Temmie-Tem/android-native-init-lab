"""Build the one-request S20+ RAM PID1 variant with the retained live recipe."""
import argparse
from pathlib import Path

import build_tlmm_live_h0 as live

EXP = live.EXP.with_name("s20plus-y2q-acm-nonce-h0-20261129")


def build(step):
    # Keep the pinned F1 builder intact. Add the responder before the builder
    # measures PID1's getpid call site and packs the ELF into the initramfs.
    add = '    (out/"live-acm.h").write_bytes'
    recipe = live.base.local_adapter(Path(live.__file__),
        "522fa9de5de85ad684542eb3185250f63ae883870e4f88820f6f73c1f0325bcf",
        [(add, '    (out/"nonce-acm.h").write_bytes((HERE/"nonce-acm.h").read_bytes())\n' + add),
         ('tlmm-live-init.patch', 'acm-nonce-init.patch'),
         ('profile="tlmm-live-h0"', 'profile="acm-nonce-h0"')], {})
    recipe.EXP, recipe.OUT = EXP, EXP/"candidate"
    recipe.main(step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("kernel", "package"))
    build(parser.parse_args().step)
