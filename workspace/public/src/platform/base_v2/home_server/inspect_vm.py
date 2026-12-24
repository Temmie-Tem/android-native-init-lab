"""Read-only virtual-disk audit and explicit, private dpkg recovery fixtures."""
import hmac
from pathlib import Path
import struct
import subprocess as sp
import sys
import tempfile

import lab

BASE='/.diskroot/'
LIVE=BASE+'server7.live/'
C=LIVE+'C/'
STATUS='var/lib/dpkg/status'


def image(work,raw,*,fault=None):
    model=lab.model
    assert raw.parent==work and work.parent==lab.WORK and work.resolve()==work
    assert raw.is_file() and not raw.is_symlink() and raw.stat().st_nlink==1
    assert raw.stat().st_size==model.SIZE
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        fs=Path(scratch)/'partition.ext4'
        with fs.open('xb') as f:f.truncate(model.END-model.FIRST)
        model.extent_copy(raw,fs,model.FIRST,model.END,0)
        sp.run(['e2fsck','-fn',fs],check=True)

        def read(name):return sp.check_output(['debugfs','-R','cat '+name,fs],stderr=sp.DEVNULL)
        a=read(BASE+'A/'+STATUS)
        assert len(a)>10000 and a==read(BASE+'B/'+STATUS)
        selector=read(LIVE+'server7.active')
        keys=read(LIVE+'server7.keys')
        for item,tag in [(selector,b'S7-C-02\0'),(keys,b'S7KEYS01')]:
            assert item.startswith(tag) and hmac.compare_digest(
                item[-32:], hmac.digest(bytes(32),item[:-32],'sha256'))
        assert keys[8:40]==selector[-32:]
        n=struct.unpack_from('<I',keys,40)[0]
        assert keys[44:44+n]==(work/'files/client.pub').read_bytes()
        status=read(C+STATUS)
        for name in (b'tree',b'sudo'):
            assert b'Package: '+name+b'\nStatus: install ok installed\n' in status
        if not fault:
            print('Read-only fsck, A/B status, C sudo/tree, selector and operator binding PASS')
            return
        assert fault in ('repair','repair-error') and raw.name=='repair.raw'
        def put(name,data,mode):
            tmp=Path(scratch)/'file'
            tmp.write_bytes(data)
            if read(name):model.debug(fs,'rm '+name,True)
            model.debug(fs,'write '+str(tmp)+' '+name,True)
            model.debug(fs,'set_inode_field '+name+' mode '+mode,True)
            assert read(name)==data
        put(C+STATUS,status.replace(b'Package: tree\nStatus: install ok installed\n',
                                    b'Package: tree\nStatus: install ok unpacked\n'), '0100644')
        if fault=='repair-error':
            put(C+'var/lib/dpkg/info/tree.postinst',b'#!/bin/sh\nexit 42\n','0100755')
        # Model a pending recovery bit on a complete, clean journal. Real
        # interrupted journal replay is covered by publication.py.
        model.check_fs(fs)
        with fs.open('rb') as f:
            f.seek(1024+0x60)
            flags,=struct.unpack('<I',f.read(4))
        assert not flags&4
        model.debug(fs,'set_super_value feature_incompat '+str(flags|4),True)
        model.extent_copy(fs,raw,0,model.END-model.FIRST,model.FIRST)


if __name__=='__main__':
    w=Path(sys.argv[1])
    assert sys.argv[2] in ('heat.raw','ufs.raw','repair.raw')
    image(w,w/sys.argv[2])
