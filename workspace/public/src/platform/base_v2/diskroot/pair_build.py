"""Seal two independent BV21 images on the proven S1 RAM base. H0 only."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tarfile

import s1
from s1 import (base, sk, pair, prev, BOARD, WORK, PRIVATE, HERE, L2, SD, RO, only,
                sha, pin, publish, require, INITRD, STORE)
from pair_driver import OUT
from read_s1 import decode

S1_AP='4c33cfe5cc625331c47845fd9057821aac23a263e38a6a3adcf4a95cbdf19c18'
S1_INIT='1c73159a19df11a1acc02b4bb0a0ff5f61fec45cfcc53410ed99482a19bc81ae'
S1_GZ='c797f6a053ec00c39e806778794c90af0bf915cfa4d2e1c1adfa6ada00e4a4e9'
ROLES={'write':'diskroot-s2b','cold':'diskroot-coldb'}
PRIVATE_RUN=OUT/'pair.json'


def evidence(run):
    from s22plus_native_records_v3 import read, verify
    task=read(run/'task.json')
    receipt=verify(task['station'])
    v=read(receipt)
    require(v['ap']==task['ap'] and v['boot']['sha256']==task['boot_sha256'] and
            sha(verify(v['ap'],maximum=128<<20))==S1_AP and
            v['ap']['sha256']==S1_AP,'not the S1 image')
    log,=(run/'acm').glob('printk-*.log')
    facts=decode(receipt,run/'station',log)
    require(facts['errno']==0 and facts['released']==1 and facts['writes']==facts['denied']==0 and
            facts['blocks']==49727889 and facts['available_blocks']==49669731 and
            facts['free_blocks']==49673827 and facts['inodes']==3137536 and
            facts['free_inodes']==3128337 and facts['scsi']==245 and
            facts['queries']==18 and facts['query_refusals']==6,'unexpected S1 census')
    src,=[p for p in (STORE/'l2export').glob('backup-*/files.tar') if
          sha(p)=='a933edffcc9bef8c5a7b3f5660170474af60988fd93123db610330be5738375c']
    with tarfile.open(src) as t:
        for name,key in [('usr/lib/os-release','os_release'),('var/lib/dpkg/status','status'),('usr/bin/dpkg','dpkg')]:
            require(hashlib.sha256(t.extractfile('./'+name).read()).hexdigest()==facts[key+'_sha256'],
                    'backup mismatch '+key)
    require(sha(BOARD/'init.cpio.gz')==S1_GZ and sha(BOARD/'init')==S1_INIT,'S1 donor')
    ram=sk.unpack((BOARD/'init.cpio.gz').read_bytes())
    for k,p in [('l2.uuid',RO/'uuid'),('sd_mod.ko',SD/'sd_mod.ko'),('g0q_ml030.ko',s1.MOD/'g0q_ml030.ko')]:
        require(ram[k][0]==p.read_bytes(),k)
    require(ram['l2.gpt'][0]==pair(),'GPT pair changed')
    nonce=OUT/'nonce'
    with nonce.open('xb') as f:
        f.write(os.urandom(64))
    publish(PRIVATE_RUN,dict(run=str(run),delivery=task['station'],console=pin(log),
            census=facts,nonce=pin(nonce),s1=S1_AP))
    print('S1 station, census, S1 AP, map, three files, backup and driver checks passed')


def bindings(out,census,nonce):
    def array(x):
        require(len(x)==64,'wrong digest length')
        return '{'+','.join(str(i) for i in bytes.fromhex(x))+'}'
    files=','.join(array(census[k+'_sha256']) for k in ['os_release','status','dpkg'])
    (out/'pins.h').write_text('static const uint64_t seed_ino='+str(census['lib_inode'])+'ULL;\n'
        'static const uint8_t seed_files[3][32]={'+files+'};\n'
        'static const uint8_t seed_map[32]='+array(census['map_sha256'])+';\n'
        'static const uint8_t seed_nonce[32]='+array(hashlib.sha256(nonce).hexdigest())+';\n')


def reader(out,vm=False):
    from pair_diag import instrument
    # Share L2's fixed mount and nonce path. No caller can request any other file.
    c=(L2/'mount.inc').read_text().replace('../../../native-init/','')
    (out/'identity.inc').write_text(only(instrument(c),'#define L2_ROOT "/l2"','#define L2_ROOT "/run/l2"'))
    c=(BOARD/'observe.inc').read_text()
    c=c[:c.index('static int ro_probe')]+c[c.index('static int ro_counts'):c.index('static int ro_observe')]
    if vm:
        c=only(c,'open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW)','dup(1)')
    (out/'observe.inc').write_text(c)
    c=(HERE/'census.inc').read_text()
    # l2_nonce checks absence before RW and exact file after RW.
    c=c[:c.index('        if (fstatat(dir,L2_FILE')]+'''        rc=0;
    }
    return close(dir)?EIO:rc;
}
'''
    (out/'census.inc').write_text(c)
    shutil.copyfile(HERE.parent/'resident_ram/server_heat.h',out/'server_heat.h')
    shutil.copyfile(HERE/'slots/storage_heat.h',out/'storage_heat.h')
    shutil.copyfile(HERE/'pair_worker.inc',out/'worker.inc')


def board(role, *, source=PRIVATE_RUN, work=None, overlay=None):
    from s22plus_native_records_v3 import read, verify
    info=read(source)
    nonce=verify(info['nonce']).read_bytes()
    require(len(nonce)==64 and sha(BOARD/'init.cpio.gz')==S1_GZ,'donor changed')
    w=work or OUT/role
    out=w/'board-final'
    out.mkdir()
    for f in BOARD.iterdir():
        if f.suffix in ('.h','.inc','.c'): shutil.copyfile(f,out/f.name)
    flags=[f'-fmacro-prefix-map={out}={s1.s.ARM/"board-final"}']
    base.compile_init(out,1800,flags)
    require(sha(out/'init')==S1_INIT,'S1 source drift')
    reader(out)
    bindings(out,info['census'],nonce)
    extra=overlay(out) if overlay else {}
    p=out/'board_live.inc'
    p.write_text(only(p.read_text(),'if (!census) s1_worker(parent);','if (!census) s2_worker(parent);'))
    if role=='write': flags.append('-DNONCE_WRITER')
    base.compile_init(out,1800,flags)
    sp.run(['file',out/'init'],check=True)
    driver=w/'driver/g0q_ml030.ko'
    symbols=sp.check_output(['aarch64-linux-gnu-nm',driver])
    require((b'__param_window' in symbols)==(role=='write') and b'ufshcd_pci_probe' not in symbols and
            b'__param_handoff_partition' in symbols,'driver role')
    ram=sk.unpack((BOARD/'init.cpio.gz').read_bytes())
    keys=w/'keys'
    prev.credentials(keys)
    value=read(s1.DEST/'delivery.json')
    require(value['ap']['sha256']==S1_AP,'wrong template')
    value.update(credentials={k:pin(keys/k) for k in value['credentials']},wifi_key=pin(keys/'wifi.key'))
    publish(w/'delivery.json',value)
    for k in s1.s.three.REPLACED:
        ram[k]=((keys/Path(k).name).read_bytes(),*ram[k][1:])
    for k,f in [('init',out/'init'),('g0q_ml030.ko',driver)]:
        ram[k]=(f.read_bytes(),*ram[k][1:])
    require('nonce' not in ram and all((keys/'client.key').read_bytes() not in r[0] for r in ram.values()),
            'archive collision')
    require(not ram.keys() & extra.keys(),'unexpected archive overlay')
    ram.update(extra)
    ram['nonce']=(nonce,0o100400,0,0,0)
    for name in ('Image','dtb','board-client.pub','transport'):
        shutil.copyfile(WORK/name,w/name)
    shutil.copytree(WORK/'kernel-build',w/'kernel-build')
    prev.emit(out,ram,(keys/'binding').read_bytes())
    require(sk.unpack((out/'init.cpio.gz').read_bytes())==ram,'archive readback')
    print(role,sha(driver),sha(out/'init'),len(ram))


def pack(role,steps, *, work=None, dest=None):
    # Reuse the exact S1 loader/entry test and offline lean validation.
    import package_s1 as pkg
    import delivery
    import package
    w=work or OUT/role
    delivery.WORK=package.WORK=pkg.WORK=w
    delivery.LEAN=w/'lean'
    pkg.BOARD=w/'board-final'
    pkg.DEST=dest or PRIVATE/'outputs'/ROLES[role]
    pkg.dest=package.CARRIER=w/'carrier'
    for name in ('uniloader-upstream','r0q-port','python-deps','gdb-deps'):
        p=w/'support'/name
        if not p.exists():
            p.parent.mkdir(exist_ok=True)
            shutil.copytree(WORK/'support'/name,p,symlinks=True)
    for step in steps:
        {'loader':pkg.loader,'entry':pkg.entry,'package':pkg.package}[step]()


if __name__=='__main__':
    os.umask(0o077)
    OUT.mkdir(exist_ok=True)
    if sys.argv[1]=='evidence':
        evidence(Path(sys.argv[2]).resolve(strict=True))
    else:
        role=sys.argv[1]
        require(role in ROLES,'role')
        if sys.argv[2:] == ['board']: board(role)
        else: pack(role,sys.argv[2:])
