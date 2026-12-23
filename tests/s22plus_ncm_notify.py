"""Offline only. python3 -I -B tests/s22plus_ncm_notify.py, from the honey tree.

Build the real 7.2.11 function twice as a VM-only configfs function
named trial. Drop positive CONNECT at the host, after USB completion.
The only NICs are inside the diskless guest. No BOOT or AP builder.
"""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / 'workspace/private/scratch'
PERF = ROOT / 'workspace/public/src/platform/base_v2/perf'
OUT = ROOT.parent / 'android-native-init-lab/workspace/private/outputs'
BUILD = OUT / 's22plus-performance-h0-20261214/kernel'
SRC = BUILD / 'source'
GADGET = SRC / 'drivers/usb/gadget'
FUNCTION = GADGET / 'function'
IMAGE = BUILD / 'arch/arm64/boot/Image'
QEMU = SCRATCH / 'ram30/qemu/bin/qemu-system-aarch64'
LOCK = Path('/tmp/claude-1000/s/771088834033/scratchpad/vm.lock')


def check(name, value, expected):
    if value != expected:
        raise ValueError(f'check={name} value={value} expected={expected}')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def once(text, old, new):
    check('replacement_' + old.split('(')[0].strip().split()[-1], text.count(old), 1)
    return text.replace(old, new)


def modules(work):
    source = FUNCTION / 'f_ncm.c'
    check('function_sha256', sha(source), 'bb9de74ed95cae3d7799222e5bafd8551c9910aae6f24fde517997fd46c6d497')
    check('host_sha256', sha(SRC/'drivers/net/usb/cdc_ncm.c'),
          '1a867899755dac1928b0a42c5c06bf352812a4ae39af82ab472007218f7658d5')
    path = work/'f_ncm.c'
    shutil.copyfile(source, path)
    for patch, module in [('ncm-flush', 'baseline'), ('ncm-notify', 'candidate')]:
        sp.run(['patch', '--batch', '--forward', '--fuzz=0', path, PERF/(patch+'.patch')], check=True)
        if module == 'baseline':
            check('timer_sha256', sha(path), '0c12460759232f2988d964b225d0ab5c9eb61c12558787db136afa6f2d41a8bd')
        (work/(module+'.c')).write_text(once(path.read_text(), 'DECLARE_USB_FUNCTION_INIT(ncm,',
                                            'DECLARE_USB_FUNCTION_INIT(trial,'))
    for name in ['mii.c', 'usb/usbnet.c', 'usb/cdc_ether.c']:
        shutil.copyfile(SRC/'drivers/net'/name, work/Path(name).name)
    for name in ('cdc-acm.c', 'cdc-acm.h'):
        shutil.copyfile(SRC/'drivers/usb/class'/name, work/name)
    shutil.copyfile(GADGET/'udc/dummy_hcd.c', work/'dummy_hcd.c')
    text = (SRC/'drivers/net/usb/cdc_ncm.c').read_text()
    point = 'static void cdc_ncm_status('
    text = once(text, point, '''static unsigned int lose, positive, speed_seen, dropped;
module_param(lose, uint, 0400);
module_param(positive, uint, 0400);
module_param(speed_seen, uint, 0400);
module_param(dropped, uint, 0400);

''' + point)
    conn = 'case USB_CDC_NOTIFY_NETWORK_CONNECTION:'
    text = once(text, conn, conn + '''
		if (event->wValue && ++positive <= lose) {
			dropped++;
			return;
		}''')
    speed = 'case USB_CDC_NOTIFY_SPEED_CHANGE:'
    (work/'cdc_ncm.c').write_text(once(text, speed, speed + '\n\t\tspeed_seen++;'))
    (work/'Makefile').write_text(f'ccflags-y := -I{FUNCTION} -I{GADGET}\n'
        'obj-m := baseline.o candidate.o dummy_hcd.o mii.o usbnet.o cdc_ether.o cdc_ncm.o cdc-acm.o\n')
    sp.run(['make', '-s', '-j3', '-C', BUILD, 'ARCH=arm64', 'CROSS_COMPILE=aarch64-linux-gnu-',
            'M='+str(work), 'modules'], check=True)
    return path


