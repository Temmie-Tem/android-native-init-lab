"""Assemble a credential-disjoint VM adapter using the retained RO fixture."""
import os
import shutil
import subprocess as sp
import sys

from build_export import BOARD, DONOR, HERE, WORK, keys, payload, require, ro, sha, sk

os.umask(0o077)
require(sys.argv[1:] in ([],['armed']),'optional armed variant')
armed=bool(sys.argv[1:])
if armed:
    from build_armed import WORK as build, KERNEL
    BOARD=build/'board'
    v=build/'stream'
    v.mkdir(mode=0o700,exist_ok=True)
    require(sha(WORK/'vm/Image')==KERNEL and
            sha(WORK/'vm/guard.ko')=='e1ef48f2ebf76e0ceb68aa02a4fbe46acfa08e2e98ea5f17dd6e1b46ce47ad03',
            'VM ABI drift')
else:
    build=WORK
    v=WORK/'vm'
old=ro.WORK/'vm-ch6o8xqd'
vm=WORK/'vm'
if not (vm/'keys').exists():
    keys(vm/'keys')
require(sk.unpack((BOARD/'init.cpio.gz').read_bytes())['export/serve'][0]==(build/'listen').read_bytes(),'server drift')
if armed:
    require(sha(HERE/'serve.inc')==sha(BOARD/'serve.inc'),'rebuild the board before its VM')
else:
    shutil.copyfile(HERE/'serve.inc',v/'serve.inc')
prefix=(old/'init.c').read_text().split('/* Read-only RAM child.')[0]
(v/'init.c').write_text(prefix+(HERE/'vm_init.c').read_text())
for name in (('init',) if armed else ('init','restore')):
    source=v/'init.c' if name=='init' else HERE/'restore.c'
    sp.run(['aarch64-linux-gnu-gcc','-O2','-static','-Wall','-Werror','-Wno-unused-function',
            '-DRO_VM',*(['-DL2_DEFERRED'] if armed else []),'-I',BOARD,'-I',ro.SRC/'native-init',source,'-o',v/name],check=True)
    sp.run(['file',v/name],check=True)
require(sha(DONOR/'files.tar')=='f52a8053df3d8414b88bd7b72b852481b79b7cb4e61c2fbd5850810d4bbb7943',
        'December archive drift')
if not (DONOR/'restored.ext4').exists():
    sp.run([sys.executable,'-B',HERE/'restore.py',DONOR/'files.tar','fixture'],check=True)
ram=sk.unpack((old/'init.cpio.gz').read_bytes())
ram['init']=((v/'init').read_bytes(),*ram['init'][1:])
require(ram['g0q_ml030.ko'][0]==(vm/'guard.ko').read_bytes(),'guard drift')
old_uuid=ram['l2.uuid']
with (DONOR/'restored.ext4').open('rb') as f:
    f.seek(1128)
    ram['l2.uuid']=(f.read(16),*ram['l2.uuid'][1:])
ram.update(payload(vm/'keys','listen',build))
(v/'export.gz').write_bytes(sk.archive(ram))

ram['l2.uuid']=old_uuid
del ram['archiver/bin/tar']
(v/'fail.gz').write_bytes(sk.archive(ram))
