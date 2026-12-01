"""Exercise the two-record host intake against captured census bytes with fresh H0-only keys."""
import argparse
from dataclasses import replace
import errno
import hashlib
from pathlib import Path
import secrets
import socket
import struct
import sys

from host_intake import BootWitness, capture_pair, derive, wire
from build import ROOT
sys.path.insert(0,str(ROOT/'workspace/public/src/scripts/revalidation'))
import s22plus_mainline_ufs_access_v1 as access
from s22plus_native_records_v3 import clock

OUTPUT = ROOT/'workspace/private/outputs'
PREDECESSOR = OUTPUT/'s22plus-root-paths-h0-20261202-2/task-1/operation-0001/io-mainline-evidence'


def exercise(folder):
    folder=folder.resolve()
    if not folder.is_relative_to(OUTPUT):
        raise ValueError('private test output required')
    folder.mkdir(mode=0o700)
    old=(PREDECESSOR/'link.stdout.bin').read_bytes()
    key, identity=secrets.token_bytes(32),secrets.token_bytes(32)
    first,late,boot=secrets.token_bytes(32),secrets.token_bytes(32),secrets.token_bytes(16)
    binding=BootWitness(first,late,boot,7000)
    witness=wire.frame(b'G030WIT1',17,key,identity,first,late,boot,7000,62000,floor_ms=60000)
    def sign(body,kind):
        return body+wire.tag(key,identity,kind,body)
    module=sign(b'G030RES1'+witness[8:136]+old[136:-32],20)
    def post(time,error,proved,dev,root,exe,flags):
        return sign(b'G0QP1R01'+witness[8:136]+struct.pack('<QIIQQQQ',time,error,proved,dev,root,exe,flags),30)
    good=post(100000,0,1,4097,2,4098,15)
    a,b=socket.socketpair()
    with a,b:
        a.sendall(module+good)
        a.shutdown(socket.SHUT_WR)
        capture_pair(b,folder,clock()+5_000_000_000,access.capture_frame)
    mod=access.bytes_for(folder,'link',wire.result_size(22))
    raw=access.bytes_for(folder,'pid1',216)
    def parse(data=raw, medium=mod, *, owner=binding):
        return derive(medium,data,witness,key,identity,owner)
    verified=parse()
    assert verified['installed_pid1'] and verified['control_nonce'] != hashlib.sha256(mod).digest()
    for t in (62000,100000,510000,539999):
        assert parse(post(t,errno.ETIMEDOUT,0,0,0,0,0))['verdict']=='NO_PROOF'
    broken_module=sign(mod[:136]+struct.pack('<III',errno.ENODEV,0,0)+bytes(4096),20)
    assert parse(post(100000,errno.ENODEV,0,0,0,0,0),broken_module)['verdict']=='NO_PROOF'
    payload_size=struct.unpack_from('<I',mod,144)[0]
    fields=mod[148:148+payload_size].split()
    # Alter a real unlisted path tag in the kernel payload while preserving counters.
    fields[116]=str(int(fields[116]) ^ 1).encode()
    changed=b' '.join(fields)+b'\n'
    other=sign(mod[:144]+struct.pack('<I',len(changed))+changed.ljust(4096,b'\0'),20)
    for attempt in [lambda:parse(medium=other),lambda:parse(post(62000,0,1,4097,2,4098,15)),
                    lambda:parse(raw[:-1]),lambda:parse(raw[:-1]+bytes([raw[-1]^1])),
                    lambda:parse(post(510000,0,1,4097,2,4098,15)),
                    lambda:parse(post(100000,0,1,4097,2,4098,7)),
                    lambda:parse(medium=broken_module),
                    lambda:parse(owner=replace(binding,boot_id=bytes(16))),
                    lambda:parse(owner=replace(binding,first=secrets.token_bytes(32)))]:
        try:
            attempt()
        except ValueError:
            continue
        raise AssertionError('invalid evidence authorized a return')
    truncated=folder/'short'
    truncated.mkdir(mode=0o700)
    a,b=socket.socketpair()
    with a,b:
        a.sendall(module+good[:29])
        a.shutdown(socket.SHUT_WR)
        try:
            capture_pair(b,truncated,clock()+5_000_000_000,access.capture_frame)
        except (ValueError,OSError,RuntimeError):
            pass
        else:
            raise AssertionError('truncated post accepted')
    assert (truncated/'pid1.stdout.bin').read_bytes()==good[:29]
    print('Host intake accepted the bound pair, kept negative results unproved and preserved the truncated frame.')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    exercise(cli.parse_args().folder)
