"""Offline 7.2.11 y2q build in a fresh private analysis directory.

Run setup with --donor pointing to B and --previous to the old ID image,
then init, kernel and package. Supply the run-4 directory as the last
positional input throughout. Use the same retained Debian and loader inputs
as usb-ssh. check.py builds the peer into a separate VM-only overlay.
"""
from pathlib import Path
import argparse
import os
import shutil
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
Y = HERE.parents[1]
X = Y / 'usb-ssh'
V = HERE.parent / 'mux-rc0'
sys.path[:0] = [str(Y), str(X)]
from build_consolidated import loader, local_adapter

read = loader.read_bound
BOARD = 'dd8cdfe856bfc814418b07e596b9570083aa2325b1c8d4f73b81059f26336331'
PINS = {
    'board': ('3a171948fa11a18b185a3ae0fd163c37506103bc98ab44a0f94ad7c88dadb9f4',
              'cc47ecddf22d3391af2c8bc2791235968dc7ebe75d8bde7ee40c6a2ec601a001', 6946816),
    'model': ('6f944cdd5c37837f94a1f078385ea5c1e3f72e4a71773472b0a0d3689b88d8ca',
              'c24e1a9da9ef379ee91a3c51fc0ba3abf4b69f760b344b70faa6bf6954370481', 7798784),
}


def patch(src, diff):
    sp.run(['patch', '--no-backup-if-mismatch', '--batch', '--forward', '-F0', '-p1'],
           input=diff, cwd=src, check=True, timeout=20)


def port(src, model):
    dwc = src/'drivers/pci/controller/dwc'
    read(dwc/'pcie-qcom.c', '1971fcc4ff9da6611838f08afd5e54d0e66bd3ad50a42c42ee3f9ace76b72206')
    read(dwc/'y2q-id.inc', '920ddb9213cac48a58fcc6bbe30546bdd02914de1ba708818a907b04b8a8ca0f')
    read(src/'drivers/base/platform.c', 'e192ef1d8153c781c7f14096398c0eb75c7023f6f1bc81071153e1217b4cc0e0')
    read(src/'drivers/base/dd.c', 'edabf91f8bf86a571a8c8ce5f1d77a3087195effcfd983d4df42c3001c0029c1')
    read(src/'drivers/phy/qualcomm/phy-qcom-qmp-pcie.c',
         '656bf507affd9c47d4ac63df0e58547d4f0614c34915284f8d0dc8f0b395acaa')
    patch(src, read(V/'late.patch', 'd33c6c9eb34bc51a9feb7436c616e314b852f03a8080ba70409333877b0d327d'))
    for variant in ('selector.patch', 'steps.patch'):
        patch(src, (HERE/variant).read_bytes())
    shutil.copyfile(HERE/'steps.inc', dwc/'steps.inc')
    if model:
        prev = read(V/'model.patch', '983a21d2f352df7de463241538acca52d6df143bc0f6a8b6240ba797a3154127')
        # Only the mailbox and real UDC-absence model. Never copy probe bypasses.
        patch(src, prev[:prev.index(b'--- a/drivers/phy/')])
        patch(src, (HERE/'vm.patch').read_bytes())
        phy = src/'drivers/phy/qualcomm'
        shutil.copyfile(HERE/'y2q-sim.c', phy/'y2q-sim.c')
        with (phy/'Makefile').open('a') as f:
            f.write('\nobj-y += y2q-sim.o\n')


def setup(d, donor, previous):
    mod = recipe(d, donor)
    mod.setup(d)
    shutil.copytree(donor/'reference', d/'reference')
    (d/'candidate/board.dtb').write_bytes(read(previous/'candidate/board.dtb', BOARD))
    for mode in PINS:
        src, _ = mod.paths(d, mode)
        port(src, mode == 'model')


def stage(c):
    read(c/'board.dtb', BOARD)
    read(c/'return.h', 'c4385aeb25cf7ab8c0fa3ce9990b1f1e43d1ffb8761062520b6f919d36c21933')
    read(c/'init.c', 'd21c2e6646c63d52e59bb1b2e16e4a2950edd7ff6046119dd4e611da8816d2a5')
    sp.run(['patch', '-F0', '-p1', '--batch'], input=(HERE/'record.patch').read_bytes(), cwd=c, check=True)
    shutil.copyfile(X/'service.h', c/'service.h')
    sp.run(['patch', '-F0', '-p1', '--batch'], input=(HERE/'latch.patch').read_bytes(), cwd=c, check=True)
    shutil.copyfile(HERE/'log.h', c/'log.h')
    sp.run(['aarch64-linux-gnu-gcc', '-static', '-Os', '-ffunction-sections', '-fdata-sections',
            '-Wl,--gc-sections', '-s', '-Wall', '-Wextra', '-Werror', HERE/'rc0.c', '-o', c/'ramfs/rc0'],
           check=True, timeout=20)


def recipe(d, source):
    path = X/'build_ssh.py'
    pin = '6f80e71548b9d3a4d6dd2a5550378fa02d5138337467cb30e3cefaa1b0f6b08b'
    edits = [
        ('    code = code.replace("\'-static\',",', '    code = code.replace("linux-6.18/init/", "linux-7.2.11/init/")\n    code = code.replace("\'-static\',",'),
        ('    (c / "board.dtb").write_bytes(read(REF / "board.dtb", BOARD))', '    stage(c)'),
        ('c / "linux-6.18/init/y2q-trial-data.h"', 'c / "linux-7.2.11/init/y2q-trial-data.h"'),
        ('usb-ssh-return-h0', 'usb-ssh-rc0-h0'),
        ('d / "candidate/linux-6.18"', 'd / "candidate/linux-7.2.11"'),
    ]
    mod = local_adapter(path, pin, edits, dict(stage=stage))
    mod.BASE, mod.REF, mod.PINS, mod.BOARD = source, d/'reference', PINS, BOARD
    return mod


def ramdisk(d, archive):
    mod = local_adapter(X/'payload.py', 'eaf1b17723c764d0b063828734b754a6329e2e0866415247a8bc748c7e5edbae',
        [('    manifest = c/"initramfs.list"', '''    rows += ["dir /tmp 0755 0 0", f"file /bin/rc0 {c}/ramfs/rc0 0755 0 0"]
    manifest = c/"initramfs.list"''')], {})
    mod.ramdisk(d, archive)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exp', type=Path)
    parser.add_argument('step', choices=('setup', 'init', 'kernel', 'package'))
    parser.add_argument('--donor', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('run4', type=Path)
    args = parser.parse_args()
    d = args.exp.resolve(strict=args.step != "setup")
    if not __debug__ or d.parent != loader.PRIVATE/'analysis' or not d.name.startswith('s20plus-y2q-7-rc0-ssh-'):
        parser.error('select a new private RC0 SSH analysis directory with checks enabled')
    os.environ['TMPDIR'] = str(d/'tmp')
    read(X/'service.h', '1851240ac4cc6a0fa6c497f8f8fd6b6ca9756a27a11eaf732fb75b0df55d235b')
    if args.step == 'setup':
        if not args.donor or not args.previous or d.exists():
            parser.error('setup requires B, the prior ID directory and a fresh destination')
        setup(d, args.donor.resolve(strict=True), args.previous.resolve(strict=True))
        return
    mod = recipe(d, args.run4.resolve(strict=True))
    if args.step == 'init':
        if (d/'candidate/initrd.gz').exists():
            parser.error('use a fresh prepared directory')
        mod.init(d)
        ramdisk(d, mod.archive)
    else:
        getattr(mod, args.step)(d)


if __name__ == '__main__':
    main()
