"""Extract only decoded status bytes from fixed historical FYG8 logs.

Never combine separate readings into a purported physical observation.
Duplicates inside an original capture remain separate occurrences.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

# Closed P303 and P319 captures. Only the raw .bin copy, never its .txt mirror.
sets = {
    's22plus-fyg8-p303-stock-log-d0': (
        '2a6b64c72e362b1b76c157e523333cd9de2e46e4a4fcd9673edc9f288cc7d241',
        '62536d76e7d372e744fcf3035b2f2a00b4da297d89967b9b15ce627177ae5460',
        '0fcf6465457964d60092f8bbd430b375efa7cdd2c1f4862e8e157e9109d5a20c'),
    's22plus-fyg8-p319-usbc-log-harvest': (
        '73aa1dab87ab6702f84c6a9b36ba79b1051bc083fd0e1a1c8c1704faf2aa22f1',
        '464f29cc58189bed096278a109c91c3d175dc2775bbfa847f174920386b64b9d',
        'c5be29b5b57be4881bb7c6a2c272a660c33316c7190b0d781292d0067a1d290e',
        '09f899523882510e8a28319e0169f690fe50f41f29686a4b4cfa16c422d9555b',
        'a98b6bdc2a8065fd8855bd43dacc7fa6dcc3b7f16a8bc1db7ce9e90e0be73ec6',
        '591d8c4b38d6103661574a78e95a2a5ef5d794c0338d9fa5491bd56c4c82f841')
}


def extract(runs: Path, out: Path):
    charge, port = [], []
    for folder, digests in sets.items():
        found = {}
        for p in (runs/folder).rglob('*.bin'):
            if p.is_symlink() or p.stat().st_size > 4 << 20:
                continue
            data = p.read_bytes()
            digest = sha256(data).hexdigest()
            if digest in digests:
                found[digest] = data
        if len(found) != len(digests):
            raise ValueError(f'check=stock_files measured={len(found)} limit={len(digests)}')
        for digest in digests:
            bc = None
            for line in found[digest].splitlines():
                if b'[0xb7]' in line:
                    regs = dict(re.findall(rb'\[0x(b2|b3|b4|b7|bd|c3)\]0x([0-9a-f]{2})',line))
                    charge.append(tuple(int(regs[k],16) for k in b'b2 b3 b4 b7 bd c3'.split()))
                m = re.search(rb'\bBC:0x([0-9a-f]{2})',line)
                if m:
                    bc = int(m[1],16)
                m = re.search(rb'CC_STATUS0:0x(\w+), CC_STATUS1:0x(\w+), '
                              rb'PD_STATUS0:0x(\w+), PD_STATUS1:0x(\w+)',line)
                if m and bc is not None:
                    port.append((bc, *(int(v,16) for v in m.groups())))
                    bc = None
    for name,rows in [('charge',charge),('port',port)]:
        if not rows or any(v>255 for row in rows for v in row):
            raise ValueError(f'check={name}_bytes measured=invalid limit=0..255')
        (out/f'{name}.inc').write_text(''.join('{'+','.join(map(str,row))+'},\n' for row in rows))
    print('stock charger',len(charge),'CNFG00',dict(Counter(r[3] for r in charge)))
    print('stock port',len(port),'BC/CC/PD',dict(Counter(port)))
