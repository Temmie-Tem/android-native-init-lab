"""H0 only. Package normal service after cold, active and idle VM proof.
This command neither imports the delivery nor authorizes its use."""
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


def verified_vm(work, kernel, *, heat=None):
    require(work.parent==old.PRIVATE/'home-server' and work.resolve()==work
            and work.name.startswith('run-'), 'private VM results')
    receipts={}
    require(heat in (None,'heat-apt','heat-idle'),'unknown timing mode')
    modes=(heat,) if heat else ('station','resume')
    for mode in modes:
        row=read(work/(mode+'.json'))
        log=max(work.glob(mode+'-*.log'))
        require(sha(log)==row['console_sha256'] and row['mode']==mode and
                row['outside_extent_unchanged'] and row['kernel_sha256']==kernel,
                'check='+mode+' measured=unbound limit=verified')
        if heat:
            counters=proof.heat(log.read_bytes(),MODEL,mode)
            require(row['nice']==0 and counters['limit_ms']==old.server4_thermal.constant('S4_DRAIN_MS'),
                    'check=timing measured=unexpected limit=normal_shared')
        else:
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
    seal_short.vm_lock()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('installed',type=Path,help='closed S3 directory')
    p.add_argument('vm',type=Path,help='station and cold resume results')
    p.add_argument('active',type=Path,help='apt verified thermal close results')
    p.add_argument('idle',type=Path,help='idle verified thermal close results')
    p.add_argument('publication',type=Path,help='closed publication matrix including the baseline')
    p.add_argument('recovered',type=Path,help='full station + resume after interrupted first publication')
    p.add_argument('permits',type=Path,help='expiry and withdrawal transcripts')
    p.add_argument('first',type=Path,help='closed first attended server7')
    p.add_argument('baseline',type=Path,help='retained unchanged fault and isolation results')
    args=p.parse_args()
    run=args.installed.resolve(strict=True)
    dest=old.OUTPUTS/NAME
    require(not os.path.lexists(dest),'check=destination measured=exists limit=absent')
    from scripts.lab.build_inputs import prepare
    prepare('server7-30')
    post=seal_short.closure(run)
    import original
    first=args.first.resolve(strict=True)
    require(first.parent==seal_short.RUNS and (first/'result.json').is_file(),'first closure')
    closure=read(first/'result.json')
    prior=old.OUTPUTS/'server7-30'
    require(closure['status']=='ANDROID_CLOSED_HEALTHY' and closure['station']=='HEALTHY_30M' and
            closure['attendance']=='attended' and closure['ap_sha256']==original.FIRST_AP==sha(prior/'AP.tar.md5') and
            read(prior/'delivery.json')['storage']==phone.STORAGE,'first AP/approval envelope')
    record=seal_short.slot_read.decode(first,'server7-30',run)
    require(not record['errno'] and record['ro']==[7,4,7] and record['completed']==7,'first proof')
    require(hasattr(old.server4_thermal,'HEAT_KERNEL'),
            'check=shared_heat measured=absent limit=integrated')
    import kernel_pin
    kernel=kernel_pin.IMAGE
    tests=verified_vm(args.vm.resolve(strict=True),kernel)
    tests.update(verified_vm(args.active.resolve(strict=True),kernel,heat='heat-apt'))
    tests.update(verified_vm(args.idle.resolve(strict=True),kernel,heat='heat-idle'))
    import audit, stop_test
    matrix=args.publication.resolve(strict=True)
    require(matrix.parent==old.PRIVATE/'home-server' and matrix.name.startswith('run-'),'publication trial')
    recovery=audit.publications(matrix,kernel)
    leases=args.permits.resolve(strict=True)
    require(leases.parent==old.PRIVATE/'home-server' and leases.name.startswith('run-'),'lease trial')
    permits=audit.leases(leases,kernel)
    import checks,subprocess,sys
    checks.reservation()
    checks.budget()
    subprocess.run([sys.executable,'-B',phone.HERE/'consent_test.py'],check=True)
    inherited=args.baseline.resolve(strict=True)
    require(inherited.parent==old.PRIVATE/'home-server' and inherited.name.startswith('run-'),'baseline VM')
    other=audit.extra(inherited,kernel,MODEL)
    missing=read(args.vm/'absent.json')
    raw=max(args.vm.glob('absent-*.log')).read_bytes()
    require(missing['outside_extent_unchanged'] and missing['kernel_sha256']==kernel and
            missing['console_sha256']==hashlib.sha256(raw).hexdigest(),'absent evidence')
    audit.refusals.verify('absent',raw)
    subprocess.run([sys.executable,'-B',phone.HERE/'upgrade_test.py'],check=True)
    recovered=args.recovered.resolve(strict=True)
    restart=verified_vm(recovered,kernel)
    require(recovered!=args.vm.resolve(strict=True) and
            b'PUBLICATION_LOSS selector_parent' in (recovered/'interrupted.log').read_bytes(),
            'check=first_cut measured=missing limit=selector_parent')
    resumed=max(recovered.glob('station-*.log')).read_bytes()
    require(b'VM STEP verified-A' in resumed and b'SERVER7_READY' in resumed,
            'check=fresh_boot measured=incomplete limit=verified_A_and_recovery')
    require(resumed.count(b'NOTE lease-ms=')>=2,'no successful renewal')
    old.check_inputs()
    phone.gate.build(OUT/'modules')
    require(sha(OUT/'modules/board.ko')=='c47aa3fab632277e4b07d9d2980b219bfca21695d7e851d78ab5b72fc311b42b',
            'first attended UFS gate changed')
    donor=old.sk.unpack(gzip.compress(old.base.unpack_initrd(old.WORK/'donor.zst'),mtime=0))
    require(hashlib.sha256(donor['network/modules/brcmfmac.ko'][0]).hexdigest()==old.WIFI,'packet ID')
    batch=Path(tempfile.mkdtemp(prefix='normal-',dir=OUT))
    print(batch,flush=True)
    root=batch/NAME
    root.mkdir()
    phone.build_ram(root,STAYS[NAME],donor,run)
    require(sha(root/'Image')==kernel,'heat kernel mismatch')
    image=root/'board-final'
    for part,folder in (('server_heat.inc','resident_ram'),('server_heat.h','resident_ram'),
                        ('thermal.inc','diskroot/slots'),('storage_heat.h','diskroot/slots')):
        require(sha(image/part)==sha(phone.HERE.parent/folder/part),'policy drift '+part)
    for prior in (True,False):stop_test.test(image,prior)
    init=(image/'init').read_bytes()
    require(all(x in init for x in (b'heat-close-ms',b'cpu-drain-mc',b'cpu_drain_ms',b'selector_auth')) and
            all(x not in init for x in (b'rehearsal_only',b'heat-unpack',b'heat-apt',b'cut_unqualified',
                                        b'cut-spent',b'panic-test')), 'check=policy measured=incomplete limit=normal_heat')
    seal_short.fresh(seal_short.qualify,root)
    carrier=root/'carrier'
    for level in (1,2,3):
        cmd=read(carrier/'entry-tests'/f'el{level}'/'command.json')['qemu']
        qualify.entry_memory(cmd)
    require(seal_short.closure(run)==post,'S3 receipt changed')
    seal_short.fresh(qualify.offline,root,dest)
    for sub in ('loader','loader-tests','entry-tests'):
        shutil.copyfile(carrier/sub/'result.json',dest/(sub+'.json'))
    shutil.copyfile(root/'kernel-build/.config',dest/'.config')
    shutil.copyfile(OUT/'leased-kernel/System.map',dest/'System.map')
    ap=sha(dest/'AP.tar.md5')
    require(ap==read(dest/'delivery.json')['ap']['sha256'] and seal_short.closure(run)==post,
            'check=seal measured=changed limit=verified')
    publish(dest/'server7.json',dict(profile=NAME,activation=False,kernel=kernel,
            predecessor=original.FIRST_AP,resume_only=True,missing=missing,
            ramdisk=sha(image/'init.cpio.zst'),init=sha(image/'init'),ap_sha256=ap,
            permits=permits,storage=phone.STORAGE,seconds=MODEL.seconds,blocks=MODEL.blocks,flushes=MODEL.flushes,vm=tests,publication=recovery,recovered=restart,checks=other))
    print('Sealed',dest,ap)


if __name__=='__main__':
    main()
