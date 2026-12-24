#!/usr/bin/env python3
"""Run only inside an already admitted RAM session. No discovery, login setup or heartbeat."""
import argparse
import collections
import json
import math
from pathlib import Path
import re
import threading
import statistics
import subprocess
import time

CPU = '/sys/devices/system/cpu/'
BIN = Path(__file__).resolve().parents[4]/'private/outputs/idle73/sample'


def distribution(values):
    a = sorted(values)
    if not a:
        return None
    return dict(n=len(a), mean=round(statistics.mean(a), 4), min=a[0], max=a[-1],
                **{f'p{p}': a[math.ceil(p*len(a)/100)-1] for p in (50,95,99)})


def fields(line):
    return {k:int(v) for k,v in re.findall(r'\b(\w+)=(-?\d+)\b',line)}


def sources(lines):
    # Only sum the CPU columns. The interrupt controller's hardware number follows.
    if not lines:
        return {}
    count = len(re.findall(r'\bCPU\d+\b',lines[0]))
    out = {}
    for row in lines[1:]:
        slot,sep,body = row.partition(':')
        tokens = body.split()
        if sep and count and len(tokens) >= count and all(t.isdecimal() for t in tokens[:count]):
            key = ' '.join([slot.strip(), *tokens[count:]])
            out[key] = sum(map(int,tokens[:count]))
    return out


def stats(snap):
    rates, levels = {}, {}
    for path, lines in snap.items():
        if not lines:
            continue
        name = path.split('/')[-1]
        if path in ('/proc/interrupts','/proc/softirqs'):
            rates.update({name+'/'+k:v for k,v in sources(lines).items()})
        if path == '/proc/stat':
            for line in lines:
                k,*v = line.split()
                if k in ('ctxt','intr','processes','softirq'):
                    rates[k] = int(v[0])
                if k.startswith('cpu'):
                    rates[k+'/idle_ticks'] = int(v[3])
        if path == '/proc/vmstat':
            for line in lines:
                k,v = line.split()
                if k in ('pgmajfault','pgfault','pgpgin','pgpgout','pswpin','pswpout',
                         'pgscan_kswapd','pgscan_direct','compact_stall','oom_kill'):
                    rates[k] = int(v)
        if path == '/proc/meminfo':
            for line in lines:
                k,v,*_ = line.split()
                if k.rstrip(':') in ('MemAvailable','Dirty','Writeback','Slab','SwapFree','Shmem'):
                    levels[k[:-1]+'_KiB'] = int(v)
        if path.startswith('/proc/pressure/'):
            for line in lines:
                rates['stall_us/'+name+'/'+line.split()[0]] = fields(line)['total']
        if path == '/proc/net/dev':
            for line in lines:
                nic,sep,body = line.partition(':')
                if sep and len(body.split())>=12:
                    for i,label in enumerate(['bytes','packets','errors','drops']):
                        for offset,direction in [(0,'rx'),(8,'tx')]:
                            rates[f'net/{nic.strip()}/{direction}_{label}'] = int(body.split()[i+offset])
        if path == '/proc/diskstats':
            for line in lines:
                _,_,dev,*v = line.split()
                if not re.fullmatch('sd[a-z]+|mmcblk[0-9]+|vd[a-z]+|zram[0-9]+',dev):
                    continue
                for i,label in [(0,'reads'),(2,'sectors_read'),(3,'read_ms'),(4,'writes'),
                                (6,'sectors_written'),(7,'write_ms'),(9,'busy_ms'),
                                (10,'weighted_ms'),(15,'flushes')]:
                    if i<len(v):
                        rates[f'block/{dev}/{label}'] = int(v[i])
        if path == '/proc/self/schedstat':
            levels['sampler_schedstat_ns_ns_slices'] = list(map(int,lines[0].split()))
        if path.startswith(CPU):
            key = path.removeprefix(CPU)
            if name in ('time','usage','rejected'):
                rates[key] = int(lines[0])
            else:
                levels[key] = lines[0]
        if path.startswith('/sys/class/wakeup/') and name.endswith('_count'):
            stem = path.rsplit('/',1)[0]
            label = (snap.get(stem+'/name') or ['?'])[0]
            rates[f'wakeup/{stem.split("/")[-1]} {label}/{name}'] = int(lines[0])
    return rates,levels


