"""Replay v2 on PCI UFS with the board's GD lock instead of the VM's BD lock."""
from pathlib import Path
import os
import re
import hmac
import struct
import subprocess, sys, shutil, hashlib
import tempfile
from virtual import boot, model, verify_trace, WORK, require
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def only(s,a,b):
    require(s.count(a)==1,"v2 anchor")
    return s.replace(a,b)

def test():
    old=WORK.parent/'diskroot2'
    inp=Path((old/'real.log').read_text().splitlines()[0])
    out=Path(tempfile.mkdtemp(dir=WORK.parent/'diskroot3',prefix='gd-v2-'))
    print(out,flush=True)
    m=out/'pci'
    m.mkdir()
    for p in (old/'pci-write').iterdir():
        if p.name=='Kbuild' or (p.suffix in ('.h','.c','.inc') and not p.name.endswith('.mod.c')):
            shutil.copyfile(p,m/p.name)
    require(sha(m/'window.inc')=='59ac3150172a5b7fede0ab9fab296fe4e3c07d113057bd5811bbdcad52f828da'
            and sha(inp/'write')=='ecd1367e15514ccae185e3a557b87bf3ce135bc771ed1d7b8a1f4a9ba3ff7652','v2 fixture')
    p=m/'window.inc'
    c=only(p.read_text(),'p = file_bdev(part);','''p = file_bdev(part);
    /* PCI only. Replace the old fixture's part0 flag by the board lock
     * at begin. Earlier RO reads have the same effective protection. */
    set_disk_ro(p->bd_disk, true);
    bdev_clear_flag(p->bd_disk->part0, BD_READ_ONLY);''')
    p.write_text(c)
    # Only the fixture's l2_device result is instrumented. Trace the
    # actual BLKROGET value instead of attributing a failed end to begin.
    for f in inp.iterdir():
        if f.suffix in ('.c','.h','.inc'):
            shutil.copyfile(f,out/f.name)
    src=out/'identity.inc'
    src.write_text(only(src.read_text(),'!ioctl(fd, BLKROGET, &readonly) && readonly == ro;',
        r'''!ioctl(fd, BLKROGET, &readonly) &&
           (dprintf(1,"VM expected=%d actual=%d\n",ro,readonly),readonly == ro);'''))
    subprocess.run(['aarch64-linux-gnu-gcc','-O2','-std=gnu11','-static','-Werror','-Wall','-Wno-unused-function',
                    '-DPAIR_VM','-DNONCE_WRITER','-I',Path(__file__).resolve().parents[3]/'native-init',
                    out/'init.c','-o',out/'write'],check=True)
    subprocess.run([sys.executable,'-B','-c','from s1 import kbuild,sys,base; kbuild(base.Path(sys.argv[1]))',m],cwd=Path(__file__).resolve().parent,check=True)
    inputs={'sd_mod.ko':(WORK/'sd/sd_mod.ko').read_bytes(),'g0q_ml030.ko':(m/'g0q_ml030.ko').read_bytes(),
            'init':(out/'write').read_bytes(),'wifi.key':bytes(32),'l2.gpt':model.pair(),
            'l2.uuid':model.first(inp/'clean.raw')[1128:1144],'nonce':(inp/'nonce').read_bytes()}
    _,log,trace=boot(out,'v2',inp/'clean.raw',{},'s2',fixture_blobs=inputs)
    boot_id=re.search('VM id=(.*)',log)[1]
    body=b''.join(bytes.fromhex(re.search('s2-%s=(.*)'%i,log)[1]) for i in range(7))
    require(hmac.digest(bytes(32),b'S2REPORT'+boot_id.encode()+b'\n'+body,'sha256').hex()==
            re.search('s2-mac=(.*)',log)[1],'v2 MAC')
    require(struct.unpack_from('<16I',body)==(2,1,117,4)+(0,)*12 and
            'VM expected=0 actual=1' in log and
            'VM end 256' in log,'unexpected failure')
    flush=r'^ufs_exec_scsi_cmd slot \d+, lun 0x0+, opcode 0x35.*$'
    other,n=re.subn(flush,'',trace,flags=re.M)
    require(n==1 and verify_trace(other,False)==(0,0,0),'v2 trace')
    print('v2 GD_READ_ONLY reproduced phase 4 EUCLEAN, zero receipt, one flush, no data writes')

if __name__=='__main__':
    os.umask(0o077)
    test()
