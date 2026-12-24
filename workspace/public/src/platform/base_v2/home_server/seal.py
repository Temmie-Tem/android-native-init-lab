"""Normal packaging only. Inactive until the shared heat kernel and
board policy are integrated and tested. No import or activation."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import tempfile

import phone
import proof
import qualify
from phone import MODEL, STAYS, OUT, old, require, read, sha, publish, seal_short

NAME = MODEL.loader


def verified_vm(work, kernel):
    require(work.parent==old.PRIVATE/'home-server' and work.resolve()==work
            and work.name.startswith('run-'), 'private VM results')
    receipts={}
    for mode in ('station', 'resume'):
        row=read(work/(mode+'.json'))
        log=max(work.glob(mode+'-*.log'))
        require(sha(log)==row['console_sha256'] and row['mode']==mode and
                row['outside_extent_unchanged'] and row['kernel_sha256']==kernel,
                'check='+mode+' measured=unbound limit=verified')
        counters=proof.station(log.read_bytes(),MODEL,resume=mode=='resume')
        require(all(row[k]==v for k,v in counters.items()),'counters')
        receipts[mode]=row
    return receipts


def main():
    os.umask(0o077)
    if os.nice(0)<12:os.nice(12-os.nice(0))
    (OUT/'tmp').mkdir(exist_ok=True,parents=True)
    tempfile.tempdir=str(OUT/'tmp')
    os.environ.update(TMPDIR=tempfile.tempdir,TMP=tempfile.tempdir,TEMP=tempfile.tempdir)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('installed',type=Path,help='closed S3 directory')
    p.add_argument('vm',type=Path,help='station and cold resume results')
    args=p.parse_args()
    run=args.installed.resolve(strict=True)
    dest=old.OUTPUTS/NAME
    require(not os.path.lexists(dest),'check=destination measured=exists limit=absent')
    post=seal_short.closure(run)
    require(hasattr(old.server4_thermal,'HEAT_KERNEL'),
            'check=shared_heat measured=absent limit=integrated')
    kernel=old.server4_thermal.HEAT_KERNEL
    tests=verified_vm(args.vm.resolve(strict=True),kernel)
    old.check_inputs()
    phone.gate.build(OUT/'modules')
    donor=old.sk.unpack(gzip.compress(old.base.unpack_initrd(old.WORK/'donor.zst'),mtime=0))
    require(hashlib.sha256(donor['network/modules/brcmfmac.ko'][0]).hexdigest()==old.WIFI,'packet ID')
    batch=Path(tempfile.mkdtemp(prefix='normal-',dir=OUT))
    print(batch,flush=True)
    root=batch/NAME
    root.mkdir()
    phone.build_ram(root,STAYS[NAME],donor,run)
    require(sha(root/'Image')==kernel,'heat kernel mismatch')
    image=root/'board-final'
    require(b'rehearsal_only' not in (image/'init').read_bytes() and
            (image/'server_heat.inc').is_file() and (image/'thermal.inc').is_file(),
            'check=policy measured=incomplete limit=normal_heat')
    seal_short.fresh(seal_short.qualify,root)
    carrier=root/'carrier'
    for level in (1,2,3):
        cmd=read(carrier/'entry-tests'/f'el{level}'/'command.json')['qemu']
        require(cmd.count('-m')==1 and cmd[cmd.index('-m')+1]=='1856M','entry RAM')
    require(seal_short.closure(run)==post,'S3 receipt changed')
    seal_short.fresh(qualify.offline,root,dest)
    for sub in ('loader','loader-tests','entry-tests'):
        shutil.copyfile(carrier/sub/'result.json',dest/(sub+'.json'))
    shutil.copyfile(root/'kernel-build/.config',dest/'.config')
    ap=sha(dest/'AP.tar.md5')
    require(ap==read(dest/'delivery.json')['ap']['sha256'] and seal_short.closure(run)==post,
            'check=seal measured=changed limit=verified')
    publish(dest/'server7.json',dict(profile=NAME,activation=False,kernel=kernel,
            ramdisk=sha(image/'init.cpio.zst'),init=sha(image/'init'),ap_sha256=ap,
            seconds=MODEL.seconds,blocks=MODEL.blocks,flushes=MODEL.flushes,vm=tests))
    print('Sealed',dest,ap)


if __name__=='__main__':
    main()
