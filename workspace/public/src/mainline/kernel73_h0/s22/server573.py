"""H0 composition and exact per-file evidence for the two closed FYG8 APs."""
from compression import zstd
import gzip
import hashlib
import hmac
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/'platform/base_v2/resident_ram'))
import server5 as s
import server5_keys
import server5_clock
import watch
from s22plus_autonomous_inspect_v1 import unpack_boot
from s22plus_native_records_v3 import read, pin, verify, publish
from scripts.lab.build_inputs import local_receipt, resolve

SIX=21600
NAME='server5-73'
PRIVATE=s.PRIVATE
MAIN=s.first.MAIN/'workspace/private'

W=PRIVATE/'scratch'/NAME
FINAL=W/'capped/board-final'
DT='5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb'
CONFIG='e6afee02514fb15e0d1baea3fb9d07103e5a86f779a0471dc971b12564dd3c7e'
IMAGE='796148ea726573859ebfb1d587c11112b2da325efcc17a825de1a28614c5a670'
S5_INIT='74fc3f291919a4e2eaea0d52c9bbc879caa6fde98a86a59e8f7c9496e9453046'
OLD_AP='ffa18399a78e7b3f616f0531d4b9688cb8f75cdc778d131aff48470d5836319d'
NEW_AP='7b93586f47d20bbddc139ffcdc7836b6afc4265549a092e7f6db9ba7b1249859'
POWER='pc-power/pc_service_power.ko'
OPS='debian/etc/ssh/operators'
ENROLL='debian/etc/ssh/enroll'


def check(name,got,want=True):
    if got!=want:
        raise ValueError(f'check={name} value={got} limit={want}')


def digest(b):
    return hashlib.sha256(b).hexdigest()


def closed(folder,expected,seconds):
    check('donor_ap',s.sha(folder/'AP.tar.md5'),expected)
    # Read only terminal lean results. No owner, grant or live trace lookup.
    runs=MAIN/'runs/s22plus-lean'
    matches=[p.parent for p in runs.glob('*/result.json') if read(p).get('ap_sha256')==expected]
    for path in matches:
        result=read(path/'result.json')
        if result.get('station')!=('HEALTHY_6H' if seconds==SIX else 'HEALTHY_30M'):
            continue
        check('original_closure',result['status'],'ANDROID_CLOSED_HEALTHY')
        check('transfer',result['candidate'],'TRANSFERRED')
        check('armed',result['armed_finish']['armed'])
        check('direct_return',result['armed_finish']['received_ns']<
              read(path/'restore/intent.json')['boottime_ns']<result['armed_finish']['download_before_ns'])
        task=read(path/'task.json')
        check('task_boot',task['boot_sha256'],s.sha(folder/'boot.img'))
        check('task_ap',task['ap']['sha256'],expected)
        check('same_import',s.sha(verify(task['ap'],maximum=128<<20)),expected)
        check('duration',read(verify(task['station']))['duration'],seconds)
        print('closed AP',expected,result['attendance'],result['station'],flush=True)
        return task
    raise ValueError('check=closed_result value=0 limit=1')


def __getattr__(name):
    # The restart builder imports REF. Reader-only imports need no private inputs.
    if name == 'REF':
        return resolve('s22-73')
    raise AttributeError(name)


def extract(folder, reference=None, *, previous=False):
    if reference is None:
        reference = resolve('s22-73')
    obj=unpack_boot((folder/'AP.tar.md5').read_bytes())
    check('outer_boot',obj['image_sha256'],s.sha(folder/'boot.img'))
    blob=obj['kernel']
    i=blob.index(bytes.fromhex('28b52ffd'))
    stream=zstd.ZstdDecompressor()
    raw=stream.decompress(blob[i:])
    check('cpio_frame',stream.eof)
    if not previous:
        for name in ('Image','dtb'):
            check('embedded_'+name,blob.count((reference/name).read_bytes()),1)
    check('embedded_dtb',blob.count((reference/'dtb').read_bytes()),1)
    # Delegate the full newc metadata round trip, including order, to the donor reader.
    ram=s.sk.unpack(gzip.compress(raw,mtime=0))
    return ram,dict(ramdisk=digest(obj['ramdisk']),signature=obj['signature_sha256'],
                    cmdline=obj['header']['cmdline'],archive=digest(raw),
                    loader_bytes=len(blob),members=len(ram))