def run(work, guest, name, loss, mode=''):
    # Reuse the lab kernel, with no physical controller, drives or external network.
    case = f'{name}-{loss}' + ('-' + mode if mode else '')
    for marker in ('late', 'unbind'):
        (guest/marker).unlink(missing_ok=True)
    if mode:
        (guest/mode).touch()
    shutil.copyfile(work/(name+'.ko'), guest/'trial.ko')
    (guest/'loss').write_text(str(loss))
    archive = work/'vm.cpio'
    members = [str(item.relative_to(guest)) for item in sorted(guest.iterdir())]
    with archive.open('wb') as stream:
        sp.run(['cpio', '-o', '--quiet', '-H', 'newc', '--owner=0:0'], input=('\n'.join(members)+'\n').encode(),
               cwd=guest, stdout=stream, check=True)
    log = work.parent/(case+'.log')
    cmd = ['flock', '-w', '180', LOCK, 'timeout', '-k', '3', '65', QEMU,
           '-machine', 'virt,gic-version=3,virtualization=on', '-cpu', 'cortex-a76', '-smp', '2',
           '-m', '768', '-nodefaults', '-display', 'none', '-monitor', 'none', '-no-reboot',
           '-serial', 'stdio', '-nic', 'none', '-kernel', IMAGE, '-initrd', archive]
    with log.open('xb') as stream:
        result = sp.run(cmd, stdin=sp.DEVNULL, stdout=stream, stderr=sp.STDOUT, cwd=work,
                        env=dict(PATH='/usr/bin:/bin', LC_ALL='C',
                                 LD_LIBRARY_PATH=str(QEMU.parents[1]/'lib/x86_64-linux-gnu')))
    text = log.read_text(errors='replace')
    for line in text.splitlines():
        if line.startswith('VM_'):
            print(case, line, flush=True)
    check(case+'_exit', result.returncode, 0)
    check(case+'_wait', text.count('VM_WAIT '), 1)
    check(case+'_end', text.count('VM_END'), 1)
    found = re.findall(r'VM_LINK first_ms=(-?\d+) carrier=(\d+) positive=(\d+) speed=(\d+) dropped=(\d+)', text)
    check(case+'_link_count', len(found), 1)
    first, carrier, positives, speeds, dropped = map(int, found[0])
    delivered = (name == 'candidate' and loss < 3 and mode != 'unbind') or loss == 0
    bound = 1 if name == 'baseline' or mode == 'unbind' else 3
    check(case+'_drops', dropped, min(loss, bound))
    check(case+'_carrier', carrier, int(delivered))
    check(case+'_seen', int(first >= 0), int(delivered))
    if not delivered:
        check(case+'_bounded', positives, bound)


def main():
    os.umask(0o077)
    os.nice(5)
    check('kernel_sha256', sha(IMAGE), '3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c')
    check('qemu_sha256', sha(QEMU), '15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e')
    logs = Path(tempfile.mkdtemp(prefix='notify-', dir=SCRATCH))
    print(logs, flush=True)
    work = logs/'build'
    work.mkdir()
    os.environ.update(TMPDIR=str(work), LC_ALL='C')
    for var in ('KBUILD_OUTPUT', 'KCONFIG_CONFIG', 'MAKEFLAGS', 'KCFLAGS', 'CROSS_COMPILE'):
        os.environ.pop(var, None)
    path = modules(work)
    guest = work/'guest'
    guest.mkdir()
    for directory in ['dev', 'sys', 'proc', 'config']:
        (guest/directory).mkdir()
    for file in work.glob('*.ko'):
        if file.stem not in ('baseline', 'candidate'):
            shutil.copyfile(file, guest/file.name)
    sp.run(['aarch64-linux-gnu-gcc', '-static', '-s', '-O2', '-Wall', '-Wextra', '-Werror',
            Path(__file__).with_suffix('.c'), '-o', guest/'init'], check=True)
    sp.run(['file', guest/'init', work/'candidate.ko', work/'cdc_ncm.ko'], check=True)
    print('patched source', sha(path), flush=True)
    run(work, guest, 'baseline', 1)
    for loss in (1, 2, 0, 4):
        run(work, guest, 'candidate', loss)
    run(work, guest, 'candidate', 1, 'unbind')
    run(work, guest, 'candidate', 0, 'late')
    shutil.rmtree(work)
    print('PASS notification loss matrix')


if __name__ == '__main__':
    main()
