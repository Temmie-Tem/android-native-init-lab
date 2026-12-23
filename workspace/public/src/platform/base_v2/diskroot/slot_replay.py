"""Offline replay only. Never infer private gate inputs from coarse health samples."""
import json
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile
from s1 import HERE,PRIVATE,require
import s22plus_early_station_v1 as peer
import s22plus_soak12h_owner_v1 as o
from s22plus_native_records_v3 import read,verify
import bv21
import read_pair


def samples(run):
    station=run/'station'
    owner=read(station/'consumed.json')['owner']
    v=read(verify(read(run/'task.json')['station']))
    trace=peer.decode(station,v,owner)
    _,_,key=o.permitted(trace,v,owner)
    events=[json.loads(line) for line in verify(read(station/'soak-end.json')['trace'],
                                               maximum=o.TRACE_MAX).read_bytes().splitlines()]
    replay=o.classify.Replay(events,1,permit_seconds=o.Observer.permit_seconds,key=key)
    replay.protocol=bv21.Service
    replay.assess(v['duration'])
    bv21.validate(replay.ring.rows)
    return replay.ring.rows


def main(writer,cold):
    print(read_pair.decode([writer,cold]))
    data=samples(writer)
    if (cold/'station/soak-end.json').is_file(): data+=samples(cold)
    for k in ['available','battery','cpu','soc','voltage_uv']:
        print(k,min(x[k] for x in data),max(x[k] for x in data))
    print('max gauge age',max(x['boot']-x['gauge_ms'] for x in data))
    feed=''.join(' '.join(str(row[k]) for k in ('boot','gauge_ms','battery','cpu','soc'))+'\n' for row in data)
    g=PRIVATE/'diskroot4'
    board=g/'s3/board-final'
    require((board/'battery.inc').read_bytes()==
            (PRIVATE.parents[1].parent/'android-native-init-lab-honey/workspace/private/scratch/server5/capped/board-final/battery.inc').read_bytes(),
            'gauge changed')
    out=Path(tempfile.mkdtemp(dir=g/'checks'))
    for profile,flags in [('s3',[]),('s4',['-DSLOT_SERVICE'])]:
        for compiler in ['cc','aarch64-linux-gnu-gcc']:
            exe=out/(profile+'-'+compiler)
            sp.run([compiler,'-Wall','-Werror','-Wno-unused-function','-O2','-I',board,
                    *flags,HERE/'slots/replay.c','-o',exe],check=True)
            sp.run(['file',exe],check=True)
            if compiler=='cc': sp.run([exe],text=True,input=feed,check=True)


if __name__=='__main__':
    os.umask(0o077)
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
