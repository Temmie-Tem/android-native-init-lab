"""S4 server5 board preparation. No AP, delivery, import, station or device operations."""
import gzip
import hmac
import os
import shutil
import sys
import tempfile
from pathlib import Path
import pair_build
import service_vm
from slots.station import diagnostics,association
import slot_build
import slot_read
from s1 import prev,s,BOARD,HONEY,base,sk,sha,only,require,SD,RO,pair,sp
from slot_build import ROOT,SLOTS,PLAN,PROFILES
from slot_driver import SERVICE
from s22plus_native_records_v3 import read,verify

BASE=HONEY/'scratch/server5/capped/board-final'
ZST='82b13c5fa128722695591767b4ec7379722a186db0c24816e12c335676c3dfd8'
INIT='74fc3f291919a4e2eaea0d52c9bbc879caa6fde98a86a59e8f7c9496e9453046'


def source(run):
    info=read(ROOT/'post.json')
    if run is None:
        # Unsealable, deliberately impossible nonce and map. Never take a
        # simulated result as evidence, even when the model boots correctly.
        return info['census']|dict(map_sha256='00'*32),bytes(64),bytes(32)
    result=read(run/'result.json')
    require(result['status']=='ANDROID_CLOSED_HEALTHY' and result['candidate']=='TRANSFERRED'
            and result['ap_sha256']==slot_read.S3_AP and result['attendance']=='attended','S3 closure')
    row=slot_read.decode(run)
    require(not row['errno'] and row['post'],'S3 failed')
    key=ROOT/('checkpoint-'+row['post'])
    if not key.exists():
        with key.open('xb') as out: out.write(os.urandom(32))
    require(key.is_file() and not key.is_symlink() and key.stat().st_size==32,'persistent slot key')
    return info['census']|dict(map_sha256=row['post']),verify(info['nonce']).read_bytes(),key.read_bytes()


def compile_board(profile,folder,facts,nonce,*,source_dir=None,rehearsal=False,working=None):
    out=folder/profile
    out.mkdir()
    for f in (source_dir or BASE).iterdir():
        if f.suffix in ('.h','.inc','.c'): shutil.copyfile(f,out/f.name)
    diagnostics(out)
    pair_build.reader(out)
    pair_build.bindings(out,facts,nonce)
    p=out/'worker.inc'
    if working is None:
        p.write_text(slot_build.specialize(out,profile,p.read_text(),False))
    else:
        require(source_dir is not None and profile==working.MODEL.loader and
                working.STAYS[profile].job==6 and (source_dir/'server_heat.inc').is_file(),
                'normal server7 requires shared cooling')
        if not rehearsal:
            require(any(nonce) and len(nonce)==64 and any(bytes.fromhex(facts['map_sha256'])),
                    'unbound server7')
        working.specialize(out,profile,False)
    if rehearsal:
        require(source_dir is not None,'server6 only')
        p.write_text(only(p.read_text(),'    proof.rc=do_once();',
                         '    volatile int rehearsal=1;\n'
                         '    proof.rc=rehearsal?problem("rehearsal_only",1,0):do_once();'))
    shutil.copyfile(SLOTS/'return.inc',out/'return.inc')
    def fix(name,a,b):
        p=out/name
        p.write_text(only(p.read_text(),a,b))
    fields='slot_stop,slot_state,slot_utc'+(',slot_heat' if source_dir else '')
    fix('board_guard.inc','struct life {','struct life {\n    _Atomic int '+fields+';')
    if source_dir:
        fix('board_guard.inc','    _Atomic int slot_stop,','    _Atomic uint64_t heat_at;\n    _Atomic int slot_stop,')
    if source_dir and (profile=='s4-short' or working is not None):
        shutil.copyfile(SLOTS/'thermal.inc',out/'thermal.inc')
        fix('board_live.inc','#include "server_heat.inc"','#include "server_heat.inc"\n#include "thermal.inc"')
        fix('board_live.inc','if (!within_limits(&m,NULL)) break;',
            'if (!within_limits(&m,NULL) || heat_close(m.current.cpu_mc)) break;')
    fix('board_guard.inc','static void return_owner','#include "server_heat.h"\n#include "storage_heat.h"\n#include "return.inc"\nstatic void return_owner')
    fix('board_guard.inc','    s4_end("guard_return"','    (void)request_disk_stop(limit);\n    s4_end("guard_return"')
    fix('board_live.inc','    shutdown_note(kicks,now,last);','''    if (!request_disk_stop(now)) stop_armed(73);
    shutdown_note(kicks,now,last);''')
    fix('board_live.inc','static int sk02(void)','#include "worker.inc"\nstatic int sk02(void)')
    fix('board_live.inc','    pid_t battery=fork();','''    pid_t disk=fork();
    if (!disk) s2_worker(parent);
    if (disk<0) acm_note("slot-fork-errno",errno);
    pid_t battery=fork();''')
    fix('handoff.inc','        life->health=start;','''        life->health=start;
        if (!access("/run/server1.utc",F_OK)) life->slot_utc=1;''')
    if not source_dir and profile=='s4-short':
        for f in ('init.c','watchdog.inc','guardian_prefix.inc','ram_guard.h','board_live.inc','radio_wire.inc'):
            p=out/f
            c=p.read_text()
            for a,b in [('21760000','1960000'),('21820000','2020000'),('21825000','2025000'),
                        ('21820*NS_S','2020*NS_S'),('21749000','1949000')]:
                c=c.replace(a,b)
            require(c!=p.read_text(),f)
            p.write_text(c)
    if working is not None:
        working.board_runtime(out)
        base.compile_init(out,working.STAYS[profile].seconds,['-DNONCE_WRITER','-DSERVER7'])
    else:
        base.compile_init(out,PROFILES[profile][2],['-DNONCE_WRITER']+(['-DSERVER6'] if source_dir else []))
    sp.run(['file',out/'init'],check=True)


