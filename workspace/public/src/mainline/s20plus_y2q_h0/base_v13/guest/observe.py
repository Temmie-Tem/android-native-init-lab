"""In the guest only. Never echo a record, raw peer, timestamp or request."""
from datetime import datetime
from pathlib import Path
import hashlib
import json
import re
import sys
import time

ingest=Path('/var/lib/hdlogs/data/logs/ingest')
pc=Path('/etc/lab-peer').read_text().strip()
saved=Path('/baseline')
mode=sys.argv[1]


def fail(name,value,limit):
    print('check=%s value=%s limit=%s'%(name,value,limit))
    raise SystemExit(1)


def records():
    for path in ingest.glob('requests-*.jsonl'):
        for line in path.read_bytes().splitlines(keepends=True):
            if line.endswith(b'\n'):
                yield hashlib.sha256(line).hexdigest(),json.loads(line)


def check(row):
    if row.get('client_ip')!=pc:
        fail('client_ip','other' if row.get('client_ip') else 'absent','bound_peer')
    if row.get('path')!='/':
        fail('path','other','root')


if mode=='retained':
    if not saved.is_file():
        fail('baseline','missing','saved')
    if not any(d==saved.read_text() for d,r in records()):
        fail('before_line','missing','byte_identical')
elif mode=='load':
    seen=set()
    limited=0
    for digest,row in records():
        m=re.fullmatch('ct3-load-([0-9]+)',row.get('user_agent',''))
        if m:
            check(row)
            i=int(m[1])
            if i in seen or not 1<=i<=200:
                fail('load_id',i,'unique_1..200')
            seen.add(i)
            limited+=row['status_code']==429
    print('load_records=%d limited=%d'%(len(seen),limited))
    if len(seen)!=200:
        fail('load_records',len(seen),200)
else:
    assert mode in ('before','after','rejoin')
    for attempt in range(21):
        for digest,row in records():
            marker=re.fullmatch('ct3-'+mode+'-([0-9]{19})',row.get('user_agent',''))
            if not marker:
                continue
            check(row)
            stamp=datetime.fromisoformat(row['timestamp'])
            if stamp.utcoffset() is None or stamp.utcoffset().total_seconds()!=0:
                fail('utc_offset','nonzero_or_absent',0)
            delta=round((stamp.timestamp()-int(marker[1])/1_000_000_000)*1000)
            print('peer=matched delta_ms=%d'%delta)
            if abs(delta)>10000:
                fail('time_delta_ms',delta,'-10000..10000')
            if mode=='before':
                saved.write_text(digest)
            raise SystemExit(0)
        time.sleep(1)
    fail('record_'+mode,0,1)
