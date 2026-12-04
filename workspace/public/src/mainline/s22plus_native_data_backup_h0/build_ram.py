"""Prepare isolated handset and virt-machine backup RAM archives."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import uuid

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
OUTPUT=ROOT/'workspace/private/outputs'
DONOR=OUTPUT/'s22plus-wifi-return-check-h0-20261204/candidate/guest/init/result.json'
OBSERVER='483be90a4308741cf7b362cd28a8ac3c72d0c2d94cc6b376037c6194ef48bad9'

def section(text,start,end):
    if text.count(start)!=1: raise ValueError('source marker: '+start)
    a=text.index(start)
    return text[a:text.index(end,a)]

def archive(files,out):
    # All directories belong to RAM. Pass the TLS key solely to uid 65534.
    with out.open('xb') as raw, gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as z:
        def member(name,data,mode,uid=0):
            path=name.encode()+b'\0'
            fields=(0,mode,uid,uid,1,0,len(data),0,0,0,0,len(path),0)
            head=b'070701'+b''.join(f'{v:08x}'.encode() for v in fields)+path
            z.write(head+b'\0'*(-len(head)%4)+data+b'\0'*(-len(data)%4))
        for name in ('dev','proc','sys','config','identity','tmp'):
            member(name,b'',0o40555)
        for name,(path,mode,uid) in sorted(files.items()):
            member(name,path.read_bytes(),0o100000|mode,uid)
        member('TRAILER!!!',b'',0)

def build(o,vm,*,ncm=False):
    import s22plus_debian_reboot_baseline_v1 as baseline
    donor=json.loads(DONOR.read_bytes())
    source=Path(donor['observer_c']['path']).read_bytes()
    if hashlib.sha256(source).hexdigest()!=OBSERVER:raise ValueError('retained USB and recovery source differs')
    source=source.decode()
    folder=o/('ncm' if ncm else 'virt' if vm else 'handset')
    folder.mkdir()
    keys=o/('model-keys' if vm else 'keys')
    n=donor['network'].copy()
    if vm:n.update(device_ip='10.0.2.15',host_ip='10.0.2.2',netmask='255.255.255.0')
    if ncm:n['udc']='dummy_udc.0'
    n['serial']='g0q-backup-'+hashlib.sha256((keys/'server.crt').read_bytes()).hexdigest()[:12]
    inc=''.join('static const char canary_'+k+'[]='+json.dumps(v)+';\n' for k,v in n.items())
    inc+='static uint64_t deadline;\n'
    inc+=section(source,'static uint64_t now_ms(void)','static int transfer(')
    inc+=section(source,'static int download_ready(void)','\n#ifdef G0Q_AUTOMATIC_RECOVERY')
    inc+=section(source,'static int recovery_property(','/* Fixed local datagrams')
    if not vm:
        # Exact rendered route implementation from the pinned USB SSH image.
        inc += '#define CANARY_DEBIAN_RAM 1\n'
        inc += 'static void g_put32(uint8_t *p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));}\n'
        inc += section(source,'/* ---- rendered max77705-usb-route.h ---- */','\n#undef G0Q_BODY_SIZE')
    (folder/'board.inc').write_text(inc)
    (folder/'uuid').write_bytes(uuid.UUID(baseline.filesystem()['filesystem_uuid']).bytes)
    e=OUTPUT/'s22plus-native-ext4-h0-20260917-1'
    libs=e/'e2fsprogs-arm64-final/lib'
    cmd=['aarch64-linux-gnu-gcc','-static','-O2','-s','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-unused-const-variable',
         '-I'+str(folder),'-I'+str(libs),'-I'+str(e/'e2fsprogs-1.47.2/lib')]
    if vm:cmd+=['-DBACKUP_VM','-DCANARY_H0_VM']
    if ncm:cmd+=['-DBACKUP_NCM_MODEL']
    subprocess.run(cmd+[HERE/'reader.c',HERE/'backup_init.c',libs/'libext2fs.a',libs/'libcom_err.a','-o',folder/'init'],check=True)
    files={'init':(folder/'init',0o500,0),'transport':(o/'ram/transport',0o555,0),'identity/uuid':(folder/'uuid',0o400,0)}
    for name in ('server.key','server.crt','client.crt'):
        files['identity/'+name]=(keys/name,0o400,65534)
    if ncm:
        for name in ('mii','usbnet','cdc_ether','cdc_ncm','dummy_hcd','virtio_blk'):
            files['disk.ko' if name=='virtio_blk' else name+'.ko']=(o/'ncm-model-modules'/(name+'.ko'),0o400,0)
    elif vm:files['disk.ko']=(OUTPUT/'s22plus-mainline-debian-root-5a-h0-20261201-1/virtio/virtio_blk.ko',0o400,0)
    else:files['g0q_ml030.ko']=(o/'module/g0q_ml030.ko',0o400,0)
    archive(files,folder/'init.cpio.gz')
    (folder/'components.json').write_text(json.dumps({k:hashlib.sha256(v[0].read_bytes()).hexdigest() for k,v in files.items()},indent=2))
