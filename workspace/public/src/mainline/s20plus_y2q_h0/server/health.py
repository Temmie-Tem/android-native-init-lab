"""server5 record format. Read published caches only. No heartbeat or hardware control."""
from pathlib import Path
import os
import re
import time

SYS = Path('/sys/kernel')
NET = Path('/sys/class/net/wlan0/statistics')
ZONES = list(Path('/sys/class/thermal').glob('thermal_zone*/temp'))
HISTORY = Path('/server5-health')


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ''


def number(value):
    return int(value) if value.lstrip('-').isdigit() else -1


def sample(end):
    text = read(SYS/'y2q_status')
    panel = read(SYS/'y2q_panel')
    data = dict(re.findall(r'(\w+)=(-?\d+)\b', text+' '+panel))
    votes = dict(re.findall(r'(\w+) request_kBps=(\d+)',text))
    mem = dict(re.findall(r'(\w+):\s+(\d+)',read('/proc/meminfo')))
    lease = read('/run/lease.active').split()
    up = int(time.clock_gettime(time.CLOCK_BOOTTIME))
    return dict(uptime_s=up, remaining_s=max(0,end-up),
                cpu_max_mc=max((number(read(z)) for z in ZONES),default=-1),
                battery_mc=int(data.get('battery_mC',-1)) if data.get('adc_valid')=='1' else -1,
                rx=number(read(NET/'rx_bytes')), tx=number(read(NET/'tx_bytes')),
                renew=int(lease[-1])-1 if lease else 0,
                reconnects=number(read('/run/reconnects') or '0'),
                drops=number(read(NET/'rx_dropped')), soc=int(data.get('soc256',-1))//256,
                free_kib=int(mem.get('MemFree',-1)), available_kib=int(mem.get('MemAvailable',-1)),
                llcc_peak=int(votes.get('llcc',-1)), ddr_peak=int(votes.get('ddr',-1)),
                cooling=int(data.get('cooling_level',-1)), uv=int(data.get('uv',-1)),
                admitted=int(data.get('admitted',-1)), confirmed=int(data.get('confirmed',-1)),
                ua=int(data.get('ua',-1)), input_ua=int(data.get('input_uA',-1)))


def run():
    end = int(read('/duration'))
    rows, peaks = [], {}
    previous = None
    with HISTORY.open('r+b') as out:
        out.truncate(0)
        while True:
            start = time.monotonic()
            rec = sample(end)
            rec['probe_max_ms'] = int(1000*(time.monotonic()-start))
            for name in ('cpu_max_mc','battery_mc','probe_max_ms','cooling'):
                peaks[name] = max(peaks.get(name,rec[name]), rec[name])
            minute = rec['uptime_s']//60
            if minute != previous:
                rec.update(peaks)
                peaks.clear()
                rows.append(rec['available_kib'])
                rec['growth_warn'] = int(len(rows)>30 and rows[-31]-rows[-1] > 131072)
                line = 'S5 minute='+str(minute)+''.join(f' {k}={v}' for k,v in rec.items())
                assert len(line)<=447
                os.pwrite(out.fileno(),line.ljust(447).encode()+b'\n',(minute%361)*448)
                previous = minute
            time.sleep(max(0.1,2-(time.monotonic()-start)))


if __name__=='__main__':
    run()
