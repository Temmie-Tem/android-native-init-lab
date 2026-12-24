"""Replay only specified closed FYG8 records and synthetic negative cases."""
from pathlib import Path
from hashlib import sha256
import json
from witness import check
import os
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
sys.path.insert(0,str(ROOT/'tests'))
import s22plus_detached_vm as fixtures


def run(paths,arm=False):
    os.umask(0o077)
    records=list(fixtures.observations(paths))
    print('ranges',[(min(col),max(col)) for col in zip(*records)])
    for path in paths:
        finish=json.loads((path/'station/shutdown.json').read_bytes())
        intent=json.loads((path/'restore/intent.json').read_bytes())
        blob=bytes.fromhex(finish['raw'])
        end=int.from_bytes(blob[64:72],'big')
        ping=int.from_bytes(blob[76:84],'big')
        delay=(intent['boottime_ns']-finish['at'])/1e9
        print('historical last feed age ms',end-ping,'Download gap s',round(delay,3))
        check(0<=end-ping<15000,'feed_age_ms',end-ping,'[0,15000)')
        check(0<delay<12,'download_s',delay,'(0,12)')
        folder=path/'station'
        events=(json.loads(f.read_bytes()) for f in folder.glob('soak-*.json'))
        pin,=[t['trace'] for t in events if 'trace' in t]
        trace=Path(pin['path'])
        check(trace.parent==folder,'local_trace',0,1)
        data=trace.read_bytes()
        check(sha256(data).hexdigest()==pin['sha256'],'trace_digest',0,1)
        first,=[json.loads(l)['ns'] for l in data.splitlines() if 'epoch' in json.loads(l)]
        rows={q['seq']:q for f in folder.glob('usb-tail-*.json')
              for q in json.loads(f.read_bytes())['rows']}
        epoch=rows[1]['boot']-rows[1]['elapsed']
        check(60000<=epoch<105000,'promotion_ms',epoch,'[60000,105000)')
        late=[r['elapsed']-30000*(i-1) for i,r in rows.items()]
        for ms in late:
            check(0<=ms<5000,'sample_late_ms',ms,'[0,5000)')
        skew=abs(finish['at']-first-(end-epoch)*10**6)
        check(skew<12*10**9,'host_guest_skew_ns_lt',skew,12*10**9)
        print('epoch ms',epoch,'late ms',min(late),max(late),'clock difference ms',skew/10**6)
    work=ROOT/'workspace/private/scratch/air60'
    with TemporaryDirectory(dir=work) as d:
        p=Path(d)
        rows=p/'rows'
        rows.write_text(''.join(' '.join(map(str,r))+'\n' for r in records))
        for source in [HERE/'test_air.c',ROOT/'tests/s22plus_detached_model.c']:
            test=p/source.stem
            cc=['aarch64-linux-gnu-gcc','-static'] if arm else ['gcc']
            sp.run(cc+['-std=c11','-Wall','-Wextra','-Werror','-O2','-I',work/'capped/board-final',
                       '-I',fixtures.SRC,source,fixtures.SRC/'model.c','-o',test],check=True)
            sp.run(['file',test],check=True)
            with rows.open() as f:
                sp.run((['qemu-aarch64'] if arm else [])+[test,rows],stdin=f,check=True,timeout=45)


if __name__=='__main__':
    run([Path(s) for s in sys.argv[2:]],sys.argv[1]=='arm')
