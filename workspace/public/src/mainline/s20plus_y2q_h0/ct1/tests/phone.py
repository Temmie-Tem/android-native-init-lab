"""Replay the unchanged production gauge predicate. Only aggregate results leave private storage."""
import ipaddress
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'base_v1/tests'))
import replay

logs=Path(sys.argv[1])
p=Path(sys.argv[2])
pc=int(re.search(r'WIFI_PC (\d+)U',(p/'candidate/peers.h').read_text())[1])
for t in ('20261223-223213','20261224-092127'):
    networks=[]
    for f in (logs/('s20-ssh-'+t)).glob('*.txt'):
        raw=f.read_text(errors='ignore')
        if 'wlan0' in raw:
            for addr,mask in re.findall(r'\b((?:\d{1,3}\.){3}\d{1,3})/(\d{1,2})\b',raw):
                networks.append((int(ipaddress.IPv4Address(addr))>>8==pc>>8,int(mask)))
    assert networks and all(ok and mask==24 for ok,mask in networks)
print('confirmed bound /24 in runs 27 and 40')
records=[]
for run,t in [(45,'110546'),(47,'115716'),(48,'122001')]:
    captures=logs/('s20-ssh-20261224-'+t)
    samples={}
    for f in [*captures.glob('hour-*.txt'),*captures.glob('samples.log')]:
        raw=f.read_text(errors='ignore')
        for row in raw.splitlines() if f.suffix=='.log' else [raw]:
            if all(x in row for x in ['off_attempt=','soc256=','confirmed=','y2q-tsens0-']):
                entry=replay.status(row)
                samples[entry[0]]=entry
    assert samples
    records+=list(samples.values())
    print(run,'samples',len(samples),'max_soc256',max(r[11] for r in samples.values()))
out=replay.replay(records)
assert all(row[0]=='ok' for row in out)
print('power accepted',len(records),'cell uV',min(r[12]*625//8 for r in records),
      max(r[12]*625//8 for r in records),'peak mC',max(r[4] for r in records))