def prepare(run,*,profiles=('s4-short','s4-long'),fixture=None):
    require(sha(BASE/'init.cpio.zst')==ZST and sha(BASE/'init')==INIT and sha(ROOT/'inventory')==PLAN,'base')
    folder=Path(tempfile.mkdtemp(prefix='preflight-' if not run else 'bound-',dir=SERVICE))
    print(folder,flush=True)
    facts,nonce,key=source(run)
    if fixture:
        require(run is None and profiles==('s4-short',),'test pins require a dry run')
        facts,nonce=fixture
        require(not any(key),'synthetic data with live checkpoint key')
    client=folder/'slot-enter'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s',SLOTS/'client.c','-o',client],check=True)
    sp.run(['file',client],check=True)
    for name in profiles: compile_board(name,folder,facts,nonce)
    ram=sk.unpack(gzip.compress(base.unpack_initrd(BASE/'init.cpio.zst'),mtime=0))
    require(ram['init'][0]==(BASE/'init').read_bytes(),'RAM base mismatch')
    def add(k,data,mode=0o100400):
        require(k not in ram,'collision '+k)
        ram[k]=(data,mode,0,0,0)
    def change(k,data): ram[k]=(data,*ram[k][1:])
    for d in ('debian/slot','s4','s4/empty'): add(d,b'',0o40755)
    for n,b in [('nonce',nonce),('inventory',(ROOT/'inventory').read_bytes()),('l2.uuid',(RO/'uuid').read_bytes()),
                ('l2.gpt',pair()),('sd_mod.ko',(SD/'sd_mod.ko').read_bytes()),('slot.key',key)]:
        add(n,b)
    add('debian/usr/bin/slot-enter',client.read_bytes(),0o100555)
    add('s4/apt',client.read_bytes(),0o100555)
    require(ram['l1.nft'][0]==(ROOT/'server5.l1').read_bytes(),'compiled relay and firewall peer mismatch')
    nft,files=service_vm.policy(ram['l1.nft'][0].decode())
    change('l1.nft',nft)
    change('network/station',association(ram['network/station'][0]))
    for k,data in files.items(): add('s4/'+k,data,0o100555 if k in ('guard','policy-rc.d') else 0o100444)
    login='debian/etc/profile'
    change(login,ram[login][0]+b'''
if test -t 0 && test -t 1; then
    /usr/bin/slot-enter
    rc=$?
    if test "$rc" != 125; then exit "$rc"; fi
    echo "RAM rescue. Slot A unavailable or busy. Reconnect to retry login."
    PS1='lab@s22-RAM:\\w\\$ '
fi
''')
    add('g0q_ml030.ko',b'')
    short=sk.unpack((BOARD/'init.cpio.gz').read_bytes())
    power='pc-power/pc_service_power.ko'
    long_power=ram[power][0]
    tag=b'S5 operator list v1\x00'
    require(hmac.digest(ram['wifi.key'][0],tag,'sha256')==ram['debian/etc/ssh/enroll'][0],'enrollment derivation')
    for name in profiles:
        change(power,short[power][0] if name=='s4-short' else long_power)
        keys=folder/name/'keys'
        prev.credentials(keys)
        for k in s.three.REPLACED: change(k,(keys/Path(k).name).read_bytes())
        change('debian/etc/ssh/enroll',hmac.digest(ram['wifi.key'][0],tag,'sha256'))
        require(all((keys/'client.key').read_bytes() not in r[0] for r in ram.values()),'private station client')
        driver=SERVICE/name/'driver/g0q_ml030.ko'
        require(sha(driver)==read(SERVICE/'modules.json')[name],'module')
        change('init',(folder/name/'init').read_bytes())
        change('g0q_ml030.ko',driver.read_bytes())
        packed=sk.archive(ram)
        if profiles==('s4-short',):
            (folder/name/'init.cpio.gz').write_bytes(packed)
        raw=gzip.decompress(packed)
        z=folder/name/'unsealed.zst'
        sp.run(['zstd','-q','-T1','--ultra','-22',f'--stream-size={len(raw)}','-o',z],input=raw,check=True)
        require(base.unpack_initrd(z)==raw and sk.unpack(gzip.compress(raw,mtime=0))==ram,'readback')
        print(name,z.stat().st_size,sha(z),len(ram),flush=True)
        require(z.stat().st_size<=24031232,'loader budget')
    print('UNSEALED',flush=True)
    return folder


if __name__=='__main__':
    os.umask(0o077)
    prepare(Path(sys.argv[1]).resolve(strict=True) if len(sys.argv)==2 else None)