def measure(samples, history, start, end):
    # Hardware values are observations. Do not reject, clip or turn absence into zero.
    rows, probes, meter, votes = {}, {}, {}, []
    paths = collections.defaultdict(list)
    panels = []
    for sample in samples:
        p = fields(' '.join(sample.get('/server4-health',[])))
        if 'work_ms' in p and 'end_ms' in p and start <= p['end_ms']/1000 <= end:
            probes[p['end_ms']] = p['work_ms']
        v = fields(' '.join(sample.get('/sys/devices/server3/bandwidth',[])))
        if v:
            votes.append(v)
        status = ' '.join(sample.get('/sys/kernel/y2q_status',[]))
        g = fields(status)
        sensors = [int(v) for v in re.findall(r'y2q-tsens\d+-\d+ mC=(-?\d+)',status)]
        if sensors:
            g['peak_mC'] = max(sensors)
        panel = fields(' '.join(sample.get('/sys/kernel/y2q_panel',[])))
        if panel:
            if not panel.get('adc_valid'):
                panel.pop('battery_mC',None)  # e.g. the unstarted INT_MIN sentinel
            panels.append(panel)
        for line in sample.get('/sys/kernel/y2q_status',[]):
            if line.startswith(('ddr ', 'llcc ', 'l3 ')):
                paths[line.split()[0]].append(fields(line))
        if 'sample' in g:
            if 'time_s' in sample:
                g['time_s'] = sample['time_s']
            rows.setdefault(g['sample'],g)
    for line in history:
        r = fields(line)
        if 'minute' in r and 'uptime_s' in r and start <= r['uptime_s'] <= end:
            meter[r['minute']] = r
    valid = [r for r in rows.values() if r.get('gauge_read') and 'uv' in r and 'ua' in r]
    def series(data, names):
        return {k:distribution([r[k] for r in data if k in r]) for k in names.split()}
    # Five-minute groups use first observation of a cache ID. Flag partial
    # coverage with the span and counts, including completely missing groups.
    windows = []
    intervals = math.ceil((end-start)/300) if samples and 'time_s' in samples[0] else 0
    for i in range(intervals):
        low, high = start+300*i, min(end,start+300*(i+1))
        group = [r for r in valid if low <= r['time_s'] < high]
        mins = [r for r in meter.values() if low <= r['uptime_s'] < high]
        windows.append(dict(offset_s=i*300, span_s=round(high-low,3),
                            y2q_input_uA=distribution(r['input_uA'] for r in group if 'input_uA' in r),
                            y2q_cell_mW=distribution(round(r['uv']*r['ua']/1e9,4) for r in group),
                            g0q_current_ua=distribution(r['current_ua'] for r in mins if 'current_ua' in r)))
    return dict(history_slots_seen=len(history),probe_work_ms=distribution(probes.values()), # sampled, not per-minute peaks
                windows=windows,
                g0q_minutes=series(meter.values(),'current_ua battery_mc cpu_max_mc probe_max_ms llcc_peak ddr_peak'),
                g0q_votes=series(votes,'llcc_req llcc_peak ddr_req ddr_peak cooling peak_mC fallback'),
                y2q_votes={k:series(v,'request_kBps aggregate_kBps floor_kBps') for k,v in paths.items()},
                y2q_panel=series(panels,'battery_mC adc_valid'),
                y2q_cooling=series(rows.values(),'cooling_level peak_mC'),
                y2q_cache=series(valid,'uv ua soc256 input_uA charging_enabled'),
                y2q_samples=len(rows), y2q_valid_gauge=len(valid),
                y2q_net_into_cell_mW=distribution([round(r['uv']*r['ua']/1e9,4) for r in valid]),
                y2q_input_unknown=sum('input_uA' not in r for r in rows.values()),
                y2q_cache_age_s=distribution([r['now_s']-r['sampled_s'] for r in rows.values()
                                              if 'now_s' in r and 'sampled_s' in r]))


