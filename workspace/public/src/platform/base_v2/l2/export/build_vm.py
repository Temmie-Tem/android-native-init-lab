"""Assemble a credential-disjoint VM adapter using the retained RO fixture."""
import os
import shutil
import subprocess as sp
import sys

from build_export import BOARD, DONOR, HERE, WORK, keys, payload, require, ro, sha, sk

os.umask(0o077)
v=WORK/'vm'
old=ro.WORK/'vm-ch6o8xqd'
if not (v/'keys').exists():
    keys(v/'keys')
require(sk.unpack((BOARD/'init.cpio.gz').read_bytes())['export/serve'][0]==(WORK/'listen').read_bytes(),'server drift')
shutil.copyfile(HERE/'serve.inc',BOARD/'serve.inc')
prefix=(old/'init.c').read_text().split('/* Read-only RAM child.')[0]
(v/'init.c').write_text(prefix+(HERE/'vm_init.c').read_text())
for name in ('init','restore'):
    source=v/'init.c' if name=='init' else HERE/'restore.c'
    sp.run(['aarch64-linux-gnu-gcc','-O2','-static','-Wall','-Werror','-Wno-unused-function',
            '-DRO_VM','-I',BOARD,'-I',ro.SRC/'native-init',source,'-o',v/name],check=True)
    sp.run(['file',v/name],check=True)
require(sha(DONOR/'files.tar')=='f52a8053df3d8414b88bd7b72b852481b79b7cb4e61c2fbd5850810d4bbb7943',
        'December archive drift')
if not (DONOR/'restored.ext4').exists():
    sp.run([sys.executable,'-B',HERE/'restore.py',DONOR/'files.tar','fixture'],check=True)
ram=sk.unpack((old/'init.cpio.gz').read_bytes())
ram['init']=((v/'init').read_bytes(),*ram['init'][1:])
require(ram['g0q_ml030.ko'][0]==(v/'guard.ko').read_bytes(),'guard drift')
old_uuid=ram['l2.uuid']
with (DONOR/'restored.ext4').open('rb') as f:
    f.seek(1128)
    ram['l2.uuid']=(f.read(16),*ram['l2.uuid'][1:])
ram.update(payload(v/'keys','listen'))
(v/'export.gz').write_bytes(sk.archive(ram))

ram['l2.uuid']=old_uuid
del ram['archiver/bin/tar']
(v/'fail.gz').write_bytes(sk.archive(ram))
