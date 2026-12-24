"""Single read of a fixed RAM ring. Reduce minute peaks and cumulative counters."""
from pathlib import Path
import sys


def rows(raw):
    data=[]
    for line in raw.splitlines():
        if line.startswith(b'S5 ') and len(line)==447:
            data.append({k:int(v) for k,v in (item.split('=') for item in line.decode().split()[1:])})
    return sorted(data,key=lambda row:row['minute'])


def hourly(data):
    for hour in range(1,(data[-1]['minute']+59)//60+1):
        batch=[r for r in data if (hour-1)*60<r['minute']<=hour*60]
        if batch:
            end=batch[-1]
            yield dict(hour=hour,minutes=len(batch),
                       **{k:max(r[k] for r in batch) for k in ('probe_max_ms','cpu_max_mc','battery_mc',
                           'llcc_peak','ddr_peak','growth_warn')},
                       **{k:end[k] for k in ('rx','tx','renew','reconnects','drops','soc','free_kib','available_kib')})


if __name__=='__main__':
    data=rows(Path('/server5-health').read_bytes())
    if not data:
        print('Waiting for first sample')
    elif sys.argv[1:]==['welcome']:
        r=data[-1]
        print('S20+ | up {uptime_s}s | CPU {cpu_max_mc} mC | battery {soc}% | remaining ~{remaining_s}s'.format(**r))
        print('Memory votes (kB/s)  LLCC {llcc_peak}  DDR {ddr_peak}  |  s20-health hourly'.format(**r))
    else:
        for r in hourly(data) if sys.argv[1:]==['hourly'] else data:
            print(' '.join(f'{k}={v}' for k,v in r.items()))
