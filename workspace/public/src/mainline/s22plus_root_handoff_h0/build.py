"""Build the ARM64 handoff components into a new private host-test directory."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess

import exec_seal
import root_table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]


def build(output, *, model, network=False, base_v1=False, smp=False):
    output = output.resolve()
    private = ROOT / ('workspace/private/smp-out' if smp else
                      'workspace/private/base1-out' if base_v1 else 'workspace/private/outputs')
    if not output.is_relative_to(private):
        raise ValueError('generated seals contain private paths')
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    marker = hashlib.sha256(bytes(64)).hexdigest() if model else None
    (output / 'installed-tree.h').write_text(root_table.render(root_table.build(ROOT, vm_marker=marker)))
    (output / 'installed-elf-seal.h').write_text(exec_seal.render(ROOT, ssh=network))
    for source in ('root_admission', 'exec_view', 'pid1_transition', 'witness', 'coordinator'):
        exe = output / source
        subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-static', '-s',
                        '-Werror=implicit-function-declaration', *(['-DG0Q_INSTALLED_NETWORK'] if network else []), '-I', output, HERE / (source + '.c'),
                        '-o', exe], check=True)
        info = subprocess.check_output(['file', exe], text=True)
        if 'ARM aarch64' not in info or 'statically linked' not in info:
            raise ValueError(info)
        print(info.strip())


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output', type=Path)
    cli.add_argument('--model', action='store_true', help='select the synthetic VM marker')
    args = cli.parse_args()
    os.umask(0o077)
    build(args.output, model=args.model)
