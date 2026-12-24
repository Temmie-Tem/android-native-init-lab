"""Offline S22+ battery-side power from one completed BV21 station evidence set."""
import argparse
import json
from pathlib import Path
import sys

from client import distribution


def reduce_rows(rows):
    power = [r['voltage_uv']*r['current']/1e9 for r in rows]
    t = [r['gauge_ms'] for r in rows]
    span = t[-1]-t[0] if t else 0
    energy = sum((b-a)*(p+q)/2 for a,b,p,q in zip(t,t[1:],power,power[1:]))
    return dict(samples=len(rows),elapsed_s=span/1000,net_into_cell_mW=distribution(power),
                time_weighted_mW=round(energy/span,4) if span else None,
                estimated_net_mWh=round(energy/3600000,4) if span else None,
                input_uA=None)


def closed(run):
    # Use the repository decoders and the existing station MAC, without opening a connection.
    src = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(src/'scripts/revalidation'),str(src)]
    import s22plus_early_station_v1 as peer
    import s22plus_soak12h_owner_v1 as owner
    from s22plus_native_records_v3 import read, verify
    import bv21
    station = run/'station'
    read(run/'result.json')
    record = read(run/'task.json')
    value = read(verify(record['station']))
    bound = read(station/'consumed.json')['owner']
    trace = peer.decode(station,value,bound)
    _,_,key = owner.permitted(trace,value,bound)
    end = read(station/'soak-end.json')
    events = [json.loads(row) for row in verify(end['trace'],maximum=owner.TRACE_MAX).read_bytes().splitlines()]
    replay = owner.classify.Replay(events,1,permit_seconds=owner.Observer.permit_seconds,key=key)
    replay.protocol = bv21.Service
    replay.server5 = peer.server5(value)
    replay.assess(value['duration'])
    bv21.validate(replay.ring.rows)
    return replay.ring.rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('closed_run',type=Path)
    parser.add_argument('--first',type=int,default=0,help='first service second')
    parser.add_argument('--last',type=int,default=None,help='last service second, inclusive')
    args = parser.parse_args()
    data = closed(args.closed_run)
    print(json.dumps(reduce_rows([r for r in data if r['elapsed']>=1000*args.first and
                                  (args.last is None or r['elapsed']<=1000*args.last)])))
