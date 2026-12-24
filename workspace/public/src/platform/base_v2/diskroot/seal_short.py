"""Qualify the short S4 after a closed S3. Host only. Never import or run.
Dry mode cannot package the S4 loader. It replays the retained S3 envelope.
"""
import argparse
import hmac
import multiprocessing
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import time
import uuid

import pair_build
import slot_board
import slot_read
from s1 import BOARD, PRIVATE, WORK, SD, HERE, base, pin, publish, require, sha, sk, sp
from slot_board import ROOT,SERVICE
from s22plus_native_records_v3 import read,verify

SHORT='s4-short'
OUTPUT=PRIVATE/'outputs/diskroot-s4-short'
S3=ROOT/'s3'
RUNS=base.MAIN/'workspace/private/runs/s22plus-lean'
START=time.monotonic()


def elapsed(name):
    print(f'{name} at {time.monotonic()-START:.1f}s',flush=True)


def closure(run):
    from slot_replay import samples
    require(run.parent==RUNS and re.fullmatch('[0-9a-f]{32}',run.name),'check=run value=foreign limit=lean_run')
    result=read(run/'result.json')
    task=read(run/'task.json')
    for k,v in {'candidate':'TRANSFERRED','status':'ANDROID_CLOSED_HEALTHY',
                'attendance':'attended','station':'HEALTHY_30M'}.items():
        got=result.get(k)
        require(got==v,f'check={k} value={got} limit={v}')
    require(result['ap_sha256']==task['ap']['sha256']==slot_read.S3_AP,'check=S3_AP value=mismatch limit=retained')
    require(all(task[k]==result[k] for k in ('target','scope')),'check=closure value=mismatch limit=task')
    proof=read(run/'station/route-consumed.json')
    require(proof['virtual'] is False and samples(run),'check=station value=incomplete limit=signed_physical')
    row=slot_read.decode(run)
    require(not row['errno'],f"check=S3_exit value={row['errno']} limit=0")
    return row['post']


def rehearsal():
    # The actual VM receipt has an accelerated preflight. Exercise the
    # unmodified phone reader too, using a synthetic clock, boot and key.
    vm=Path((ROOT/'s3-final.log').read_text().splitlines()[0])
    require(vm.parent==ROOT and vm.name.startswith('s3-vm-'),'VM seed')
    raw=(vm/'job.log').read_text(errors='replace')
    facts=read(vm/'fixture.json')
    nonce=(vm/'nonce').read_bytes()
    old=slot_read.record(raw,bytes(32),re.search('VM id=(.*)',raw)[1].strip(),facts,nonce,'s3',vm=True)
    data=bytearray(b''.join(bytes.fromhex(re.search(r'BV2 L2 slot-'+str(i)+r'=([a-f0-9]{64})',raw)[1])
                            for i in range(11)))
    epoch,start,end=struct.unpack_from('<3Q',data,64)
    struct.pack_into('<2Q',data,72,epoch+45000,epoch+45000+end-start)
    key=os.urandom(32)
    boot=str(uuid.uuid4())
    mac=hmac.digest(key,b'SLOTREP4'+boot.encode()+b'\n'+data,'sha256')
    msg=''.join(f'BV2 L2 slot-{i}={data[i*32:i*32+32].hex()}\n' for i in range(11))
    text=msg+'BV2 L2 slot-mac='+mac.hex()+'\n'
    row=slot_read.record(text,key,boot,facts,nonce,'s3')
    require(row['post']==old['post']==(vm/'map').read_text(),'synthetic S3 mismatch')
    for block,b,n in [(text,str(uuid.uuid4()),nonce),(text,boot,bytes(64)),
                      (msg+'BV2 L2 slot-mac='+bytes(32).hex(),boot,nonce),
                      (text.replace('slot-0=04','slot-0=05'),boot,nonce)]:
        try:slot_read.record(block,key,b,facts,n,'s3')
        except ValueError:continue
        raise ValueError('negative receipt accepted')
    return facts|{'map_sha256':row['post']},nonce


def stage(w,post,dry):
    board=w/'board-final'
    board.mkdir()
    for name in ('init','init.cpio.gz'):shutil.copyfile(w/name,board/name)
    shutil.copyfile(w/'unsealed.zst',board/'init.cpio.zst')
    ram=sk.unpack((board/'init.cpio.gz').read_bytes())
    if not dry:
        info=read(ROOT/'post.json')
        key=ROOT/('checkpoint-'+post)
        require(ram['slot.key'][0]==key.read_bytes() and any(key.read_bytes()) and
                ram['nonce'][0]==verify(info['nonce']).read_bytes(),'check=bound_input value=mismatch limit=receipt')
    require(ram['init'][0]==(w/'init').read_bytes() and
            ram['g0q_ml030.ko'][0]==(SERVICE/SHORT/'driver/g0q_ml030.ko').read_bytes() and
            ram['pc-power/pc_service_power.ko'][0]==sk.unpack((BOARD/'init.cpio.gz').read_bytes())['pc-power/pc_service_power.ko'][0],
            'short binary readback')
    require(ram['s4/apt'][0]==ram['debian/usr/bin/slot-enter'][0]==(w.parent/'slot-enter').read_bytes()
            and not any(k in ram for k in ('s4/tree.deb','s4/suite','s4/retained-nginx','s4/failing.deb')),
            'client or fixture')
    for name in ('Image','dtb','board-client.pub','transport'):shutil.copyfile(WORK/name,w/name)
    require(ram['debian/etc/ssh/lab.pub'][0]==(w/'board-client.pub').read_bytes(),'SSH identity')
    shutil.copytree(WORK/'kernel-build',w/'kernel-build')
    # S3 had the same short armed profile, station and pinned home binding.
    old=read(PRIVATE/'outputs/diskroot-s3/delivery.json')
    donor=read(slot_board.HONEY/'scratch/server5/delivery.json')
    require(all(old[k]==donor[k] for k in ('network','lan_plan','port','control_port','acm','variant','schema'))
            and old['duration']==1800 and old['study']=='BV2-ARMED-FINISH-30M','station shape')
    keys=w/'keys'
    require(ram['wifi.key'][0]==(keys/'wifi.key').read_bytes()!=verify(old['wifi_key']).read_bytes()
            and ram['identity/binding'][0]==(keys/'binding').read_bytes()!=verify(old['binding']).read_bytes(),
            'station freshness')
    old.update(credentials={k:pin(keys/k) for k in old['credentials']},wifi_key=pin(keys/'wifi.key'),
               binding=pin(keys/'binding'))
    publish(w/'delivery.json',old)


