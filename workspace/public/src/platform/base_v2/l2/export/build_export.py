"""Offline overlay on the retained early ACM L2 reader in this worktree."""
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ed25519

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'ro'))
import build_ro as ro
from build_ro import only, require, sha, sk

WORK = ro.WORK.parent/'l2export'
BOARD = WORK/'board'
DONOR = WORK/'donor'


def keys(folder):
    folder.mkdir(mode=0o700)
    for name in ('client','server'):
        key=ed25519.Ed25519PrivateKey.generate()
        subject=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'L2 '+name)])
        cert=(x509.CertificateBuilder().issuer_name(subject).subject_name(subject)
              .public_key(key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(datetime(2026,1,1,tzinfo=timezone.utc))
              .not_valid_after(datetime(2028,1,1,tzinfo=timezone.utc)).sign(key,None))
        (folder/(name+'.key')).write_bytes(key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
        (folder/(name+'.crt')).write_bytes(cert.public_bytes(ser.Encoding.PEM))
        if name=='client':
            (folder/'client.der').write_bytes(cert.public_bytes(ser.Encoding.DER))


def server(adapter, dest=WORK):
    env=dict(os.environ,CGO_ENABLED='0',GOARCH='arm64',GOOS='linux',GOENV='off',
             GOPROXY='off',GOSUMDB='off',GOTOOLCHAIN='local',GOCACHE=str(WORK/'gocache'),
             GOROOT=str(WORK/'go'),GOMAXPROCS='4',TMPDIR=str(WORK/'tmp'))
    sp.run([WORK/'go/bin/go','build','-p','4','-trimpath','-buildvcs=false','-ldflags=-s -w -buildid=',
            '-o',dest/adapter,HERE/'server.go',HERE/(adapter+'.go')],env=env,check=True)
    sp.run(['file',dest/adapter],check=True)


def payload(credentials,adapter, dest=WORK):
    rows={'archiver':(b'',0o40700,0,0,0),'archiver/native':(b'',0o40700,0,0,0),
          'export':(b'',0o40711,0,0,0),'export/serve':((dest/adapter).read_bytes(),0o100555,0,0,0)}
    for name in ('server.key','server.crt','client.der'):
        rows['export/'+name]=((credentials/name).read_bytes(),0o100400,65533,0,0)
    for f in sorted((DONOR/'capsule').rglob('*')):
        name='archiver/'+str(f.relative_to(DONOR/'capsule'))
        rows[name]=(b'',0o40755,0,0,0) if f.is_dir() else (f.read_bytes(),0o100555,0,0,0)
    return rows


def sources():
    require(sha(ro.BOARD/'init.cpio.gz')=='0bca6a0832daa1b8e335c5268acf1ab2c5cc376279cb6c446af03e73ad373753',
            'reader archive')
    for f in ro.BOARD.iterdir():
        if f.suffix in ('.h','.inc','.c'):
            shutil.copyfile(f,BOARD/f.name)
    reader(BOARD)
    live=BOARD/'board_live.inc'
    c=only(live.read_text(),'static int sk02(void)','#include "serve.inc"\nstatic int sk02(void)')
    live.write_text(only(c,'pid_t battery=fork();','''pid_t exporter=fork();
    if(!exporter)export_once(parent,addr);
    if(exporter<0)acm_note("export-fork",errno);
    pid_t battery=fork();'''))


def reader(folder):
    require(sha(DONOR/'device.inc')=='29e0a2339fadf8cf29f713c0fe3b7d5909a87b33172027567ca297da72191e9a'
            and sha(DONOR/'archive_filter.h')=='74435b8c0688ec9eace65adf47997b3e01bde92d7971fa29d47a4ff0bde376a1',
            'December archiver')
    worker=(DONOR/'device.inc').read_text()
    worker=worker[worker.index('static int tar_worker'):worker.index('static void do_export')]
    worker=only(worker,'tar_worker(int out)','tar_worker(int out,int errors)')
    worker=only(worker,', errors=open("/dev/null",O_WRONLY|O_CLOEXEC)','')
    (folder/'tar_worker.inc').write_text(worker)
    shutil.copyfile(DONOR/'archive_filter.h',folder/'archive_filter.h')
    for name in ('export.inc','serve.inc'):
        shutil.copyfile(HERE/name,folder/name)
    c=(ro.HERE/'observe.inc').read_text()
    # The early station mounts /run nodev. Use a private node-capable RAM
    # mount only inside each isolated probe. Never remount station /run.
    c=only(c,'mkdir(RO_DIR,0700)', '''mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NOEXEC,"size=64k,mode=0700")||
       mkdir(RO_DIR,0700)''')
    c=only(c,'L2_STEP("module-open");', 'if(snapshot_fd<0){\n    L2_STEP("module-open");')
    c=only(c,'return ENODEV;','return ENODEV;\n    }')
    c=only(c,'L2_STEP("unmount");', '''if(!rc && snapshot_fd>=0){
        L2_STEP("archive");
        rc=archive_tree();
    }
    L2_STEP("unmount");''')
    (folder/'observe.inc').write_text('#include "export.inc"\n'+c)


def board():
    sources()
    ro.compile_init(BOARD,1800)
    server('listen')
    if not (WORK/'keys').exists():
        keys(WORK/'keys')
    ram=sk.unpack((ro.BOARD/'init.cpio.gz').read_bytes())
    ram['init']=((BOARD/'init').read_bytes(),*ram['init'][1:])
    nft=ram['l1.nft'][0]
    for port in (47649,2222):
        nft=only(nft,f'{port}, 8080'.encode(),f'{port}, 8080, 47650'.encode())
    ram['l1.nft']=(nft,*ram['l1.nft'][1:])
    extra=payload(WORK/'keys','listen')
    require(not ram.keys() & extra.keys(),'archive collision')
    ram.update(extra)
    blob=sk.archive(ram)
    require(sk.unpack(blob)==ram,'ramdisk readback')
    (BOARD/'init.cpio.gz').write_bytes(blob)
    print('board',len(blob),sha(BOARD/'init.cpio.gz'))


if __name__=='__main__':
    os.umask(0o077)
    board()
