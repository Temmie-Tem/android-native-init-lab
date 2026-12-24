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


def live_memory(proc=Path('/proc'), journal=Path('/run/log/journal')):
    """One unprivileged snapshot at pull time. No names or command lines."""
    import os
    def fields(path):
        try:
            lines=path.read_bytes().splitlines()
        except OSError:
            return {}
        out={}
        for line in lines:
            name,_,value=line.partition(b':')
            words=value.split()
            if len(words)==2 and words[1]==b'kB' and words[0].isdigit():
                out[name]=int(words[0])
        return out

    try:
        stamp=int((proc/'uptime').read_bytes().split(b'.',1)[0])
    except (OSError,ValueError):
        stamp=-1
    mem=fields(proc/'meminfo')
    data=dict(live_uptime_s=stamp)
    for key,name in [('MemAvailable','live_available'),('MemFree','live_free'),('Slab','live_slab'),
                     ('SReclaimable','sreclaimable'),('SUnreclaim','sunreclaim'),('Shmem','shmem'),
                     ('Cached','cached'),('Active(file)','active_file'),('Inactive(file)','inactive_file'),
                     ('AnonPages','anon')]:
        data[name+'_kib']=mem.get(key.encode(),-1)

    # st_blocks counts allocated 512-byte units, including archived files.
    try:
        data['journal_kib']=sum(f.stat().st_blocks for d in journal.iterdir() if d.is_dir()
                                for f in d.iterdir() if f.name.endswith(('.journal','.journal~')))//2
    except OSError:
        data['journal_kib']=-1
    top,pid,visible,reader=-1,-1,0,-1
    try:
        for p in proc.iterdir():
            if not p.name.isdecimal():
                continue
            rss=fields(p/'status').get(b'VmRSS')
            if rss is None:
                continue
            if int(p.name)==os.getpid():
                reader=rss
                continue
            visible+=1
            if rss>top:
                top,pid=rss,int(p.name)
    except OSError:
        visible=top=pid=-1
    data.update(top_pid=pid,top_rss_kib=top,visible_rss=visible,reader_rss_kib=reader)
    return data


if __name__=='__main__':
    data=rows(Path('/server5-health').read_bytes())
    if not data:
        print('Waiting for first sample')
    elif sys.argv[1:]==['welcome']:
        r=data[-1]
        print('S22+ | up {uptime_s}s | CPU {cpu_max_mc} mC | battery {soc}% | remaining ~{remaining_s}s'.format(**r))
        status=Path('/sys/devices/server3/status')
        samples=[line.split('MiB_s=')[1].split()[0] for line in status.read_text().splitlines()
                 if line.startswith('S4_MEM ') and 'MiB_s=' in line] if status.exists() else []
        if samples:
            print('Last boot memory sample',samples[-1],'MiB/s')
        print('Memory votes (kB/s)  LLCC {llcc_peak}  DDR {ddr_peak}  |  s22-health hourly'.format(**r))
    else:
        # The binary ring and historical rows keep their original epoch.
        if sys.argv[1:] in ([], ['memory']):
            data[-1].update(live_memory())
            if sys.argv[1:]:
                data=data[-1:]
        for r in hourly(data) if sys.argv[1:]==['hourly'] else data:
            print(' '.join(f'{k}={v}' for k,v in r.items()))
