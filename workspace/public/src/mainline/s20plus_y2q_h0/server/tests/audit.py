"""Use the base AP/rollback and all ELF checks. Only one root DT cell may differ."""
from pathlib import Path
import hmac
import sys

folder=Path(__file__).resolve().parents[1]
tests=folder.parent/'base_v1/tests'
sys.path.insert(0,str(tests.parent))
sys.path.insert(0,str(folder))
from overlay import read
p=Path(sys.argv[1]).resolve()
cap=(p/'duration').read_text().strip()
assert cap in ('1800','21600')
code=(tests/'audit.py').read_text().split('times = dict.fromkeys')[0]
code=code.replace('assert tree(board) == tree(inputs/', '''assert get('-tu',board,'/','samsung,server-seconds')==[cap]
assert re.sub(rb'\\s+samsung,server-seconds = <[^>]*>;',b'',tree(board)) == tree(inputs/''')
code=code.replace("r.unpack(sp.check_output(['zstd','-dc'],input=rd))",
                  "dict(read(sp.check_output(['zstd','-dc'],input=rd)))")
code=code.replace("if sys.argv[2:] == ['static']:", """assert rows['duration'][0].decode().strip()==cap
assert rows['etc/ssh/operators']==(b'',0o100644,0,0,0)
secret=(d/'keys/enrollment').read_bytes()
assert rows['etc/ssh/enroll']==(hmac.digest(secret,b'S5 operator list v1\\0','sha256'),0o100400,0,0,0)
assert secret not in b''.join(v[0] for v in rows.values())
for path in ['server5_keys.py','server5_history.py','server5_pc.py']:
    assert (d/path).read_bytes()==(folder/'port'/path).read_bytes()
for name in ('health.py','server5_history.py','server5_keys.py','usr/bin/labctl','usr/bin/lease','repair.sh'):
    assert rows[name][1]&0o022==0 and rows[name][2]==0
assert 'action' not in rows and 'lab-host' not in rows
assert not any(k.startswith('opt/honeydispatch') for k in rows)
if sys.argv[2:] == ['static']:""")
exec(compile(code,str(tests/'audit.py'),'exec'))
for tree in trees:
    assert get('-tu',tree,'/','samsung,server-seconds')==[cap]
print('handoff',len(cases),'unflatten',len(passed),'seconds',cap)
