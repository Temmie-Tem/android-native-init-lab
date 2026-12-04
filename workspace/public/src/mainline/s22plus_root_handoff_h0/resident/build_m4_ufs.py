"""Build the M4 UFS component offline. Does not package, register or load a module."""
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUTPUT = ROOT/'workspace/private/outputs'
RECEIPT = 'da6fd6ac74391b4d0444ba9c039d05a13644f41a70c1cdc40b60d0b756f5ad7b'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def build():
    donor = OUTPUT/'s22plus-smp-v1-20261203/candidate/station-ufs'
    receipt = donor/'result.json'
    check(digest(receipt) == RECEIPT, 'unexpected retained SMP module receipt')
    manifest = json.loads(receipt.read_bytes())
    kbuild = OUTPUT/'s22plus-usb-backup-image-h0-20261204-1/kbuild'
    for name, expected in [('.config', 'e382dd2b8bd0dc9bca801d554ebb0c6174d0e44fd4d1e30606be18862dcabe4c'),
                           ('Module.symvers', 'eaf22fbc4ae9ea2578029ebce876e1bb714c6ed999696eb6ac9f4ac2a1ffa280')]:
        check(digest(kbuild/name) == expected, f'unexpected kbuild {name}')
    out = Path(tempfile.mkdtemp(prefix='s22plus-m4-ufs-', dir=OUTPUT))
    print(out, flush=True)
    module = out/'module'
    module.mkdir()
    for name, expected in manifest['rendered'].items():
        check(Path(name).name == name, 'unexpected donor member')
        shutil.copyfile(donor/'module'/name, module/name)
        check(digest(module/name) == expected, f'retained module input differs: {name}')
    for name in ('m4_write_window.h', 'm4_boot_media.h', 'm4_window_controller.h'):
        shutil.copyfile(HERE/name, module/name)
    for name in ('m4_ufs_gate.patch', 'm4_boot_media.patch', 'm4_window_controller.patch'):
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', HERE/name], cwd=module, check=True)
    test = out/'check-m4-window'
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', module,
                    HERE/'check_m4_window.c', '-o', test], check=True)
    subprocess.run([test], check=True)
    with (out/'build.log').open('xb') as log:
        subprocess.run(['make', '-C', (kbuild/'source').resolve(strict=True), 'O='+str(kbuild),
                        'ARCH=arm64', 'CROSS_COMPILE=aarch64-linux-gnu-', 'M='+str(module), '-j8', 'modules'],
                       check=True, stdout=log, stderr=subprocess.STDOUT)
    ko = module/'g0q_ml030.ko'
    info = subprocess.check_output(['file', ko], text=True).strip()
    check('ARM aarch64' in info and 'relocatable' in info, 'ARM64 module required')
    symbols = {line.split()[-1] for line in subprocess.check_output(['aarch64-linux-gnu-nm', ko],
                                                                   text=True).splitlines() if line.split()}
    check({'g0q_m4_open_once', 'g0q_m4_close', '__param_handoff_partition', '__param_m4_phase', '__param_m4_control'} <= symbols,
          'missing M4 hooks or partition evidence')
    check(not {'g0q_gate_write_window', 'g0q_native_write'} & symbols, 'legacy marker write path')
    result = dict(status='BUILT_H0_M4_UFS_COMPONENT', module_sha256=digest(ko), donor_receipt=RECEIPT,
                  file=info, patch_sha256=digest(HERE/'m4_ufs_gate.patch'), state_sha256=digest(HERE/'m4_write_window.h'),
                  media_patch_sha256=digest(HERE/'m4_boot_media.patch'), media_sha256=digest(HERE/'m4_boot_media.h'),
                  controller_sha256=digest(HERE/'m4_window_controller.h'),
                  controller_patch_sha256=digest(HERE/'m4_window_controller.patch'))
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    return result


if __name__ == '__main__':
    print(build()['status'])
