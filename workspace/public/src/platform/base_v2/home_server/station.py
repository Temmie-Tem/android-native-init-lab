"""Offline use of the reviewed station and storage readers on closed runs.

Give the three closed run directories as private arguments, in order:
server5, S3, server6. Never look for a live station or read a grant.
"""
from pathlib import Path
import json
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'diskroot'))
import slot_replay as station
import slot_read


def replay(long_run, install, trial):
    result=[]
    for run in (long_run,install,trial):
        status=station.read(run/'result.json')['status']
        station.require(status=='ANDROID_CLOSED_HEALTHY',
                        f'check=closure measured={status} limit=ANDROID_CLOSED_HEALTHY')
        rows=station.samples(run)
        station.require(rows,'check=gauge measured=0 limit=nonempty')
        row={'samples':len(rows)}
        for key in ('soc','battery','cpu'):
            row[key]=[min(r[key] for r in rows),max(r[key] for r in rows)]
        result.append(row)
    for item,row in [(result[1],slot_read.decode(install)),
                     (result[2],slot_read.decode(trial,'server6-short',install))]:
        for key in ('errno','check','blocks','flushes','pending','denied','failed'):
            if key in row:item[key]=row[key]
    console,=(trial/'acm').glob('printk-*.log')
    stops=re.findall(r'cpu_mc value=(\d+) limit=(\d+)',console.read_text(errors='replace'))
    result[-1]['cpu_stops']=[list(map(int,v)) for v in stops]
    return result


if __name__=='__main__':
    print(json.dumps(replay(*(Path(p).resolve(strict=True) for p in sys.argv[1:])),sort_keys=True))
