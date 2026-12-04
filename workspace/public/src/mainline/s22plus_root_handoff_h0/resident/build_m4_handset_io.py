"""Compile the FYG8 RAM adapter from the exact retained NCM and partition readers."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUTPUTS = ROOT/'workspace/private/outputs'


def checked_text(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'changed input: {path.name}')
    return data.decode()


def prepare(out, server_cert, *, readback=None):
    """The OTG serial identifies this candidate; client/host enrollment validates its TLS pair."""
    out = out.resolve()
    if not out.is_relative_to(OUTPUTS.resolve()):
        raise ValueError('private output required')
    out.mkdir(mode=0o700)
    donor = OUTPUTS/'s22plus-file-calibration-h0-20261205-1/control/handset'
    board = checked_text(donor/'board.inc','cc3b74217f659c9e30890d2913584bb0c1c8c973e036655a770ea7a4d4550ff0')
    peer = checked_text(donor/'runtime.c','7a8d1c8283bf41c437facb00990e2f4bda203e8b0dd47b4c77612b79fc234f47')
    media = checked_text(HERE.parent/'media.c.inc','8aacd50fef0d3e2de1034388eaa902f5d5412096520c331f658a48bab37035d1')
    serial = 'g0q-m4-'+hashlib.sha256(server_cert.read_bytes()).hexdigest()[:12]
    board, count = re.subn(r'canary_serial\[\]="[^"]+"', 'canary_serial[]="'+serial+'"', board)
    if count != 1:
        raise ValueError('candidate USB serial binding')
    (out/'board.inc').write_text(board)
    (out/'m4_donor_peer.inc').write_text(peer[peer.index('static int accept_peer('):peer.index('static int gate(')])
    (out/'m4_partition.inc').write_text(media[:media.index('static int physical_mount_root(')])
    flags = []
    if readback is not None:
        (out/'m4_readback_binding.h').write_text(readback.header())
        flags.append('-DM4_READBACK_ONLY')
    obj = out/'m4_handset_io.o'
    subprocess.run(['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-Wall','-Werror','-Wno-unused-function',
                    '-Wno-unused-const-variable',*flags,'-I',out,'-c',HERE/'m4_handset_io.c','-o',obj],check=True)
    info = subprocess.check_output(['file',obj],text=True).strip()
    if 'ARM aarch64' not in info or 'relocatable' not in info:
        raise ValueError('ARM64 object required')
    inputs = [server_cert,HERE/'m4_handset_io.c',HERE/'m4_handset_io.h',out/'board.inc',out/'m4_donor_peer.inc',
              out/'m4_partition.inc',obj]
    if readback is not None:
        inputs.append(out/'m4_readback_binding.h')
    result = dict(status='BUILT_H0_M4_HANDSET_ADAPTER', file=info,
                  hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs})
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('server_cert',type=Path)
    args=parser.parse_args()
    prepare(args.output,args.server_cert)
