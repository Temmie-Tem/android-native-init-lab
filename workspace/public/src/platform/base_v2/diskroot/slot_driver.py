"""Compile the same S2b command gate with explicit per-image budgets."""
from s1 import WORK, only, require, sha, sp, kbuild
from pair_driver import owner, structural_super
from draft import render
import pci
import sys

ROOT=WORK.parent/'diskroot4'
SERVICE=WORK.parent/'diskroot5'


def location(name):
    return (ROOT if name=='s3' else SERVICE)/name

# Admission interval in seconds, 4K block budget, service duration in seconds.
from server_profiles import SERVERS
PROFILES={'s3':(300,524288,1800),**{p.slot:(p.seconds,p.blocks,p.seconds) for p in SERVERS.values()}}


def specialize(out,profile,vm):
    owner(out,virtual=vm)
    if not vm:
        # The old static first block predates S2b. Bound to the new complete
        # map by the RAM worker before begin. Retain the cold structure check.
        structural_super(out)
    seconds,blocks,_=PROFILES[profile]
    p=out/'gate.h'
    require(sha(p)=='d8c38c6b2cb343bc3f2a46c77a538fd96713337d4313438ab489c5ce671b1609','L2 changed')
    c=only(p.read_text(),'until-now > 60000000000ULL',f'until-now > {seconds}000000000ULL')
    c=only(c,'g->blocks >= 16384U || count > 16384U-g->blocks',
           f'g->blocks >= {blocks}U || count > {blocks}U-g->blocks')
    p.write_text(c)
    w=out/'window.inc'
    require(sha(w)=='55c816defbd35823252adc48b8d2b4586fe29a94ad26982558c59a90fdf519a5','S2b changed')
    w.write_text(only(w.read_text(),'now+60000000000ULL',f'now+{seconds}000000000ULL'))


def build(profile,vm,*,folder=None):
    require(profile in PROFILES,'profile')
    out=(folder or location(profile))/('pci' if vm else 'driver')
    out.parent.mkdir(exist_ok=True)
    if vm:
        pci.module(out,True,prepare=lambda folder:specialize(folder,profile,True))
    else:
        render(out)
        specialize(out,profile,False)
        kbuild(out)
    m=out/'g0q_ml030.ko'
    syms=sp.check_output(['aarch64-linux-gnu-nm',m])
    require(b'__param_window' in syms and b's2_hold_ro' in syms and
            (b'__param_handoff_partition' in syms)!=vm and
            (b'ufshcd_pci_probe' in syms)==vm and
            (b'fixture %u %u' in m.read_bytes())==vm and
            (vm or b' U set_disk_ro' not in syms),'module role')
    sp.run(['file',m],check=True)
    print(profile,vm,sha(m))


if __name__=='__main__':
    for profile in sys.argv[1:]:
        for virtual in (False,True):
            build(profile,virtual)
