"""FYG8 H0. Rebuild one shared guest, use a sealed profile for its two schedules."""
import hmac
import os
from pathlib import Path
import shutil
import struct
import sys

import server573 as base
from server573 import (s,check,read,verify,pin,publish,HERE,PRIVATE,SIX,ENROLL,server5_keys,
                       extract,index,delta,resolve)
from server573k_render import render

sys.path.insert(0,str(HERE.parents[2]/'platform/base_v2/dtmem'))
import rdx_restore_h0 as restore
from prepare import nodes,memreserve,fixed_reservations,ranges,audit_candidate

LONG='server5-73k'
SHORT=LONG+'-30'
STUDY={SHORT:('BV2-ARMED-FINISH-30M',1800),LONG:('BV2-SERVER5-6H',SIX)}
ROOT=PRIVATE/'scratch'/LONG
DONOR=PRIVATE/'outputs/server5-73m'
AP='7c078f0e60e866475c2418710f75d7d13df13c59ef28961cbafe573f3617395f'
TREE='4c475e32b3f38e605b2ea08e168114b172098a360b2674cf6d222369142bad3d'
PROFILE='identity/service'
FRESH=s.three.REPLACED|{ENROLL}


def prepare(headers):
    directory=ROOT/'tree'
    directory.mkdir()
    intact=resolve('s22-armed')/'dtb'
    live=resolve('s22-dt')/'live.fdt'
    check('parent_ap',s.sha(DONOR/'AP.tar.md5'),AP)
    restore.compare(headers,live,intact,[DONOR/'boot.img'],directory)
    tree=directory/'g0q-bwmon.dtb'
    old=directory/'comparison.dtb'
    check('full_tree',s.sha(tree),TREE)
    check('reverse',s.sha(old),base.DT)
    check('memreserve',memreserve(tree)==memreserve(intact)==memreserve(old))
    check('removed_node',restore.RDX_NODE not in nodes(old))
    check('only_rdx',nodes(tree)==dict(nodes(old),**{restore.RDX_NODE:nodes(intact)[restore.RDX_NODE]}))
    render(ROOT/'capped/board-final')


def board(name):
    ref=resolve('s22-73')
    w=s.WORK
    seconds=STUDY[name][1]
    check('kernel',s.sha(ref/'Image'),base.IMAGE)
    check('config',s.sha(ref/'kernel-build/.config'),base.CONFIG)
    check('parent_ap',s.sha(DONOR/'AP.tar.md5'),AP)
    ram,meta=extract(DONOR,ref)
    check('parent_archive',index(ram)==read(PRIVATE/'scratch/server5-73m/planned.json'))
    check('parent_init',base.digest(ram['init'][0]),base.S5_INIT)
    check('operator_seed',bool(ram[base.OPS][0]))
    check('reader',base.digest(ram['debian/server5_history.py'][0]),s.sha(s.HERE/'server5_history.py'))
    check('new_member',PROFILE not in ram)
    ram[PROFILE]=(f'{seconds}\n'.encode(),0o100400,0,0,0)
    common=ROOT/'capped/board-final/init'
    ram['init']=(common.read_bytes(),*ram['init'][1:])
    keys=w/'station'
    s.three.credentials(keys)
    for k in s.three.REPLACED:
        data=(keys/Path(k).name).read_bytes()
        check('fresh_'+k,data!=ram[k][0])
        ram[k]=(data,*ram[k][1:])
    ram[ENROLL]=(hmac.digest(ram['wifi.key'][0],server5_keys.TAG,'sha256'),*ram[ENROLL][1:])
    check('pc_private',all((keys/'client.key').read_bytes() not in v[0] for v in ram.values()))
    (w/'board-client.pub').write_bytes(ram['debian/etc/ssh/lab.pub'][0])
    v=read(DONOR/'delivery.json')
    v.update(duration=seconds,credentials={k:pin(keys/k) for k in v['credentials']},
             wifi_key=pin(keys/'wifi.key'),binding=pin(keys/'binding'))
    publish(w/'delivery.json',v)
    publish(w/'planned.json',index(ram))
    publish(w/'outer.json',meta)
    shutil.copyfile(ref/'Image',w/'Image')
    shutil.copytree(ref/'kernel-build',w/'kernel-build')
    shutil.copyfile(ROOT/'tree/g0q-bwmon.dtb',w/'dtb')
    check('dtb',s.sha(w/'dtb'),TREE)
    out=w/'capped/board-final'
    out.mkdir(parents=True,exist_ok=True)
    s.prev.emit(out,ram,ram['identity/binding'][0])
    publish(w/'built.json',dict(seconds=seconds,archive=s.sha(out/s.INITRD),init=s.sha(common)))


