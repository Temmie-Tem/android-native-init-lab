"""Reproduce both PID 1 executables from one source, changing only identity headers."""
import json
import subprocess as sp
from tempfile import TemporaryDirectory
from pathlib import Path


def compare(base,old,d,prev,rows):
    opcodes=[]
    with TemporaryDirectory(dir=d/'tmp') as work:
        x=Path(work)
        for delivery,snapshot in [(old,prev),(d,rows)]:
            link=dict(line.split('=',1) for line in (delivery/'link.env').read_text().splitlines())
            (x/'link.h').write_text(''.join(f'#define {k} "{v}"\n' for k,v in link.items()))
            nonce=json.loads((delivery/'packaged/pair.json').read_text())['nonce']
            (x/'build-id.h').write_text(f'#define Y2Q_BUILD_ID "{nonce}"\n')
            sp.run(['aarch64-linux-gnu-gcc','-Os','-static','-s','-ffunction-sections','-fdata-sections',
                    '-Wl,--gc-sections','-Wall','-Wextra','-Werror','-I',x,base/'userspace/init.c','-o',x/'init'],check=True)
            assert (x/'init').read_bytes()==snapshot['init'][0]
            assert 'ARM aarch64' in sp.check_output(['file',x/'init'],text=True)
            disasm=sp.check_output(['aarch64-linux-gnu-objdump','-d',x/'init'],text=True)
            opcodes.append([line.split('\t')[2] for line in disasm.splitlines() if line.count('\t')>=2])
    assert opcodes[0] and opcodes[0]==opcodes[1]
    print('CT2 and CT3 init reproduced byte for byte with their respective headers, same instruction mnemonics')
