"""Offline FYG8 server2. The pinned server1 Image already forces clk_ignore_unused."""
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zlib

import server1 as first
from server1 import ARM, HERE, INITRD, RAM, TREE, U, base, require, sha, sk
from mainline.s22plus_wdt_h0.session.build import credentials
from s22plus_native_records_v3 import pin, publish, read, verify

SOURCE = first.DEST
WORK = first.WORK = base.WORK = RAM.with_name('server2')
DEST = first.DEST = SOURCE.with_name('server2')
CMDLINE = ('rdinit=/init clk_ignore_unused pd_ignore_unused ignore_loglevel '
           'console=ttyGS0,115200 console=tty0 panic=5 watchdog_thresh=5 log_buf_len=4M')
IMAGE = '3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca'
DTB = '72dd97150211a4bd2f7fedeba2513d77630c987136c751745429000a0aba818e'
BOARD = '69bbce22e257c596f94d96f0f0e7e5951341efd23651e179e04830a51a0a60e4'
SHORT = '315339f0cfbb69a637ea985c596e2edca2d2fb54505f77995026bbda608f4347'


def donor():
    src = SOURCE/'boot.img'
    require(sha(src)=='37bb13fb972a3db0c3bc6125b8256da30de998bd8c6c60e68b7a2c77d9535acf'
            and sha(SOURCE/'delivery.json')=='e068e897050f1199764f007d11eb4603bd679479d339fea21a6502f915ef8ecd',
            'wrong server1')
    boot = src.read_bytes()
    for file, digest, name in ((ARM/'Image',IMAGE,'Image'), (TREE,DTB,'dtb')):
        require(sha(file)==digest and boot.count(file.read_bytes())==1,'embedded input drift')
        shutil.copyfile(file,WORK/name)
    kernel = (WORK/'Image').read_bytes()
    cfg = zlib.decompress(kernel[kernel.index(b'IKCFG_ST')+8:],31)
    require(cfg==(RAM/'kernel-build/.config').read_bytes() and
            'CONFIG_CMDLINE_FORCE=y' in cfg.decode().splitlines() and
            f'CONFIG_CMDLINE="{CMDLINE}"' in cfg.decode().splitlines(),'command line differs')
    magic = bytes.fromhex('28b52ffd')
    require(boot.count(magic)==1,'ambiguous embedded zstd')
    start = boot.index(magic)
    archive = boot[start:start+21062404]
    require(hashlib.sha256(archive).hexdigest()==BOARD,'wrong server1 archive')
    raw = sp.check_output(['zstd','-dc'],input=archive)
    return sk.unpack(gzip.compress(raw,mtime=0))


def add_tool(ram):
    # Keep resident-ssh pinned to CPU 3. Only a fixed, non-root benchmark can
    # run in this separate cpuset. The socket neither starts nor gates SSH.
    def add(path,data,mode=0o100644):
        name='debian/'+path
        require(name not in ram,'unexpected existing '+path)
        ram[name]=(data.encode() if isinstance(data,str) else data,mode,0,0,0)

    add('usr/bin/memlat',(WORK/'memlat').read_bytes(),0o100755)
    add(U+'resident.target.wants',b'',0o40755)
    add(U+'resident.target.wants/memlat.socket','../memlat.socket',0o120777)
    add(U+'memlat.socket','''[Unit]
DefaultDependencies=no
[Socket]
ListenStream=/run/memlat.sock
SocketUser=lab
SocketMode=0600
MaxConnections=1
Accept=yes
''')
    add(U+'memlat@.service','''[Unit]
DefaultDependencies=no
[Service]
User=lab
Group=lab
ExecStart=/usr/bin/memlat --worker
StandardInput=socket
StandardOutput=socket
StandardError=journal
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_UNIX
MemoryMax=96M
TasksMax=1
AllowedCPUs=0-7
RuntimeMaxSec=120s
LimitCORE=0
''')


def emit(out, ram, binding):
    out.mkdir(exist_ok=True)
    ram['identity/binding']=(binding,*ram['identity/binding'][1:])
    (out/'init').write_bytes(ram['init'][0])
    (out/'init.cpio.gz').write_bytes(sk.archive(ram))
    base.compress(out)
    print(out.name,sha(out/INITRD),flush=True)


def build():
    first.prepare()
    (WORK/'delivery.json').rename(WORK/'template.json')
    sp.run(['aarch64-linux-gnu-gcc','-std=gnu11','-O3','-Wall','-Wextra','-Werror',
            '-fno-strict-aliasing','-static','-s',HERE/'memlat.c','-o',WORK/'memlat'],check=True)
    info=sp.check_output(['file',WORK/'memlat'],text=True)
    require('ARM aarch64' in info and 'statically linked' in info,'not static arm64')
    print(info.strip(),flush=True)
    original=donor()
    board=dict(original)
    add_tool(board)
    keys=WORK/'station'
    credentials(keys)
    prior=read(SOURCE/'delivery.json')
    for k in ('server.key','server.crt','client.crt','wifi.key','binding'):
        member=k if k=='wifi.key' else 'identity/'+k
        board[member]=((keys/k).read_bytes(),*original[member][1:])
    changed={name for name in original if original[name]!=board[name]}
    require(changed=={'wifi.key','identity/binding','identity/server.crt','identity/client.crt',
                      'identity/server.key'},'unexpected change in server1')
    require(all((keys/'client.key').read_bytes() not in data[0] for data in board.values()),'client in guest')
    prior.update(credentials={k:pin(keys/k) for k in prior['credentials']},
                 wifi_key=pin(keys/'wifi.key'),binding=pin(keys/'binding'))
    publish(WORK/'delivery.json',prior)
    # Reuse the original 300 s armed test fixture. Its public credentials
    # and board substitutes never enter the delivery.
    src=ARM/'vm-blocked'
    out=WORK/'vm-short'
    require(sha(src/INITRD)==SHORT and
            base.unpack_initrd(src/INITRD)==gzip.decompress((src/'init.cpio.gz').read_bytes()),'short VM')
    vm=sk.unpack((src/'init.cpio.gz').read_bytes())
    out.mkdir()
    for name in ('board.inc','peer_constants.h'):
        shutil.copyfile(src/name,out/name)
    shutil.copytree(src/'keys',out/'keys')
    first.overlay(vm,out)
    add_tool(vm)
    different={k for k in board.keys()|vm.keys() if k.startswith('debian/') and board.get(k)!=vm.get(k)}
    require(different=={'debian/'+U+'resident-'+x+'.service' for x in ('keys','ssh','http')},'VM Debian drift')
    for k in different:
        data,*meta=board[k]
        require((data.replace(b'StandardError=journal',b'StandardError=tty\nTTYPath=/dev/ttyAMA0'),*meta)==vm[k],
                'service change')
    # Bounded kernel-log check executed only by the VM's existing diagnostic hook.
    vm['debian/fault.sh']=(b"""busybox dmesg | grep -F 'clk: Not disabling unused clocks'
""",0o100644,0,0,0)
    stamp=os.urandom(32)
    (out/'keys/binding').write_bytes(stamp)
    emit(out,vm,stamp)
    emit(WORK/'board-final',board,(keys/'binding').read_bytes())


if __name__=='__main__':
    os.umask(0o077)
    WORK.mkdir(mode=0o700,exist_ok=True)
    os.environ.update(TMPDIR=str(WORK),GIT_OPTIONAL_LOCKS='0',DEBUGINFOD_URLS='')
    {'build':build,'loader':first.loader,'pack':first.pack}[sys.argv[1]]()