def qualify(w):
    pair_build.pack('write',['loader','entry'],work=w)


def finish(w,dry):
    # Spawn with a fresh import table to check against the current lean
    # station modules in their own private snapshot.
    import delivery
    import package_s1
    pair_build.pack('write',[],work=w,dest=OUTPUT)
    from package_loader import package
    _,peer=delivery.reader()
    require(peer.station.ARMED_STUDY=='BV2-ARMED-FINISH-30M','station study')
    peer.station.tls_context(read(w/'delivery.json'))
    if dry:
        # No S4 BOOT or AP is ever emitted in this branch.
        with tempfile.TemporaryDirectory(dir=w) as temp:
            src=S3/'carrier'
            tmp=Path(temp)
            package(src/'loader',src/'loader-tests',src/'entry-tests',tmp/'package')
            require(read(tmp/'package/result.json')['copies'][0]['ap']['sha256']==slot_read.S3_AP,'S3 replay')
            for name in ('Image','dtb','board-client.pub','delivery.json'):
                shutil.copyfile(S3/name,tmp/name)
            delivery.WORK=tmp
            delivery.create(S3/'board-final',tmp/'package',tmp/'reference','BV2-ARMED-FINISH-30M')
        return
    package_s1.package()
    fields=read(OUTPUT/'station-fields.json')
    require(read(verify(fields['station']))['duration']==1800 and
            fields['ap']['sha256']!=slot_read.S3_AP,'wrong profile')


def fresh(target,*args):
    child=multiprocessing.get_context('spawn').Process(target=target,args=args)
    child.start()
    child.join()
    require(child.exitcode==0,f'check={target.__name__} value={child.exitcode} limit=0')


def vm_lock():
    harness=pair_build.STORE/'l2ro/loader-tools/loader_entry_vm.py'
    require(sha(harness)=='a590e9eac80cd115e3ac3f556c0fa2e2c84306d4c2e37255aa4b47bfa4af405a','GDB harness')
    old,=re.findall(r"'(/[^']*/vm2[.]lock)'",harness.read_text())
    expected=Path(old).with_name('vm7.lock')
    lock=Path(os.environ.setdefault('VM7_LOCK',str(expected)))
    require(lock==expected and lock.is_file() and not lock.is_symlink(),
            'check=vm_lock value=absent_or_mismatch limit=vm7.lock')


def inputs():
    for path,digest in [(ROOT/'post.json','67688ecfa64495e36a37a1e2eff50bd299205796ea61984f7d87e4f34c06563f'),
                        (SERVICE/'modules.json','cf131d7047af1c96da6fecca4e788d0cca8c27f32e511c447be55e6d9c8f9936'),
                        (WORK/'transport','c2cec71131523612834329f9a14878245c1803c3bd7a5ba3294405667d199a92'),
                        (SD/'sd_mod.ko','0b1b1d7015f82bdffb67df7bfb88346756df70af816d13cc8559a87122d9289a'),
                        (BOARD/'init.cpio.gz',pair_build.S1_GZ)]:
        require(sha(path)==digest,f'check={path.name} value=mismatch limit=pinned')


def main():
    os.umask(0o077)
    if os.nice(0)<18:os.nice(18-os.nice(0))
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run',action='store_true')
    group.add_argument('--s3-run',type=Path,metavar='CLOSED_LEAN_RUN_DIRECTORY')
    args=p.parse_args()
    run=args.s3_run.resolve(strict=True) if args.s3_run else None
    require(not os.path.lexists(OUTPUT),'check=destination value=present limit=absent')
    vm_lock()
    inputs()
    fixture=None if run else rehearsal()
    post=closure(run) if run else fixture[0]['map_sha256']
    elapsed('closed S3 verified' if run else 'synthetic S3 and four refusals')
    sp.run([sys.executable,'-B',HERE/'slot_checks.py'],check=True)
    w=slot_board.prepare(run,profiles=(SHORT,),fixture=fixture)/SHORT
    stage(w,post,not run)
    elapsed('board and identity readback')
    fresh(qualify,w)
    elapsed('loader and entry')
    # The signed soak owner must use its original adjacent decoders.
    # Do not mix it with the separate lean packaging snapshot.
    again=closure(run) if run else rehearsal()[0]['map_sha256']
    require(again==post,'check=S3_recheck value=changed limit=original')
    require(not os.path.lexists(OUTPUT),'check=destination value=present limit=absent')
    fresh(finish,w,not run)
    if not run:
        require(not os.path.lexists(OUTPUT),'dry run wrote delivery')
        elapsed('DRY PASS, S3 reference only, S4 unsealed')
    else:
        print('H0 only',OUTPUT,sha(OUTPUT/'AP.tar.md5'))
        elapsed('S4 short delivery qualified')


if __name__=='__main__':
    main()