def parse(data):
    first, last, samples, errors = {}, {}, [], {}
    late, rtt, wake, ticks = [], [], [], None
    current = lines = begin = end = None
    complete = False
    for row in data.splitlines():
        if row.startswith(':') and lines is not None:
            lines.append(row[1:])
        elif row.startswith('@hello '):
            _,target,version,uid,hz = row.split()
            ticks = int(hz)
        elif row.startswith('@wake '):
            wake.append(int(row.split()[1])/1000)
        elif row.startswith('@error_wake '):
            errors['wake'] = row
        elif row.startswith('@late '):
            late.append(int(row.split()[1])/1000)
        elif row.startswith('@rtt '):
            rtt.append(int(row.split()[1])/1000)
        elif row.startswith('@begin '):
            begin,current = int(row.split()[1])/1e9,first
        elif row.startswith('@end '):
            end,current = int(row.split()[1])/1e9,last
        elif row.startswith('@sample '):
            current = {'time_s':int(row.split()[1])/1e9}
            samples.append(current)
        elif row.startswith('@file '):
            path = row.split()[1]
            lines = current[path] = []
        elif row.startswith('@error '):
            errors[path] = 'errno='+row.split()[1]
            current.pop(path,None)
        elif row.startswith('@glob '):
            _,pattern,code = row.split()
            errors[pattern] = 'glob='+code
        elif row == '@done':
            complete = True
    if not complete or ticks is None or begin is None or end is None or end<=begin:
        raise ValueError(f'check=frame value={(complete,ticks,begin,end)} limit=done,hello,increasing')
    seconds = end-begin
    before, l0 = stats(first)
    after, l1 = stats(last)
    rates = {}
    for k in sorted(before.keys() & after.keys()):
        if after[k] < before[k]:
            errors[k] = f'counter reset {before[k]}->{after[k]}'
        else:
            rates[k] = round((after[k]-before[k])/seconds,5)
    for k in before.keys() ^ after.keys():
        errors[k] = 'not present at both endpoints'
    idle = {k:round(v/10000,3) for k,v in rates.items() if '/cpuidle/' in k and k.endswith('/time')}
    cpu = {k:round(v*100/ticks,3) for k,v in rates.items() if re.fullmatch(r'cpu\d+/idle_ticks',k)}
    block = {}
    for key,count in rates.items():
        if not key.startswith('block/') or not key.endswith('/reads'):
            continue
        dev = key.split('/')[1]
        m = {k.split('/')[-1]:v for k,v in rates.items() if k.startswith(f'block/{dev}/')}
        block[dev] = dict(mean_read_ms=round(m['read_ms']/count,4) if count and 'read_ms' in m else None,
                          mean_queue_depth=m['weighted_ms']/1000 if 'weighted_ms' in m else None,
                          read_MiB_s=m['sectors_read']/2048 if 'sectors_read' in m else None)
    return dict(profile=target,release=version,uid=int(uid),seconds=round(seconds,4),
                block=block,
                start_boot_s=begin,end_boot_s=end,accounting_hz=ticks,
                wake_pipe_us=distribution(wake),sleep_20ms_lateness_us=distribution(late),ssh_echo_us=distribution(rtt),
                idle_state_percent=idle,cpu_idle_percent=cpu,per_second=rates,
                start=l0,finish=l1,missing=errors,
                **measure(samples,last.get('/server5-health',[]),begin,end))


