"""Compile the existing LU refusal corpus for the three actual gate budgets."""
import os
from pathlib import Path
import tempfile
from slot_driver import ROOT,PROFILES,location
from s1 import HERE,L2,sp,require,only,sha
from s22plus_native_records_v3 import read


def main():
    out=Path(tempfile.mkdtemp(dir=ROOT/'checks'))
    for profile,(seconds,blocks,_) in PROFILES.items():
        board=location(profile)/'driver'
        require(sha(board/'g0q_ml030.ko')==read(location(profile).parent/'modules.json')[profile],'driver drift')
        require((board/'gate.h').read_bytes()==(location(profile)/'pci/gate.h').read_bytes(),'different PCI limits')
        base=(L2/'check_gate.c').read_text()
        base=only(base,'../../../mainline/s22plus_ufs_upstream_h0/g0q_ufs_gate.h','g0q_ufs_gate.h')
        for x,y in [(60000000001,seconds*10**9+1),(60000000002,seconds*10**9+2),
                    (16383,blocks-1),(16385,blocks+1)]:
            base=only(base,str(x),str(y))
        edge='    assert(!l2_admit(&g, end, 1, 0, c, len, L2_NONE, 0));'
        base=only(base,edge,edge+'''
    g.flushes=16383;
    assert(l2_admit(&g, end-1, 1, 0, c, len, L2_NONE, 0));
    assert(!l2_admit(&g, end-1, 1, 0, c, len, L2_NONE, 0));''')
        src=out/(profile+'.c')
        src.write_text(base)
        for cc in ('cc','aarch64-linux-gnu-gcc'):
            exe=out/(profile+cc)
            sp.run([cc,'-Wall','-Werror','-O2','-I',board,src,'-o',exe],check=True)
            sp.run(['file',exe],check=True)
            if cc=='cc': sp.run([exe],check=True)
        print(profile,'PASS')
    for name in ['plant.inc','operate.inc','verify.inc']:
        require((ROOT/'s3/board-final'/name).read_bytes()==(HERE/'slots'/name).read_bytes(),'S3 source drift')


if __name__=='__main__':
    os.umask(0o077)
    main()
