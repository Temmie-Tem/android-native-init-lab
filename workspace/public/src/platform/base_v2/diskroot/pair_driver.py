"""Materialize just the guarded station module or its PCI test adapter."""
from s1 import HERE, MOD, WORK, kbuild, only, require, sha, sp, shutil
from draft import render
import pci

OUT=WORK.parent/'diskroot3'


def owner(out,virtual=False):
    shutil.copyfile(HERE/'owner.inc',out/'owner.inc')
    flags='-DS2_PAIR'+(' -DPAIR_PCI_TEST' if virtual else '')
    with (out/'Kbuild').open('a') as f:
        print('CFLAGS_ufshcd.o += '+flags,file=f)
    if not virtual:
        hand=out/'g0q_handover.c'
        hand.write_text(only(hand.read_text(),'set_disk_ro(disk, true);', """{
        extern int s2_hold_ro(struct gendisk *disk);
        rc = s2_hold_ro(disk);
        if (rc) {
            fput(file);
            goto out_host;
        }
    }"""))
        h=out/'g0q_native_mount.h'
        h.write_text(only(h.read_text(),'set_disk_ro(disk, true);',
                          '/* Keep the part0 hold acquired before GPT validation. */'))
        require(all('set_disk_ro(' not in x.read_text() for x in (hand,h)),'wrong lock')
    init=out/('ufshcd-pci.c' if virtual else 'g0q_handover.c')
    anchor='int rc = g0q_ufshcd_core_init();' if virtual else 'work.core_rc = g0q_ufshcd_core_init();'
    init.write_text(only(init.read_text(),anchor,'''extern void s2_claim_owner(void);
    s2_claim_owner();
    '''+anchor))
    # Only the conventional queue can ever have a write exception.
    core=out/'ufshcd.c'
    core.write_text(only(only(core.read_text(),'static bool use_mcq_mode = true;',
                              'static bool use_mcq_mode;'),
                         'module_param(use_mcq_mode, bool, 0644);',
                         'module_param(use_mcq_mode, bool, 0400);'))


def cold(out):
    # A future post-write first-block hash cannot be hardcoded. Reject
    # mismatched geometry, both GPTs, UUID, features, state and journal.
    # The host joins the full post map only after both signed receipts.
    out.mkdir()
    for p in MOD.iterdir():
        if p.name=='Kbuild' or (p.suffix in ('.h','.c') and not p.name.endswith('.mod.c')):
            shutil.copyfile(p,out/p.name)
    structural_super(out)


def structural_super(out):
    h=out/'g0q_native_mount.h'
    c=h.read_text()
    u=c[c.index('static const u8 g0q_native_uuid'):c.index('extern void g0q_gate_write_window')]
    check=c[c.index('static bool g0q_super_ok'):c.index('#else\n#define g0q_claim_put')]
    a=c.index('static const u8 g0q_super_pinned')
    b=c.index('};',a)+2
    c=c[:a]+u+check+c[b:]
    start=c.index('rc = work.sb_rc = read_digest(part')
    end=c.index('#endif',start)
    c=c[:start]+'''{
        void *page = (void *)__get_free_page(GFP_KERNEL);
        rc = page ? g0q_read_page(part,0,page,until) : -ENOMEM;
        if (!rc && !g0q_super_ok(page,true)) rc = -EUCLEAN;
        if (!rc) sha256(page,G0Q_BLOCK,work.sb);
        if (page) free_page((unsigned long)page);
        work.sb_rc = rc;
    }
'''+c[end:]
    h.write_text(c)


def build(role):
    require(role in ('write','cold','pci-write'),'role')
    if role=='pci-write':
        pci.module(OUT/role,True,prepare=lambda out: owner(out,True))
        return
    target=OUT/role/'driver'
    target.parent.mkdir(exist_ok=True)
    if role=='write':
        render(target)
        owner(target)
    else:
        cold(target)
    kbuild(target)
    mod=target/'g0q_ml030.ko'
    syms=sp.check_output(['aarch64-linux-gnu-nm',mod])
    require((b'__param_window' in syms)==(role=='write') and b'__param_handoff_partition' in syms
            and b'g0q_gate_write_window' not in syms and b'ufshcd_pci_probe' not in syms
            and b's2_live_owner' not in syms,'wrong board symbols')
    sp.run(['file',mod],check=True)
    print(role,sha(mod))


if __name__=='__main__':
    import sys
    for role in sys.argv[1:]:
        build(role)
