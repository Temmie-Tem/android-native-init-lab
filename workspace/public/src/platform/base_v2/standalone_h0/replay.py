"""Offline ARM64/ext4 trial. Only disposable files and simulated radios in this VM."""
import fcntl
import json
import lzma
import os
from pathlib import Path
import re
import selectors
import shutil
import subprocess as sp
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT/'tests'))
import s22plus_detached_vm as radio
from s22plus_detached_vm import check, pinned, install

MAIN = ROOT.parent/'android-native-init-lab/workspace/private'
DEB = MAIN/'tools/generic-arm64-guest/root'
RELEASE = '6.12.94+deb13-arm64'
LINUX = DEB/'boot'/('vmlinuz-'+RELEASE)
DISK_MODULES = MAIN/'outputs/s22plus-honeydispatch-vm-20261216T183320Z-4dcs/initrd'
QEMU = radio.QEMU


def measurements(root):
    """Closed captures only. Keep engineering units, never the raw logs in the VM."""
    inputs = []
    for prefix, station in [('2ccd7b96','HEALTHY_6H'), ('a4793151','HEALTHY_30M'),
                            ('6536424f','BOTH_LOST')]:
        run, = (MAIN/'runs/s22plus-lean').glob(prefix+'*')
        result = json.loads((run/'result.json').read_bytes())
        check('closed', result['status'], 'ANDROID_CLOSED_HEALTHY')
        check('station', result['station'], station)
        rows = {}
        for f in (run/'station').glob('usb-tail-*.json'):
            for r in json.loads(f.read_bytes())['rows']:
                check('overlap', int(rows.setdefault(r['seq'], r) == r), 1)
        for n in range(1,len(rows)+1):
            r = rows[n]
            inputs.append((r['cpu'],r['battery'],r['soc'],r['boot']-r['gauge_ms']))
        if station=='HEALTHY_6H':
            check('run28_samples',len(rows),721)
        if station=='BOTH_LOST':
            log, = (run/'acm').glob('printk-*.log')
            check('hot_sample',int(b'cpu_mc value=65700 limit=65000' in log.read_bytes()),1)
    samples = ['%d %d %d %d\n'%row for row in inputs]
    install(root,'samples',''.join(samples))
    install(root,'first',''.join(samples[:21]))
    print('Retained rows',len(inputs),'ranges',[(min(c),max(c)) for c in zip(*inputs)],flush=True)
    return len(inputs)


def assemble(work):
    pinned(LINUX,'cbe59a02e7ea979a150661032440c94e2c4db0b735af2416e11ae5cac15a58e4')
    pinned(QEMU,'15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e')
    pinned(radio.DONOR,'3961978e512d07befd656dcc079043f9ebd433075a168a4ed9deae61979a4873')
    root = work/'guest'
    radio.fixture(root,work/'none')
    n = measurements(root)
    disk = 'virtio_mmio virtio_blk crc32c_generic jbd2 mbcache crc16 ext4'
    wireless = 'crypto_null gf128mul ghash-generic gcm cmac ccm libarc4 rfkill cfg80211 mac80211'
    for name in disk.split():
        shutil.copyfile(DISK_MODULES/(name+'.ko'),root/'mods'/(name+'.ko'))
    modules = DEB/'usr/lib/modules'/RELEASE/'kernel'
    for name in wireless.split()+['mac80211_hwsim']:
        path, = modules.rglob(name+'.ko.xz')
        (root/'mods'/(name+'.ko')).write_bytes(lzma.decompress(path.read_bytes()))
    flags = ['-Wall','-Wextra','-Werror','-Os','-s']
    sp.run(['cc', *flags, '-DFIXTURE_SEED', HERE/'attempt.c','-o','seed'],cwd=work,check=True)
    sp.run([work/'seed'],cwd=work,check=True)
    sp.run(['aarch64-linux-gnu-gcc',*flags,'-static',HERE/'attempt.c',
            '-o',root/'attempt'],check=True)
    sp.run(['file',root/'attempt'],check=True)
    init = (root/'init').read_text()
    script = (HERE/'init.sh').read_text().replace('@DISK@',disk).replace('@WLAN@',wireless)
    worker = init[init.index('insmod /mods/mac80211_hwsim'):init.index('echo "DETACHED PASS"')]
    worker = worker.replace('\nap_on\nwait_link', '\nif test "$1" = offline; then exit 0; fi\nap_on\nwait_link',1)
    install(root,'rescue-test','#!/bin/sh\nset -eu\n. /lan\n'+worker,0o755)
    init = init[:init.index('/model /rows')] + script
    install(root,'init',init,0o755)
    names = sorted(str(p.relative_to(root)) for p in root.rglob('*'))
    with (work/'ram.cpio').open('xb') as out:
        sp.run(['cpio','-o','--quiet','-H','newc','--owner=0:0'],cwd=root,
               input=('\n'.join(names)+'\n').encode(),stdout=out,check=True)
    source = work/'source'
    source.mkdir()
    (work/'pages').rename(source/'pages')
    sp.run(['mkfs.ext4','-q','-b','4096','-E','lazy_itable_init=0,lazy_journal_init=0',
            '-d',source,work/'template','32M'],check=True)
    return n


