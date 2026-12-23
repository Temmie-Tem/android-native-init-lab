"""Populate a disposable phone-sized GPT model using a RO signed tar in a guest."""
import os
import re
import json
import struct
import subprocess as sp
import cuts
from cuts import model, image, OLD, backup, HERE, require
from seed import OUT
import hashlib

LAB=OUT/'media'


def prepare():
    cuts.W=LAB
    LAB.mkdir()
    disk,pins=model.fixture(LAB)
    fs=LAB/'clean.ext4'
    src=backup()
    sp.run(['aarch64-linux-gnu-gcc','-O2','-static','-Wall','-Werror','-I',OLD/'board',
            HERE.parents[1]/'l2/export/restore.c','-o',LAB/'restore'],check=True)
    blobs={'init':(LAB/'restore').read_bytes(),'disk.ko':(OLD/'vm/plain/virtio_blk.ko').read_bytes(),'restore':b''}
    for p in (OLD/'donor/capsule').rglob('*'):
        if p.is_file(): blobs['archiver/'+str(p.relative_to(OLD/'donor/capsule'))]=p.read_bytes()
    image(LAB/'install.gz',blobs)
    data,_=cuts.run('populate','install',[(src,False),(fs,True)])
    require('RESTORE UNMOUNTED' in data,'populate')
    target='/var/lib/.s22-l2-nonce'
    (LAB/'nonce').write_bytes(pins['nonce'])
    model.debug(fs,f'write {LAB}/nonce {target}',True)
    for k,v in [('uid',0),('gid',0),('mode','0100600')]:
        model.debug(fs,f'set_inode_field {target} {k} {v}',True)
    model.check_fs(fs)
    model.extent_copy(fs,disk,0,model.END-model.FIRST,model.FIRST)
    pins['first']=model.first(disk)
    with fs.open('rb') as f:
        pins['inode8']=os.pread(f.fileno(),256,struct.unpack('<Q',pins['itable'])[0]*4096+0x700)
    info=dict(lib_inode=int(re.search(r'Inode: (\d+)',model.debug(fs,'stat /var/lib'))[1]),
              map_sha256=hashlib.sha256(b''.join(pins[k] for k in ['first','itable','inode8','leaf','journal'])).hexdigest())
    (LAB/'model.json').write_text(json.dumps(info))
    for key in ('uuid','pair'): (LAB/key).write_bytes(pins[key])
    print('Verified model prepared',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    prepare()