def index(ram):
    return {k:[digest(v[0]),*v[1:]] for k,v in ram.items()}


def delta(left,right):
    return dict(added=sorted(right.keys()-left.keys()),removed=sorted(left.keys()-right.keys()),
                changed=sorted(k for k in left.keys()&right.keys() if left[k]!=right[k]))


def board():
    REF=resolve('s22-73')
    PREVIOUS=resolve('s22-server5')
    S5=PREVIOUS/'outputs/server5'
    V73=resolve('s22-73-ap')
    r28=closed(S5,OLD_AP,SIX)
    r30=closed(V73,NEW_AP,1800)
    check('handset',r28['target']==r30['target'])
    print('scope matches',r28['scope']==r30['scope'],flush=True)
    check('Image',s.sha(REF/'Image'),IMAGE)
    check('dtb',s.sha(REF/'dtb'),DT)
    cfg=(REF/'kernel-build/.config').read_bytes()
    check('config',digest(cfg),CONFIG)
    check('no_ufs',b'# CONFIG_SCSI_UFSHCD is not set' in cfg)
    image=(REF/'Image').read_bytes()
    check('ikconfig',zlib.decompress(image[image.index(b'IKCFG_ST')+8:],31)==cfg)
    old,meta=extract(S5, REF, previous=True)
    current,meta73=extract(V73, REF)
    check('init28',digest(old['init'][0]),S5_INIT)
    check('donor_outer',all(meta[k]==meta73[k] for k in ('ramdisk','signature','cmdline')))
    check('donor_layout',not current.keys()-old.keys())
    new=old.copy()

    def replace(k,data):
        new[k]=(data,*old[k][1:])

    release=(REF/'kernel-build/include/config/kernel.release').read_text().strip()
    check('release',release,'7.3.11-g0q-ram-h0')
    check('meter30',current[POWER][0]==(REF/'kbuild/pc_service_power.ko').read_bytes())
    check('meter6h',s.sha(W/'kbuild/pc_service_power.ko'),
          'a63ead2350d2e0b77187f64b877a1acb74657aecf871d530493d963486bda09d')
    for k in old:
        if not k.endswith('.ko'):
            continue
        if k==POWER or k=='nft_limit.ko':
            root=W if k==POWER else REF
            data=(root/'kbuild'/Path(k).name).read_bytes()
        else:
            data=current[k][0]
        replace(k,data)
        mod=W/'modules'/k
        mod.parent.mkdir(parents=True,exist_ok=True)
        mod.write_bytes(data)
        check(k+'_ABI',sp.check_output(['modinfo','-F','vermagic',mod],text=True).split()[0],release)
        check(k+'_arch','ARM aarch64' in sp.check_output(['file',mod],text=True))
    watch.check(W/'modules/reg.ko',release)
    check('registration_reproduction',new['reg.ko'][0]==(W/'prep/src/lab/watch/g0q_wdt_lifecycle.ko').read_bytes())
    check('driver_reproduction',new['driver.ko'][0]==(W/'prep/src/lab/watch/gunyah_wdt.ko').read_bytes())
    exports={l.split()[1] for l in (REF/'kernel-build/vmlinux.symvers').read_text().splitlines()}
    needed=set()
    for mod in (W/'modules').rglob('*.ko'):
        for line in sp.check_output(['aarch64-linux-gnu-nm',mod],text=True).splitlines():
            tokens=line.split()
            if tokens[0]=='U':
                needed.add(tokens[-1])
            if tokens[-1].startswith('__ksymtab_'):
                exports.add(tokens[-1][10:])
    check('unresolved_symbols',len(needed-exports),0)
    print('module closure',len(needed),'imports',flush=True)
    keys=W/'station'
    s.three.credentials(keys)
    for k in s.three.REPLACED:
        data=(keys/Path(k).name).read_bytes()
        check('fresh_'+k,data not in (old[k][0],current[k][0]))
        replace(k,data)
    replace(ENROLL,hmac.digest(new['wifi.key'][0],server5_keys.TAG,'sha256'))
    check('enrollment_rotation',new[ENROLL]!=old[ENROLL])
    operators=server5_keys.parse(s.OPERATORS.read_bytes())
    check('operator_seed',bool(operators))
    replace(OPS,operators)
    print('operator_count',len(operators.splitlines()),'seed_changed',old[OPS]!=new[OPS],flush=True)
    s.hostkey(s.HOST)
    check('host_identity',new['debian/etc/ssh/host'][0]==s.HOST.read_bytes())
    check('host_public',new['debian/etc/ssh/host.pub'][0]==s.HOST.with_suffix('.pub').read_bytes())
    public=new['debian/etc/ssh/lab.pub'][0]
    pc=MAIN/'outputs/s22plus-lean-images/debian/lab-client'
    check('pc_login',sp.check_output(['ssh-keygen','-y','-P','','-f',pc]).split()[:2]==public.split()[:2])
    check('no_pc_private',all(secret not in v[0] for secret in ((keys/'client.key').read_bytes(),pc.read_bytes())
                              for v in new.values()))
    (W/'board-client.pub').write_bytes(public)
    old_delivery=read(S5/'delivery.json')
    check('server5_duration',old_delivery['duration'],SIX)
    old_delivery['lan_identity']=local_receipt(old_delivery['lan_identity'],S5/'lan_identity')
    old_delivery.update(credentials={k:pin(keys/k) for k in old_delivery['credentials']},
                        wifi_key=pin(keys/'wifi.key'),binding=pin(keys/'binding'))
    publish(W/'delivery.json',old_delivery)
    FINAL.mkdir(parents=True)
    for p in (PREVIOUS/'scratch/server5/capped/board-final').iterdir():
        if p.suffix in ('.inc','.c','.h'):
            shutil.copyfile(p,FINAL/p.name)
    shutil.copyfile(W/'prep/src/net/netfilter/nft_limit.c',W/'kbuild/nft_limit.c')
    s.base.compile_init(FINAL,SIX,[])
    check('rendered_server5',s.sha(FINAL/'init'),S5_INIT)
    # Private manifests contain only normalized identities and metadata. No data bytes.
    for name,ram in [('run28',old),('run30',current),('planned',new)]:
        publish(W/(name+'.json'),index(ram))
    publish(W/'outer.json',dict(run28=meta,run30=meta73))
    shutil.copyfile(REF/'Image',W/'Image')
    shutil.copytree(REF/'kernel-build',W/'kernel-build')
    (W/'overlay').mkdir()
    shutil.copyfile(REF/'dtb',W/'overlay/merged.dtb')
    s.prev.emit(FINAL,new,new['identity/binding'][0])
    publish(W/'built.json',dict(seconds=SIX,archive=s.sha(FINAL/s.INITRD),init=S5_INIT))


def audit():
    ram,meta=extract(s.DEST, resolve('s22-73'))
    planned=read(W/'planned.json')
    check('exact_archive',index(ram)==planned)
    for k,item in read(W/'outer.json').items():
        check(k+'_outer',all(item[f]==meta[f] for f in ('ramdisk','signature','cmdline')))
        changes=delta(read(W/(k+'.json')),index(ram))
        receipt=W/(k+'-diff.json')
        if receipt.exists():
            check(k+'_diff_replay',read(receipt)==changes)
        else:
            publish(receipt,changes)
        print(k,{key:len(items) for key,items in changes.items()})
    print('verified archive',meta['members'],meta['loader_bytes'])


if __name__=='__main__':
    os.umask(0o077)
    s.paths(NAME)
    s.four.CONFIG=CONFIG
    actions={'board':board,'loader':s.loader,'pack':s.pack,'audit':audit,
             'clock':lambda:server5_clock.check(W)}
    actions[sys.argv[1]]()
