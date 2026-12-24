"""Redacted banner replay on measured CT3 fields; synthetic clock boundaries."""
from contextlib import redirect_stdout
from datetime import datetime,timezone
from io import StringIO
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from unittest.mock import patch

here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here/'shared'),str(here.parent/'base_v1'),str(here.parent/'server')]
import banner
import subprocess as sp
from overlay import read

p=Path(sys.argv[1])
rows=dict(read(sp.check_output(['zstd','-dc',p/'candidate/initrd.gz'])))
assert rows['seed/banner.py'][0]==(here/'shared/banner.py').read_bytes()
samples=Path(sys.argv[2])/'s20-ssh-20261224-150940/samples.log'
hits=0
for line in samples.read_text(errors='ignore').splitlines():
    names=dict(re.findall(r'\b(soc256|uv|charging_enabled|now_s)=([0-9]+)',line))
    readings=[int(x) for x in re.findall(r'y2q-tsens\d+-\d+ mC=(-?\d+)',line)]
    if not readings or len(names)!=4:
        continue
    feed='storage=RAM deadline_s=552 sample_s={now_s} soc256={soc256} uv={uv} '.format(**names)
    feed+='peak_mc='+str(max(readings))+' charging='+('off' if names['charging_enabled']=='0' else 'on')
    with patch.object(time,'clock_gettime',return_value=int(names['now_s'])),patch.object(Path,'read_text',return_value='header'):
        text=banner.render(feed)
        assert f"{int(names['soc256'])/256:.2f}%" in text and f'{max(readings)/1000:.1f} C' in text
        assert 'storage RAM' in text and 'charging off' in text
    hits+=1
assert hits
print('CT3 measured status lines replayed',hits)

script=rows['seed/observe.py'][0].decode()
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    for key in ('/var/lib/hdlogs/data/logs/ingest','/etc/lab-peer','/baseline'):
        script=script.replace(repr(key),repr(str(folder/Path(key).name)))
    (folder/'ingest').mkdir()
    (folder/'lab-peer').write_text('peer')
    for delta in (-1800,-1700,0,-10000,10000,-10001,10001):
        ts=1798110000.625
        when=datetime.fromtimestamp(ts+delta/1000,timezone.utc)
        row=dict(timestamp=when.isoformat(),user_agent='ct3-before-'+str(int(ts*1_000_000_000)),
                 client_ip='peer',path='/',status_code=200)
        (folder/'ingest/requests-demo.active.jsonl').write_text(json.dumps(row)+'\n')
        with patch.object(sys,'argv',['observe','before']),redirect_stdout(StringIO()) as output:
            try:
                exec(compile(script,'observe','exec'),{})
            except SystemExit as e:
                assert e.code==int(abs(delta)>10000)
                assert f'delta_ms={delta}' in output.getvalue()
            else:
                raise AssertionError('missing result')
print('reported CT3 lag endpoints and synthetic +/- 10 s and one ms outside accepted as specified')
