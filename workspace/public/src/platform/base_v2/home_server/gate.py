"""Build the 30 minute UFS gate for g0q and its QEMU PCI twin."""
from pathlib import Path
import sys
import shutil
import subprocess as sp
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'diskroot'))
import slot_driver
import pci
from s1 import L2, PRIVATE, SOURCE, kbuild, only, require, sha
from profiles import MODEL

ROOT = PRIVATE/'server7-image'


def special(out, vm):
    # Use the existing generator without adding a new server6 sealable role.
    name = MODEL.loader
    require(name not in slot_driver.PROFILES, "unexpected standing profile")
    slot_driver.PROFILES[name] = MODEL.seconds, MODEL.blocks, MODEL.seconds
    try:
        slot_driver.specialize(out, name, vm)
    finally:
        del slot_driver.PROFILES[name]
    require(f'flushes >= {MODEL.flushes}' in (out/'gate.h').read_text(), 'flush cap')
    if vm:
        return
    # Allow NEEDS_RECOVERY with a possible legacy orphan list. No external
    # journals or feature changes. RAM validates checksums before opening.
    path = out/'g0q_native_mount.h'
    text = only(path.read_text(), 'g0q_super_ok(page,true)', 'g0q_super_ok(page,false)')
    start = text.index('static bool g0q_super_ok', text.index('static bool g0q_super_ok')+1)
    # The read-only handover build uses the second definition.
    path.write_text(text[:start]+only(text[start:], 'get_unaligned_le32(s + 0xe8) == 0 &&',
        '''(get_unaligned_le32(s + 0xe8) == 0 ||
            (!clean_only && incompat == 0x2c6 &&
             get_unaligned_le32(s + 0xe8) >= 11 &&
             get_unaligned_le32(s + 0xe8) <= get_unaligned_le32(s))) &&'''))


def check(out):
    base = (L2/'check_gate.c').read_text()
    base = only(base, '../../../mainline/s22plus_ufs_upstream_h0/g0q_ufs_gate.h', 'g0q_ufs_gate.h')
    for a,b in [(60000000001, MODEL.seconds*10**9+1), (60000000002, MODEL.seconds*10**9+2),
                (16383, MODEL.blocks-1), (16385, MODEL.blocks+1)]:
        base = only(base, str(a), str(b))
    mark = '    assert(!l2_admit(&g, end, 1, 0, c, len, L2_NONE, 0));'
    base = only(base, mark, mark+f'''
    g.flushes={MODEL.flushes-1};
    assert(l2_admit(&g, end-1, 1, 0, c, len, L2_NONE, 0));
    assert(!l2_admit(&g, end-1, 1, 0, c, len, L2_NONE, 0));''')
    for cc in ('cc','aarch64-linux-gnu-gcc'):
        exe = out/cc
        sp.run([cc,'-Werror','-Wall','-O2','-I',out,'-x','c','-','-o',exe], text=True,input=base,check=True)
        sp.run(['file',exe],check=True)
        if cc=='cc':
            sp.run([exe],check=True)


def build(target):
    target.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target,prefix='kmod-') as tmp:
        board, vm = (Path(tmp)/s for s in ('board','pci'))
        slot_driver.render(board)
        special(board,False)
        kbuild(board)
        check(board)
        pci.module(vm,True,prepare=lambda out:special(out,True))
        for name in ('gate.h','window.inc','owner.inc'):
            require(sha(board/name)==sha(vm/name),'different gate '+name)
        for folder in (board,vm):
            mod=folder/'g0q_ml030.ko'
            symbols=sp.check_output(['aarch64-linux-gnu-nm',mod])
            require(b'__param_window' in symbols and b's2_hold_ro' in symbols and
                (b'__param_handoff_partition' in symbols)==(folder==board) and
                (b'ufshcd_pci_probe' in symbols)==(folder==vm) and
                (b'fixture %u %u' in mod.read_bytes())==(folder==vm),'module role')
            shutil.copyfile(mod,target/(folder.name+'.ko'))
            print(folder.name,sha(mod))
        nf = Path(tmp)/'netfilter'
        nf.mkdir()
        for h in (SOURCE/"net/netfilter").glob("*.h"):
            shutil.copyfile(h,nf/h.name)
        for name in ('nf_nat_core','nf_nat_proto','nf_nat_helper','nf_nat_masquerade',
                     'nft_nat','nft_chain_nat','nft_masq'):
            shutil.copyfile(SOURCE/'net/netfilter'/(name+'.c'),nf/(name+'.c'))
        (nf/'Kbuild').write_text('obj-m := nf_nat.o nft_chain_nat.o nft_nat.o nft_masq.o\n'
            'nf_nat-y := nf_nat_core.o nf_nat_proto.o nf_nat_helper.o nf_nat_masquerade.o\n')
        kbuild(nf)
        for m in nf.glob('*.ko'):
            shutil.copyfile(m,target/m.name)
        sp.run(['file',*target.glob('*.ko')],check=True)


def watchdog():
    # VM-only PCI adapter. Never add this to the handover image.
    src=SOURCE/'drivers/watchdog/i6300esb.c'
    require(sha(src)=='ce08519e7df3003a0e1baa79eb21fe9f2e50312d05487cb0b400745820453107','watchdog fixture source')
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as tmp:
        work=Path(tmp)
        shutil.copyfile(src,work/src.name)
        (work/'Kbuild').write_text('obj-m := i6300esb.o\n')
        kbuild(work)
        sp.run(['file',work/'i6300esb.ko'],check=True)
        shutil.copyfile(work/'i6300esb.ko',ROOT/'watchdog.ko')


if __name__=='__main__':
    if sys.argv[1:]==['watchdog']:
        watchdog()
    else:
        build(ROOT/'modules')
