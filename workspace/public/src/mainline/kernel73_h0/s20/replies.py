"""Re-feed the recorded GOOD headers without inventing a mobile disk payload."""
from pathlib import Path
import os
import re
import subprocess as sp
import tempfile

base = Path(os.environ['B'])/'ufs12'
logs = Path('/tmp/claude-1000/s/771088834033/scratchpad/runs')
test = base/'reply_test.py'
ns = dict(__file__=str(test))
exec(compile(test.read_text().rsplit('\nmain()',1)[0],str(test),'exec'),ns)
donor = Path(os.environ['U'])/'linux-board/init/reply.inc'
if donor.read_bytes() != (base/'reply.inc').read_bytes():
    raise ValueError('check=reply_source value=changed limit=identical')
client, = logs.glob('61-s20*client.log')
inputs = []
for line in client.read_text(errors='replace').splitlines():
    if 'reply=' not in line or ' hpb=1 ' not in line:
        continue
    vals = dict(re.findall(r'(\w+)=([0-9a-f]+)',line))
    prefix = bytes.fromhex(vals['raw'])
    n = int(vals['n'])
    # Unrecorded region numbers are ignored by hpb_note. Check both fills.
    for fill in (0,255):
        body = prefix+bytes([fill])*(n-2-len(prefix))
        packet = ns['reply'](n,status=int(vals['status'],16),resp=int(vals['rsp'],16),
                             sense=body,d9=int(vals['d9'],16))
        inputs.append((packet,4096))
    print('GOOD','sense_bytes',n-2,'recorded',len(prefix),'active',prefix[4],'inactive',prefix[5])
if not inputs:
    raise ValueError('check=recorded_hpb value=0 limit=>0')
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    src = root/'h.c'
    src.write_text(ns['HARNESS'])
    sp.run(['cc','-O1','-Wall','-Werror','-I',base,src,'-o',root/'reply'],check=True)
    rows = ns['run'](root/'reply',[],inputs)
    if len(rows)!=len(inputs):
        raise ValueError(f'check=outputs value={len(rows)} limit={len(inputs)}')
    for row in rows:
        if row[:2]!=['0','1']:
            raise ValueError(f'check=GOOD_HPB_rc_flag value={row[:2]} limit=0,1')
    print(len(rows),'accepted including both opaque-tail fills')