def boot(work,logs,disk,mode,expected,cut=False):
    args = [QEMU,'-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2','-m','640',
            '-accel','tcg,thread=single','-nodefaults','-no-reboot','-nic','none',
            '-display','none','-monitor','none','-serial','stdio','-kernel',LINUX,
            '-initrd',work/'ram.cpio','-append','console=ttyAMA0 loglevel=3 panic=1 trial='+mode]
    if disk:
        check('private_copy',int(disk.resolve().parent==work and disk.is_file()
              and disk.stat().st_nlink==1 and disk.name=='trial.ext4'),1)
        args.extend(['-drive',f'if=none,id=d,format=raw,cache=directsync,file={disk}',
                     '-device','virtio-blk-device,drive=d,logical_block_size=4096,physical_block_size=4096'])
    name = f'{len(list(logs.glob("*.log"))):02d}-{mode}'
    out = logs/(name+'.log')
    env = dict(LD_LIBRARY_PATH=str(QEMU.parents[1]/'lib/x86_64-linux-gnu'), TMPDIR=str(work),LANG='C')
    limit = 185 if mode=='radio' else 50
    until = time.monotonic()+limit
    data = bytearray()
    with out.open('xb') as log, sp.Popen(args,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,env=env) as vm:
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(vm.stdout,selectors.EVENT_READ)
                while True:
                    if not sel.select(max(0,until-time.monotonic())):
                        raise TimeoutError(f'check=vm_seconds value={limit} limit={limit}')
                    b = os.read(vm.stdout.fileno(),8192)
                    if not b:
                        break
                    data.extend(b)
                    log.write(b)
                    if cut and re.search(rb'^CUT \w+\r?\n', data, re.M):
                        vm.kill()  # Only this child, never an existing VM.
                        break
            check('exit',vm.wait(timeout=5),-9 if cut else 0)
        finally:
            if vm.poll() is None:
                vm.kill()
                vm.wait(timeout=5)
    text = data.decode(errors='replace').replace('\r','')
    check('guest_error',int('DETACHED FAIL' in text),0)
    events = [line for line in text.splitlines() if line.startswith(('H0 START','H0 RAM_RESCUE',
              'H0 DOWNLOAD','H0 CLEARED','HOLD ','CUT '))]
    if events!=expected:
        raise ValueError(f'check={name} value={events} limit={expected}')
    if mode=='radio':
        check('key_logins',text.count('H0 key login passed'),2)
        for note in ['H0 DHCP renewed without listener restart','H0 AP lost, lease withdrawn',
                     'H0 returned without USB or reboot','H0 RESCUE_SIGNOFF']:
            check(note,text.count(note),1)
    print(name,'PASS',*events,flush=True)
    return text


def suite(work,logs,n):
    disk = work/'trial.ext4'
    def fresh():
        shutil.copyfile(work/'template',disk)
    def trial(mode,*expect,cut=False):
        return boot(work,logs,disk,mode,list(expect),cut)
    fresh()
    test = trial('test')
    check('replayed_samples',test.count(f'H0 samples={n} PASS'),1)
    check('prefixes',test.count('H0 prefixes=28672 PASS'),1)
    for phase in (1,2):
        trial('hang',f'H0 START {phase}','CUT after_start',cut=True)
    trial('radio','H0 RAM_RESCUE','H0 DOWNLOAD')
    hold = 'HOLD check=handoff_spent value=1 limit=0'
    trial('next',hold)
    fresh()
    trial('hang','H0 START 1','CUT after_start',cut=True)
    for attempt in (2,1,1):
        log=trial('healthy',f'H0 START {attempt}','H0 CLEARED')
        check('continuous',log.count('H0 healthy_s=600 PASS'),1)
    trial('rescue-hang','H0 RAM_RESCUE','CUT in_rescue',cut=True)
    trial('next','H0 DOWNLOAD')
    trial('next',hold)
    for mode in ['tear','tear-clear']:
        fresh()
        trail=['H0 START 1'] if mode=='tear-clear' else []
        trial(mode,*trail,'CUT half_page',cut=True)
        trial('next','HOLD check=canonical_pair value=0 limit=1')
    fresh()
    for mode,reason in [('hot','cpu_mc_lt value=70000 limit=70000'),
                        ('drain','drain_mc_lt value=68000 limit=68000'),('empty','soc_gt value=35 limit=35'),
                        ('lost','sensor_valid value=0 limit=1')]:
        trial(mode,'HOLD check='+reason)
    trial('stale','H0 START 1','HOLD check=local_probe_ms_lt value=5000 limit=5000')
    trial('run31','H0 START 2')
    fresh()
    trial('rootfail','H0 RAM_RESCUE','H0 DOWNLOAD')
    fresh()
    trial('normal','H0 START 1')
    trial('normal','H0 START 2')
    offline=trial('offline','H0 RAM_RESCUE','H0 DOWNLOAD')
    check('offline_timeout',offline.count('H0 RESCUE_TIMEOUT'),1)
    check('no_peer',offline.count('key login passed'),0)
    fresh()
    trial('normal','H0 START 1')
    trial('normal','H0 START 2')
    trial('wrong-ticket','H0 RAM_RESCUE','HOLD check=rescue_generation value=4 limit=0')
    fresh()
    trial('post-sync','CUT before_dispatch',cut=True)
    trial('normal','H0 START 2')
    boot(work,logs,None,'absent',['HOLD check=media value=0 limit=1'])


def main():
    os.umask(0o077)
    os.nice(6)
    logs=Path(tempfile.mkdtemp(dir=radio.SCRATCH,prefix='standalone-log-'))
    print('private receipts',logs.name,flush=True)
    with tempfile.TemporaryDirectory(dir=logs) as td:
        os.environ.update(TMPDIR=td,TEMP=td,TMP=td)
        work=Path(td)
        n=assemble(work)
        with radio.LOCK.open('rb') as lock:
            deadline=time.monotonic()+2400
            while True:
                try:
                    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic()>=deadline:
                        raise TimeoutError('check=lock_s value=2400 limit=2400')
                    time.sleep(1)
            suite(work,logs,n)
    print('PASS',len(list(logs.glob('*.log'))),'ARM64 guests, no live device')


if __name__=='__main__':
    main()