def loader():
    # Fresh manifests, with the default full-coverage check at both stages.
    sys.path.insert(0,str(s.RAM/'support/python-deps'))
    import build_loader
    import qualify_loader
    w=s.WORK
    built=read(w/'built.json')
    guest=w/'capped/board-final'
    kernel=w/'kernel-build'
    tree,image=w/'dtb',w/'Image'
    live=resolve('s22-dt')/'live.fdt'
    config=pin(kernel/'.config')
    check('config',config['sha256'],base.CONFIG)
    check('kernel',s.sha(image),base.IMAGE)
    check('kernel_copy',s.sha(kernel/'arch/arm64/boot/Image'),base.IMAGE)
    check('init',s.sha(guest/'init'),built['init'])
    check('archive',s.sha(guest/s.INITRD),built['archive'])
    check('tree',s.sha(tree),TREE)
    audit_candidate(live,tree)
    original=nodes(tree)
    dest=w/'carrier'
    dest.mkdir()
    banks,=[ranges(n['reg']) for n in original.values() if n.get('device_type')==b'memory\0']
    prep=publish(dest/'prepared.json',dict(kernel_build=str(kernel),live_fdt=pin(live),
                  config_sha256=base.CONFIG,dtb_sha256=TREE,memory_banks=banks,
                  candidate_reservations=fixed_reservations(original)))
    header=image.read_bytes()[:64]
    offset,size,flags=struct.unpack_from('<QQQ',header,8)
    check('Image_header',header[56:60]==b'ARM\x64' and not offset and size>=image.stat().st_size and flags==10)
    publish(dest/'kernel-1-result.json',dict(image=str(image),sha256=base.IMAGE,runtime_size=size,
            text_offset=offset,flags=flags,config_sha256=base.CONFIG,
            command=dict(prepared_sha256=prep['sha256'],script=pin(Path(__file__)))))
    publish(dest/'result.json',dict(vm=False,dtb=pin(tree),initrd_address=build_loader.INITRD,
            kernel_release=(kernel/'include/config/kernel.release').read_text().strip(),
            inputs=[config,pin(guest/'init'),pin(s.RAM/'board/transport',maximum=32<<20)],
            initramfs=pin(guest/s.INITRD,maximum=32<<20)))
    build_loader.build(s.RAM/'support',dest,dest,dest/'loader')
    qualify_loader.qualify(dest/'loader',dest/'loader-tests')


def audit(name):
    w=s.WORK
    ram,meta=extract(s.DEST,w)
    check('archive',index(ram)==read(w/'planned.json'))
    old=read(w/'outer.json')
    check('boot_envelope',all(meta[k]==old[k] for k in ('ramdisk','signature','cmdline')))
    changes=delta(read(PRIVATE/'scratch/server5-73m/planned.json'),index(ram))
    check('delta',changes,dict(added=[PROFILE],removed=[],changed=sorted(FRESH|{'init'})))
    study,seconds=STUDY[name]
    v=read(s.DEST/'delivery.json')
    check('study',(v['study'],v['duration']),(study,seconds))
    check('duration',ram[PROFILE][0],f'{seconds}\n'.encode())
    check('tree',s.sha(w/'dtb'),TREE)
    check('image',s.sha(w/'Image'),base.IMAGE)
    check('no_disk','storage' not in v)
    print('PASS',name,meta['members'],'members, same kernel, new tree and init')


def pack(name):
    import package,delivery
    package.pack()
    delivery.create(s.WORK/'capped/board-final',s.WORK/'carrier/package',s.DEST,STUDY[name][0])
    audit(name)


if __name__=='__main__':
    os.umask(0o077)
    name,action=sys.argv[1:3]
    check('profile',name in STUDY)
    s.paths(name)
    if action=='prepare':
        check('common',name,LONG)
        prepare(Path(sys.argv[3]))
    elif action=='loader':
        loader()
    else:
        {'board':board,'pack':pack,'audit':audit}[action](name)
