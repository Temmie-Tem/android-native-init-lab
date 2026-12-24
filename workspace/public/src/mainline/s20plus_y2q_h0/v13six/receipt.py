"""Produce the usual v1.3 receipt on the six-hour checks and the closed soak."""
from pathlib import Path
import json
import sys
import hashlib

work=Path(sys.argv[1]).resolve()
file=Path(__file__).resolve().parents[1]/'base_v13/tests/receipt.py'
code=file.read_text()
assert __debug__ and 'loader 417 unflatten 394 refused 23' in (work/'audit.log').read_text()
assert not (work/'power-profile').exists()
assert 'Identical v13h kernel' in (work/'host.log').read_text()
assert 'passive command only' in (work/'host.log').read_text()
data=json.loads((work/'guest-results.json').read_bytes())
assert 21600<=data['soak']['seconds']<21601
for key,v in data.items():
    log=work/('vm-'+('tls-soak' if key=='soak' else key))/'console.log'
    assert hashlib.sha256(log.read_bytes()).hexdigest()==v['log_sha256']
assert code.count("'full'")==2 and code.count('guest cases')==1
code=code.replace("'full'","'soak'").replace('guest cases','six hours')
exec(compile(code,str(file),'exec'),dict(__file__=str(file)))
