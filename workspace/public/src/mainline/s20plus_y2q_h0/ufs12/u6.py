"""One paired inventory followed only on clean warm stop by one cold link."""
import hashlib
import json
from pathlib import Path
import struct
import zlib

here = Path(__file__).resolve().parent


def reference(src, capture):
    """Bind the actual two arrays including final-block slack, not a guessed tail."""
    inv = json.loads((capture/'inventory.json').read_text())
    disks = inv['disks']
    assert not inv['unverified']
    sizes = [62458880, 2048, 2048, 15360]
    assert sorted((v['lun'],v['blocks'],v['logical']) for v in disks.values()) == [
        (i,n,4096) for i,n in enumerate(sizes)]
    sectors = {}
    for key,ranges in [('headers',[[0,2],[62458879,1]]), ('arrays',[[2,2],[62458847,2]])]:
        span = disks['sda']['gpt']['spans'][key]
        raw = (capture/f'sda-{key}.stdout.bin').read_bytes()
        assert span['ranges'] == ranges and hashlib.sha256(raw).hexdigest() == span['sha256']
        for lba,count in ranges:
            for i in range(count):
                sectors[lba+i],raw = raw[:4096],raw[4096:]
                assert len(sectors[lba+i]) == 4096
        assert not raw
    assert sectors[0][510:512] == b'\x55\xaa'
    assert sectors[1][56:72] == sectors[62458879][56:72]
    assert (sectors[2],sectors[3]) == (sectors[62458847],sectors[62458848])
    for this,other,entries in [(1,62458879,2),(62458879,1,62458847)]:
        h = sectors[this]
        assert h[:8] == b'EFI PART' and struct.unpack_from('<II',h,12) == (
            92,zlib.crc32(h[:16]+bytes(4)+h[20:92]))
        assert struct.unpack_from('<QQQQ',h,24) == (this,other,6,62458846)
        assert struct.unpack_from('<QIII',h,72) == (
            entries,44,128,zlib.crc32((sectors[2]+sectors[3])[:44*128]))
    order = [1,2,3,0,62458879,62458847,62458848]
    pins = ',\n'.join('{'+','.join(map(str,hashlib.sha256(sectors[i]).digest()))+'}' for i in order)
    header = ('static const u64 blocks[] = {'+','.join(map(str,sizes))+'};\n'
              'static const u32 lbas[] = {'+','.join(map(str,order))+'};\n'
              'static const u8 pins[][32] = {\n'+pins+'};\n')
    (src/'init/inventory6.h').write_text(header)
    (src.parent/'fixture-gpt').write_bytes(b''.join(sectors[i] for i in sorted(order)))


def apply(src, mode, once, capture):
    reference(src, Path(capture))
    for name in ('reply.inc','reply_log.inc','reply_model.inc'):
        (src/'init'/name).write_bytes((here/name).read_bytes())
    file = src/'init/y2q-read.c'
    s = file.read_text()
    # Keep the U5 sampler, arm, stage receipts, swap, bounded stop and CPU selection.
    s = s[:s.index('enum step {')] + s[s.index('static struct y2q_swap x;'):]
    s = s.replace('#include "pure.h"\n#include "policy.h"\n','').replace('#include "header-sha.h"\n','')
    s = once(s,'static bool read_sent;','')
    s = (s[:s.index('/* Check the complete wire')] + (here/'gate6.inc').read_text() +
         (here/'inventory6.inc').read_text() + '\n' + s[s.index('/* The generic core'):])
    s = once(s,'/* One owned list after cold link.', '/* Two disjoint pinned lists.')
    s = once(s,'issued==1 && !read_sent &&','issued==1 &&')
    s = once(s,'a busy firmware queue or issue a second media read.', 'a busy firmware queue or enter cold setup on failure.')
    i = s.index('    rc=sequence();')
    j = s.index('static atomic_t taken',i)
    warm = s[i:s.index('    if (!rc) {',i)]
    warm = once(warm,'rc=sequence();','rc=sequence(false);')
    warm = once(warm,'(void)y5_stage("stop");','if (y5_stage("warm-stop") && !rc) rc=-ECANCELED;')
    s = s[:i] + warm + '''    y2q_ufs_note("warm_stopped=1\\n");
    return rc;
}

''' + s[j:]
    s = once(s,'rc=sequence();','rc=sequence(true);')
    s = once(s,'(void)y5_stage("stop");','if (y5_stage("cold-stop") && !rc) rc=-ECANCELED;')
    s = once(s,'x.slot.command_dma || !x.slot.list_dma)', '''x.slot.command_dma || !x.slot.list_dma ||
        !y4_mapped(dev,x.slot.list,x.slot.list_dma) ||
        !y4_mapped(dev,x.slot.command,x.slot.command_dma) ||
        !y4_mapped(dev,payload,bus))''')
    i = s.index('        if (rc!=-ENOLINK)')
    j = s.index('        writel(readl(b+0x20)',i)
    s = s[:i]+'''        if (rc) return rc;
        if (y5_stage("cold-retire")) return -EPERM;
        if (readl(b+0x58) || readl(b+0x78) || readl(b+0x34) ||
            readl(b+0x60) || readl(b+0x80)) return -EBUSY;
        /* PCI retains the base with HCE=0. Model the board BCR. */
        writel(0,b+0x50);
        if (inject("cold-fail")) return -ENOLINK;
''' + s[j:]
    s = once(s,'    return y2q_owned(&pdev->dev,b);','''    int result = y2q_owned(&pdev->dev,b);
    y2q_ufs_note("read_rc=%d\\n",result);
    return result;''')
    file.write_text(s.replace('arm5','arm6').replace('U5 ', 'U6 ').replace('Y5_NEXT','Y6_NEXT'))
    if mode == 'model':
        return
    file = src/'drivers/ufs/core/ufshcd.c'
    s = once(file.read_text(),'if (err != -ENOLINK) {\n\t\ty2q_ufs_note', 'if (err) {\n\t\ty2q_ufs_note')
    # Warm stop already cleared RUN and HCE. Verify, never replay that control.
    i = s.index('\tufshcd_writel(hba, 0, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);',s.index('static int y2q_retire('))
    j = s.index('/* No UTP list',i)
    s = s[:i]+'''    return ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
           ufshcd_readl(hba, REG_UTP_TASK_REQ_LIST_RUN_STOP) ||
           ufshcd_readl(hba, REG_CONTROLLER_ENABLE) ? -EBUSY : 0;
}

''' + s[j:]
    s = once(s,'u32 val;\n\tbool mapped = y2q_stream_report(routes);','bool mapped = y2q_stream_report(routes);')
    # A lost LINK receipt must not start the diagnostic GET loop either.
    s = once(s,'if (powered && rc >= 0 && !y3_timeout) {',
             'if (powered && rc >= 0 && !y3_timeout) {\n\t\t\tif (y5_stage("cold-pa")) return -ECANCELED;')
    file.write_text(s)
    for name in ('ufs/core/ufshcd.c','ufs/host/ufs-qcom.c','phy/qualcomm/phy-qcom-qmp-ufs.c',
                 'regulator/qcom-rpmh-regulator.c','soc/qcom/rpmh-rsc.c'):
        f = src/'drivers'/name
        f.write_text(f.read_text().replace('U5 ', 'U6 '))