def collect(ssh, binary, profile, seconds):
    # One existing authenticated stream. No automatic reconnect or route changes.
    payload = Path(binary).read_bytes()
    script = f"""set -eu
umask 077
d=$(busybox mktemp -d /tmp/lab-meter.XXXXXX)
trap 'busybox rm -f "$d/sample"; busybox rmdir "$d"' EXIT
echo @ready
busybox head -c {len(payload)} > "$d/sample"
busybox chmod 700 "$d/sample"
"$d/sample" {profile} {int(seconds)}"""
    raw = []
    started = time.monotonic()
    expired = threading.Event()
    with subprocess.Popen([*ssh,script],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        def timeout():
            expired.set()
            p.kill()  # Only this dedicated client process, never the session owner.
        timer = threading.Timer(seconds+120,timeout)
        timer.start()
        try:
            # A WLAN wrapper can open a preliminary SSH session for its address.
            # Keep stdin empty until the final shell has created our private directory.
            ready = p.stdout.readline()
            if ready != b'@ready\n':
                raise ValueError(f'check=upload_ready value={ready[:80]!r} limit=@ready')
            p.stdin.write(payload)
            p.stdin.flush()
            for line in p.stdout:
                if line.startswith(b'@echo '):
                    for _ in range(256):
                        a = time.monotonic_ns()
                        p.stdin.write(b'p')
                        p.stdin.flush()
                        got = p.stdout.read(1)
                        dt = time.monotonic_ns()-a
                        if got!=b'p':
                            raise ValueError(f'check=echo value={got!r} limit=p')
                        raw.append(f'@rtt {dt}\n')
                    p.stdin.close()
                else:
                    raw.append(line.decode(errors='replace'))
            rc = p.wait()
            if rc:
                raise ValueError(f'check=transport value={rc} limit=0')
        finally:
            timer.cancel()
            timer.join()
            if p.poll() is None:
                p.terminate()
            if expired.is_set():
                raise TimeoutError(f'check=client_elapsed_s value={time.monotonic()-started:.1f} limit={seconds+120}')
    return ''.join(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',choices=('g0q','y2q'))
    parser.add_argument('wrapper',type=Path,help='existing s22 or connect.sh client')
    parser.add_argument('--wifi',action='store_true',help='use existing WLAN instead of USB SSH')
    parser.add_argument('--memlat',type=int,metavar='CPU',help='separate active 64 MiB sweep after collection')
    parser.add_argument('--seconds',type=int,default=300)
    parser.add_argument('--vbus-mv',type=float,help='separately measured mean input voltage in mV')
    parser.add_argument('--binary',type=Path,default=BIN)
    parser.add_argument('--record',type=Path,required=True,help='new private host directory')
    opt = parser.parse_args()
    if not 1<=opt.seconds<=1800:
        parser.error(f'check=seconds value={opt.seconds} limit=1..1800')
    if opt.memlat is not None and opt.memlat not in range(8):
        parser.error(f'check=memlat_cpu value={opt.memlat} limit=0..7')
    opt.record.mkdir(mode=0o700)
    if opt.profile=='g0q':
        link = 'wifi' if opt.wifi else 'usb'
    else:
        link = 'wlan-ssh' if opt.wifi else 'ssh'
    raw = collect([opt.wrapper.resolve(),link],opt.binary,opt.profile,opt.seconds)
    (opt.record/'sample.log').write_text(raw)
    result = parse(raw)
    current = result['y2q_cache']['input_uA']
    if opt.vbus_mv is not None and current:
        result['mean_external_vbus_mV'] = opt.vbus_mv
        result['approx_input_mW'] = current['mean']*opt.vbus_mv/1e6
    (opt.record/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    if opt.memlat is not None:
        # Existing unprivileged benchmark, separately timed. No block device reads.
        with (opt.record/'memlat.log').open('xb') as f:
            rc = subprocess.run([opt.wrapper.resolve(),link,f'memlat {opt.memlat} 64'],
                                stdin=subprocess.DEVNULL,stdout=f,timeout=135).returncode
            if rc:
                raise ValueError(f'check=memlat_exit value={rc} limit=0')
    print(json.dumps({k:result[k] for k in ('profile','release','seconds','wake_pipe_us','sleep_20ms_lateness_us',
                                             'ssh_echo_us','probe_work_ms','y2q_net_into_cell_mW')}))


if __name__=='__main__':
    main()
