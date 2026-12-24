"""H0 only. Reuse the closed six-hour RAM archive and its exact kernel."""
from compression import zstd
import gzip
import hmac
import os
from pathlib import Path
import re
import shutil
import sys

import server573 as parent
from server573 import (s, check, read, pin, publish, PRIVATE, REF, SIX, ENROLL,
                       server5_keys, digest, index, extract, delta)

NAME='server5-73m'
DONOR=PRIVATE/'outputs/server5-73'
AP='67ae065c4cac6323836606dfbd4f7180b7b7523b27633a2a2608cbae0ad6b6b6'
SHORT='419ff055852f56b3dee528086d2cecc564e7c4f84953cbdf56849e62c2e31434'
MEMBER='debian/server5_history.py'
SOURCE=parent.HERE.parents[2]/'platform/base_v2/resident_ram/server5_history.py'


def replace(ram,name,data):
    ram[name]=(data,*ram[name][1:])


def instrument(ram):
    check('reader_parent',digest(ram[MEMBER][0]),'3c716031f1f9d86bfe0c476a159f564ab81318284e8d7f95b26d19f3b379fbdf')
    source=SOURCE.read_bytes()
    compile(source,MEMBER,'exec')
    replace(ram,MEMBER,source)


def model():
    import server573_model
    w=s.WORK
    check('fixture',s.sha(REF/'capped/vm-short'/s.INITRD),SHORT)
    server573_model.prepare(REF,w,'short')
    out=w/'vm-short'
    data=zstd.decompress((out/s.INITRD).read_bytes())
    ram=s.sk.unpack(gzip.compress(data,mtime=0))
    instrument(ram)
    for kind in ('short','burst'):
        target=w/('vm-'+kind)
        if kind=='burst':
            shutil.copytree(out,target)
            # Accelerate the sender without changing space accounting or
            # rotation. This override exists only in the second VM.
            name='debian/etc/systemd/journald.conf'
            conf=ram[name][0]
            check('journal_rate',conf.count(b'RateLimitBurst=200\n'),1)
            replace(ram,name,conf.replace(b'RateLimitBurst=200\n',b'RateLimitBurst=60000\n'))
        blob=gzip.decompress(s.sk.archive(ram))
        archive=target/s.INITRD
        archive.write_bytes(zstd.compress(blob,level=5))
        check('vm_readback',s.base.unpack_initrd(archive)==blob)
        (target/'public.sha256').write_text(s.sha(archive))
        print(kind,'reader',digest(ram[MEMBER][0]),flush=True)


def tested():
    from armed_check import validate_armed
    w=s.WORK
    name=sys.argv[2]
    check('short_trial',bool(re.fullmatch('trial-short-[a-z0-9-]+',name)))
    out=w/name
    fixture=w/'vm-short'/s.INITRD
    owner=read(out/'owner.json')
    check('test_image',owner['kernel'],parent.IMAGE)
    check('test_archive',owner['fixture'],s.sha(fixture))
    check('test_reader',zstd.decompress(fixture.read_bytes()).count(SOURCE.read_bytes()),1)
    log=(out/'console.log').read_text(errors='replace')
    validate_armed(out,'normal',log,duration=300)
    check('normal_end','S4_END name=complete_ms' in log)
    snapshots={}
    for line in (out/'memory.txt').read_text().splitlines():
        stage,*pairs=line.split()
        snapshots[int(stage)]={k:int(v) for k,v in (p.split('=') for p in pairs)}
    check('stages',list(snapshots),[0,120,240])
    check('repair',[r['wifi'] for r in snapshots.values()],[1,0,1])
    check('lease',snapshots[240]['renew']>0)
    publish(w/'tested.json',dict(reader=s.sha(SOURCE),fixture=owner['fixture'],
                                 verified=s.sha(out/'verified.json'),samples=s.sha(out/'memory.txt')))


def board():
    w=s.WORK
    parent.closed(DONOR,AP,SIX)
    check('kernel',s.sha(REF/'Image'),parent.IMAGE)
    check('config',s.sha(REF/'kernel-build/.config'),parent.CONFIG)
    check('dtb',s.sha(REF/'dtb'),parent.DT)
    ram,meta=extract(DONOR)
    check('parent_members',index(ram)==read(parent.W/'planned.json'))
    check('init',digest(ram['init'][0]),parent.S5_INIT)
    check('tested_reader',read(w/'tested.json')['reader'],s.sha(SOURCE))
    instrument(ram)
    keys=w/'station'
    s.three.credentials(keys)
    for k in s.three.REPLACED:
        data=(keys/Path(k).name).read_bytes()
        check('new_'+k,data!=ram[k][0])
        replace(ram,k,data)
    replace(ram,ENROLL,hmac.digest(ram['wifi.key'][0],server5_keys.TAG,'sha256'))
    check('pc_key',all((keys/'client.key').read_bytes() not in v[0] for v in ram.values()))
    (w/'board-client.pub').write_bytes(ram['debian/etc/ssh/lab.pub'][0])
    v=read(DONOR/'delivery.json')
    v.update(credentials={k:pin(keys/k) for k in v['credentials']},
             wifi_key=pin(keys/'wifi.key'),binding=pin(keys/'binding'))
    publish(w/'delivery.json',v)
    publish(w/'planned.json',index(ram))
    publish(w/'outer.json',meta)
    shutil.copyfile(REF/'Image',w/'Image')
    shutil.copytree(REF/'kernel-build',w/'kernel-build')
    (w/'overlay').mkdir()
    shutil.copyfile(REF/'dtb',w/'overlay/merged.dtb')
    dest=w/'capped/board-final'
    dest.mkdir(parents=True)
    (dest/'init').write_bytes(ram['init'][0])
    s.prev.emit(dest,ram,ram['identity/binding'][0])
    publish(w/'built.json',dict(seconds=SIX,archive=s.sha(dest/s.INITRD),init=parent.S5_INIT))


def audit():
    ram,meta=extract(s.DEST)
    check('exact_bytes',index(ram)==read(s.WORK/'planned.json'))
    old=read(s.WORK/'outer.json')
    check('boot_envelope',all(meta[k]==old[k] for k in ('ramdisk','signature','cmdline')))
    changes=delta(read(parent.W/'planned.json'),index(ram))
    check('changes',changes,dict(added=[],removed=[],changed=sorted(s.three.REPLACED|{ENROLL,MEMBER})))
    check('reader',digest(ram[MEMBER][0]),s.sha(SOURCE))
    check('study',read(s.DEST/'delivery.json')['study'],'BV2-SERVER5-6H')
    print('PASS',meta['members'],'members, only reader and six station files differ')


if __name__=='__main__':
    os.umask(0o077)
    s.paths(NAME)
    s.four.CONFIG=parent.CONFIG
    if sys.argv[1]=='importer':
        import server573_replay as replay
        replay.W=s.WORK
        replay.NAME=NAME
        replay.importer()
    else:
        {'model':model,'tested':tested,'board':board,'loader':s.loader,'pack':s.pack,'audit':audit}[sys.argv[1]]()
