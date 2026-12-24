"""Six-hour y2q derivative. Only the power-off profile is qualified here.

From the repository root, use private directory paths OUT, SHORT (pinned
v1.3 short runtime), HALF (v13h), OPS (operator public list) and RAW
(retained raw log root). Create a fresh OUT under workspace/private/analysis.
Set umask 077 and TMPDIR to OUT/tmp. See check.sh for test-only inputs.

    python3 -B six.py OUT SHORT HALF OPS
    bash check.sh OUT SHORT HALF OPS RAW

Optional later build: append --power NAME for exactly one measured candidate.
This changes the board image. It requires a new attended qualification.
"""
from pathlib import Path
import argparse
import fcntl
import os
import sys
import power

here=Path(__file__).resolve().parent
base=here.parent/'base_v13'
sys.path.insert(0,str(base))
import build as b
from loader import handoff
from pins import alternatives

def match_half(half):
    # Bind the complete v13h boot payload. Identity and duration are the
    # only differences from the short archive used to materialize the root.
    pin='cdaadc6305b8ea872d5492524d4e55edefbdf26ad817718bafda3335737b5a56'
    assert b.r.sha(half/'packaged/AP.tar.md5')==pin
    b.RUNTIMES[pin]=('d213debfb8054f0988e221ba18e210e656bb64fb2ecb7d445a031fc96970e87d',
                     'dfc0db79feb4356477b010d1adc8cd0ba2d6acb270e565f6b3b4823e8e646197')
    return b.runtime(half)

def selected(donor,name):
    # All modifications are in fresh private source. None go into the
    # device model, old kernels or the normal six-hour image.
    with (b.LOCKS/'jobs/kbuild.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        b.prepare(donor)
        power.apply(b.src,name)
        b.b.kernel('board',flags=b.flags,pins=b.pins)
        assert b.r.sha(b.p/'obj-board'/b.IMAGE)==alternatives[name]
        power.apply(b.src,name,reverse=True)
        b.b.apply(base/'patches/05-fixture.patch')
        b.b.apply(base/'patches/06-guest.patch')
        b.b.kernel('model',flags=b.flags,pins=b.pins)
        (b.c/'kernel-build').symlink_to('../obj-board')
    if name=='cpu1':
        sys.path.insert(0,str(power.trial))
        from board import specialize
        handoff.HERE=specialize(base,b.p,b.c/'board.dtb')
        # make() writes the actual six-hour duration before packaging.
    b.HASH=dict(b.HASH,board=alternatives[name])
    (b.p/'power-profile').write_text(name+'\n')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('out','short','half','operator'):
        parser.add_argument(k,type=lambda x: Path(x).resolve(strict=True))
    parser.add_argument('--power',choices=['off',*power.files],default='off')
    a=parser.parse_args()
    os.nice(10)
    assert b.p==a.out and not any((b.p/k).exists() for k in ('keys','packaged','linux'))
    (b.p/'tmp').mkdir(exist_ok=True)
    if not b.inputs.exists():
        b.inputs.symlink_to((a.short/'input').resolve(strict=True))
    match_half(a.half)
    if a.power=='off':
        b.locked_build(a.short)
        assert b.runtime(a.half,loader_only=True).endswith((b.p/'obj-board'/b.IMAGE).read_bytes())
    else:
        selected(a.short,a.power)
    b.make(a.short,a.operator,'six-hour',False)

if __name__=='__main__':
    main()
