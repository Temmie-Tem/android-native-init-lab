"""Render a single-owner cold link. No scsi_add_host, media discovery or PM."""
from pathlib import Path
import hashlib
import json
import shutil
import zlib

here = Path(__file__).resolve().parent
public = here.parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def install(src,mode,modify,once,capture):
    dest = src/'init'
    g = public/'mainline/s22plus_ufs_upstream_h0/g0q_ufs_gate.h'
    policy = public/'platform/base_v2/l2/ro/policy.h'
    helper = here.parent/'ufs-link/nop-list.h'
    assert digest(g.read_bytes()) == '8a5b7e059798fd1804c226b22825c8fea1e9fc6f95a49782ea24abde2f5471c0'
    assert digest(policy.read_bytes()) == 'd215677aee7a3359f3c30d9c8be97d8ac0fbde28f4bc2b232fee1884b2528cab'
    assert digest(helper.read_bytes()) == 'cdf55d86761c98c44cf4a859955c56cffaa0d7c00caec4095e183bcd8ecd658b'
    h = g.read_text()
    (dest/'pure.h').write_text(h[h.index('#define G0Q_GATE_DEVICE_WLUN'):h.index('/* Existing report ABI')] +
        h[h.index('static inline int g0q_gate_scsi_allowed'):h.index('#define G0Q_GATE_NATIVE_FIRST')] +
        h[h.index('static inline int g0q_gate_devman_allowed'):h.index('#ifdef __KERNEL__')])
    shutil.copyfile(policy,dest/'policy.h')
    (dest/'backup_cdb.h').write_text('''static inline int backup_media_read(const unsigned char *c, unsigned n, unsigned lun)
{
    static const u8 fixed[10] = {0x28,[5]=1,[8]=1};
    return !lun && n==10 && !memcmp(c,fixed,10);
}
''')
    slot = (helper.parent/'nop.h').read_text()
    (dest/'slot.h').write_text('#include <linux/dma-mapping.h>\n'+
        slot[slot.index('struct y2q_nop_slot'):slot.index('struct y2q_link_report')])
    (dest/'nop-list.h').write_text(helper.read_text().split('static bool swap_list(')[0])
    capture = Path(capture)
    receipt = json.loads((capture/'inventory.json').read_text())
    assert not receipt['unverified'] and receipt['disks']['sda']['blocks']==62458880
    raw = (capture/'sda-headers.stdout.bin').read_bytes()
    assert digest(raw) == receipt['disks']['sda']['gpt']['spans']['headers']['sha256']
    head = raw[4096:8192]
    assert head[:8]==b'EFI PART' and zlib.crc32(head[:16]+bytes(4)+head[20:92])==int.from_bytes(head[16:20],'little')
    (dest/'header-sha.h').write_text('static const u8 expected[32]={'+','.join(map(str,hashlib.sha256(head).digest()))+'};\n')
    (src.parent/'private-header.sha256').write_text(digest(head)+'\n')
    (dest/'y2q-read.c').write_text((here/'read.c').read_text()+'\n'+(here/'queue.inc').read_text())
    modify(src,'init/Makefile',lambda s:s+'\nobj-y += y2q-read.o\n')
    if mode == 'board':
        from upstream import board
        board(src,modify,once)
