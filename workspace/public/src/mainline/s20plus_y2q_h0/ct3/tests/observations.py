"""Exercise the installed record verifier without transferring old peer identities."""
from contextlib import redirect_stdout
from datetime import datetime,timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import ipaddress
import json
import sys
import tarfile
import tempfile
import time

source=Path(__file__).resolve().parents[1]/'observe.py'
# Old deployment JSONL is private. Only count de-duplicated requests, never
# copy an identifier into a fixture or print a real record.
for deployment in ('server1','server2','server3','server4','server5'):
    seen=set()
    for archive in sorted((Path(sys.argv[1])/deployment).glob('export-*.tar')):
        with tarfile.open(archive,mode='r:') as tar:
            for entry in tar:
                if not entry.name.endswith('.jsonl'):
                    continue
                assert entry.isfile() and entry.size<=8<<20
                for line in tar.extractfile(entry):
                    row=json.loads(line)
                    if row.get('method')!='GET' or row.get('path')!='/':
                        continue
                    addr=ipaddress.ip_address(row['client_ip'])
                    dt=datetime.fromisoformat(row['timestamp'])
                    if addr.version==4 and addr.is_private and dt.utcoffset().total_seconds()==0 and row['status_code']==200:
                        seen.add(dt)
    print(deployment,'private root requests with UTC and HTTP success',len(seen))

script=source.read_text()
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    for name in ('/var/lib/hdlogs/data/logs/ingest','/etc/lab-peer','/baseline'):
        script=script.replace(repr(name),repr(str(work/Path(name).name)))
    (work/'ingest').mkdir()
    peer=str(ipaddress.IPv4Address(1))
    (work/'lab-peer').write_text(peer)
    rows=work/'ingest/requests-test.active.jsonl'
    def record(delta=0,addr=peer,tag='before-1798110000'):
        stamp=datetime.fromtimestamp(1798110000+delta,timezone.utc).isoformat()
        return json.dumps(dict(timestamp=stamp,user_agent='ct3-'+tag,client_ip=addr,path='/',status_code=200))+'\n'
    def test(mode,reason=None):
        output=StringIO()
        with patch.object(sys,'argv',['observe',mode]),patch.object(time,'sleep',lambda _:None),redirect_stdout(output):
            try:
                exec(compile(script,str(source),'exec'),{})
            except SystemExit as exc:
                assert exc.code==int(reason is not None)
            else:
                assert reason is None
        if reason:
            assert 'check='+reason+' value=' in output.getvalue() and 'limit=' in output.getvalue()
    for delta in (-10,0,10,-11,11):
        rows.write_text(record(delta))
        test('before','time_delta_ms' if abs(delta)>10 else None)
    rows.write_text(record(addr=str(ipaddress.IPv4Address(2))))
    test('before','client_ip')
    rows.write_text(record()[:-1])
    test('before','record_before')
    rows.write_text(record())
    test('before')
    test('retained')
    rows.write_text(record(1))
    test('retained','before_line')
    rows.write_text(''.join(record(tag='load-'+str(i)) for i in range(1,201)))
    test('load')
    with rows.open('a') as out:
        out.write(record(tag='load-9'))
    test('load','load_id')
    rows.write_text('')
    test('load','load_records')
print('UTC edges, wrong source, partial or changed line, duplicate and missing load records passed')
