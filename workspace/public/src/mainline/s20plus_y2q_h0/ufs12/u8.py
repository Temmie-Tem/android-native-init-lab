"""One cold G3/B transition on top of the U7c read-only host."""
from pathlib import Path

here = Path(__file__).resolve().parent


def install(src,mode,once):
    for name in ('mode8','proof8','uic8','model8','irq8'):
        (src/f'init/{name}.inc').write_bytes((here/f'{name}.inc').read_bytes())
    f = src/'init/y2q-read.c'
    s = f.read_text()
    assert '#define Y7_COLD 1' in s
    s = once(s,'#include "gate7.inc"','#define Y8_PROBE 1\n#include "gate7.inc"\nstatic unsigned int y8_pass;')
    s = once(s,'static int y7_sdev_init(', '#include "proof8.inc"\nstatic int y7_sdev_init(')
    s = once(s,'return link_rc = y7_init_link();\n}\n\nint y4_warm',
               'return link_rc = y8_qualify();\n}\n\nint y4_warm')
    s = once(s,'        if (!active)\n            wait_event_timeout(queued,READ_ONCE(waiting)',
             '''        if (!active && READ_ONCE(y8_requested)) {
            WRITE_ONCE(y8_requested,false);
            rc = y8_counts("after");
            y8_sample_rc = rc;
            complete(&y8_sampled);
            if (rc) break;
        }
        if (!active)
            wait_event_timeout(queued,READ_ONCE(y8_requested) || READ_ONCE(waiting)''')
    s = once(s,'    if (rc && published) {','''    if (!rc) rc = y8_after_jobs();
    if (rc && published) {''')
    s = once(s,'if (memcmp(hash,pins[0],32)) return -ESTALE;',
             'if (memcmp(hash,pins[0],32)) return y8_fail("identity_match",0,1,1,-ESTALE);')
    s = once(s,'static int y7_alloc(','''static int y8_fail(const char *,s64,s64,s64,int);
static int y7_alloc(''')
    s = once(s,'if (p[2] != io->lu || p[10] != 12 ||\n                get_unaligned_be64(p+11) != blocks[io->lu]) return -ERANGE;',
             '''if (p[2] != io->lu) return y8_fail("unit",p[2],io->lu,io->lu,-ERANGE);
            if (p[10] != 12) return y8_fail("log2_block",p[10],12,12,-ERANGE);
            if (get_unaligned_be64(p+11) != blocks[io->lu])
                return y8_fail("blocks",get_unaligned_be64(p+11),blocks[io->lu],blocks[io->lu],-ERANGE);''')
    s = once(s,'    if (io->op == Y_CAP && (get_unaligned_be64(s->data) != blocks[io->lu]-1 ||\n                            get_unaligned_be32(s->data+8) != 4096))\n        rc = -ERANGE;',
             '''    if (io->op == Y_CAP) {
        u64 last = get_unaligned_be64(s->data), limit = blocks[io->lu]-1;
        u32 size = get_unaligned_be32(s->data+8);
        if (last != limit) return y8_fail("last_lba",last,limit,limit,-ERANGE);
        if (size != 4096) return y8_fail("block_size",size,4096,4096,-ERANGE);
    }''')
    s = once(s,'    if (!swap_ready(&x,0,0,false) || !y2q_permit()) return -EPERM;',
             '    if (!swap_ready(&x,0,0,false) || !y2q_permit()) return y8_fail("base_before",0,1,1,-EPERM);')
    s = once(s,'    if (!swap_ready(&x,0,0,false)) return -EIO;',
             '    if (!swap_ready(&x,0,0,false)) return y8_fail("base_high",0,1,1,-EIO);')
    s = once(s,'    if (!swap_ready(&x,x.slot.list_dma,0,false)) return -EIO;',
             '    if (!swap_ready(&x,x.slot.list_dma,0,false)) return y8_fail("base_low",0,1,1,-EIO);')
    s = once(s,'    if (!swap_ready(&x,x.slot.list_dma,1,false) || !y2q_permit()) return -EBUSY;',
             '    if (!swap_ready(&x,x.slot.list_dma,1,false) || !y2q_permit()) return y8_fail("run",0,1,1,-EBUSY);')
    s = once(s,'    if (!swap_ready(&x,x.slot.list_dma,1,false)) return -EIO;',
             '    if (!swap_ready(&x,x.slot.list_dma,1,false)) return y8_fail("clear_is",0,1,1,-EIO);')
    s = once(s,'    reply_log(r,&info,','''    if (rc < 0 && rc != -EAGAIN)
        pr_info("U8 refuse check=reply kind=%u measured=%d limit=0 ocs=%x type=%x lu=%u/%u tag=%u/%u flags=%x ehs=%u n=%u rsp=%x status=%x\\n",
            s->io.op,rc,x.slot.list[32*t+8],r[0],r[2],s->io.lu,r[3],t,r[1],r[8],
            get_unaligned_be16(r+10),r[6],r[7]);
    reply_log(r,&info,''')
    s = once(s,'    if (rc || link_rc) return rc ?: link_rc;',
             '    if (rc || link_rc) return y8_fail("launch_or_link",rc ?: link_rc,0,0,rc ?: link_rc);')
    s = once(s,'    return rc ?: READ_ONCE(fault_rc);',
             '    rc = rc ?: READ_ONCE(fault_rc);\n    return rc ? y8_fail("disk_jobs",rc,0,0,rc) : 0;')
    f.write_text(s.replace('arm7','arm8').replace('U7 ','U8 ').replace('Y7_NEXT','Y8_NEXT').replace('u7-observe','u8-observe'))
    nop = src/'init/nop-list.h'
    guard = once(nop.read_text(),'u32 hcs, is;', 'u32 hcs, is, ie;')
    nop.write_text(once(guard,'!readl(b + REG_INTERRUPT_ENABLE)',
                        'readl(b + REG_INTERRUPT_ENABLE) == x->ie'))
    if mode == 'model':
        return
    core = src/'drivers/ufs/core/ufshcd.c'
    s = once(core.read_text(), 'static irqreturn_t ufshcd_intr(int irq, void *__hba)\n{',
             """extern bool y8_irq_owner;
extern irqreturn_t y8_irq(int, void *);
static irqreturn_t ufshcd_intr(int irq, void *__hba)
{
    if (smp_load_acquire(&y8_irq_owner)) return y8_irq(irq,__hba);""")
    core.write_text(s)
    q = src/'drivers/ufs/host/ufs-qcom.c'
    s = q.read_text()
    s = once(s,'/* The initial vendor profile is non-G4 series B. No HS request. */',
               '/* Fixed initial and target calibration: HS-G3 series B. */')
    s = once(s,'if (mode != PHY_MODE_UFS_HS_A || host->phy_gear != UFS_HS_G4)\n\t\treturn -EINVAL;',
               '''if (mode != PHY_MODE_UFS_HS_B || host->phy_gear != UFS_HS_G3) {
		pr_info("U8 refuse check=phy measured=%u/%u limit=%u/3\\n",mode,host->phy_gear,PHY_MODE_UFS_HS_B);
		return -EINVAL;
	}''')
    s = once(s,'host->phy_gear != UFS_HS_G4 ||\n\t    host->host_params.hs_rate != PA_HS_MODE_A || hba->lanes_per_direction != 2) {',
               '''host->phy_gear != UFS_HS_G3 ||
	    host->host_params.hs_rate != PA_HS_MODE_B || hba->lanes_per_direction != 2) {
		pr_info("U8 refuse check=hardware_profile measured=%u/%u/%u/%u limit=4/3/2/2\\n",
			host->hw_ver.major,host->phy_gear,host->host_params.hs_rate,hba->lanes_per_direction);''')
    q.write_text(s.replace('U7 ','U8 ') + '\n' + (here/'qcom8.inc').read_text())
    for f in ('ufs/core/ufshcd.c','phy/qualcomm/phy-qcom-qmp-ufs.c','soc/qcom/rpmh-rsc.c'):
        path = src/'drivers'/f
        path.write_text(path.read_text().replace('U7 ','U8 '))
