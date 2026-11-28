"""Build the SM8250 retained-state link-only H0 candidate from the nonce trial recipe."""
import argparse
from pathlib import Path
import shutil
from types import SimpleNamespace

import build_tlmm_reserved_h0 as reserved
import tlmm_live_h0 as reader

flush = reserved.prior
base = flush.base
EXP = flush.EXP.with_name("s20plus-y2q-ufs-link-h0-20261129")
OUT = EXP/"candidate"
SRC = Path(__file__).resolve().parent/"ufs-link"
HC = "/soc@0/ufshc@1d84000"
BOARD = "f0beb484c5cf4bf24ddc9155a41825c191a50ba3ea1826567cabb0062b76fef3"


def add_userspace(out):
    shutil.copyfile(base.HERE/"live-acm.h", out/"live-acm.h")
    original = (base.HERE/"nonce-acm.h").read_text()
    left = original.index("static void respond_once")
    right = original.index("static void serve_nonce", left)
    service = original[right:].replace("Y2Q6 Q ", "Y2Q7 L ").replace('"Y2Q6 "', '"Y2Q7 "')
    (out/"nonce-acm.h").write_text(original[:left]+(SRC/"reply.h").read_text()+"\n"+service)
    with (base.HERE/"acm-nonce-init.patch").open("rb") as patch:
        base.run(["patch","--batch","--fuzz=0","-p1"],cwd=out,stdin=patch)


def ram_inputs(out, nonce):
    anchor = '    elf = out/"ramfs/init"'
    gen = base.local_adapter(Path(base.__file__),
        "447e2c4bcbe55e50d01cc347db671a1aaccbdb31083b16619923bafd1b352671",
        [(anchor,"    add_userspace(out)\n"+anchor)], {"add_userspace":add_userspace})
    meta = gen.ram_inputs(out, nonce)
    board = out/"board.dtb"
    if meta["board"] != reserved.OLD_BOARD:
        raise ValueError("unexpected board input")
    base.run(["fdtput","-ti",board,reserved.NODE,"gpio-reserved-ranges","20","4","40","4"])
    base.run(["fdtput","-ts",board,HC,"compatible","samsung,y2q-ufs-link-trial"])
    base.run(["fdtput","-ts",board,HC,"status","okay"])
    meta["board"] = base.sha(board.read_bytes())
    if meta["board"] != BOARD:
        raise ValueError("unexpected link-only board")
    return meta


def add_kernel(src):
    for old, new in (("kernel.h","y2q-ufs.h"), ("link.h","y2q-link.h")):
        shutil.copyfile(SRC/old, src/"kernel"/new)
    ksys = src/"kernel/ksysfs.c"
    anchor = "static struct attribute * kernel_attrs[] = {"
    ksys.write_text(base.sub(ksys.read_text(), anchor,
        '#include "y2q-ufs.h"\n\n'+anchor+'\n\t&y2q_link_attr.attr,'))


def build(step):
    hooks = ["flush","gpio","direction","reserved","live"]
    apply = "\n".join(f'    apply("tlmm-{name}-hooks.patch")' for name in hooks)
    recipe = base.local_adapter(Path(flush.__file__),
        "51246556e40fa5cd1b9cc1c2ce2ec148be3b669ece8a93f2448d08d958b431d4",
        [('    apply("tlmm-flush-hooks.patch")',apply+"\n    add_kernel(src)"),
         ('!= "'+reserved.OLD_BOARD+'"','!= "'+BOARD+'"'),
         ('profile="tlmm-flush-h0"','profile="ufs-link-h0"')],
        {"add_kernel":add_kernel})
    recipe.base = SimpleNamespace(**{**vars(base),"ram_inputs":ram_inputs})
    recipe.EXP, recipe.OUT, recipe.reader = EXP, OUT, reader
    (recipe.build_kernel if step=="kernel" else recipe.package)()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=("kernel","package"))
    build(parser.parse_args().step)
