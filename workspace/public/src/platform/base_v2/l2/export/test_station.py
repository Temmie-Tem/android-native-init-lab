"""Diskless station faults in an isolated user/network namespace."""
import os
from pathlib import Path
import re
import socket
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'acm_early/watchdog'))
import exercise
from verify_finish import lab, read, require, sha, STUDY, pin


def run(src, dest, mode):
    info=read(src/'build-sk02.json')
    require(info['vm'] and info['duration'] in (60,1800) and info['credentials']=='PUBLIC_VM' and
            info['armed_finish'] and exercise.ARMED_FINISH and
            sha(src/'Image')==info['kernel']==exercise.IMAGE and
            sha(src/'init.cpio.gz')==info['archive'] and
            sha(src/'station_lab.py')==info['sources'][-1]['sha256'], 'wrong fixture')
    require(os.environ['OUTER_NET']!=os.readlink('/proc/self/ns/net') and
            {n for _,n in socket.if_nameindex()}=={'lo'}, 'loopback namespace')
    require(mode in ('silent','refuse','hung'), 'unknown fault')
    # Use normal watchdog behavior in all cases. Only the storage adapter
    # reads the fault selector from the virtual firmware bootargs.
    case=dest/'normal'
    exercise.run(src,case,mode)
    verify(src, dest, mode)


def verify(src,dest,mode):
    case=dest/'normal'
    folder=next(case.glob('trial-*'))
    log=(folder/'console.log').read_text()
    info=read(src/'build-sk02.json')
    observed=read(folder/'observed.json')
    rows=info['duration']//30+1
    require(observed['rows']==rows and observed['source']==pin(src/'build-sk02.json') and
            observed['console']==pin(folder/'console.log') and observed['trace']==pin(folder/'trace.jsonl')
            and info['archive']==sha(src/'init.cpio.gz') and info['kernel']==sha(src/'Image')==exercise.IMAGE,
            'changed VM evidence')
    value=dict(lab.sta.config(src),variant='BV21',study=STUDY,duration=info['duration'])
    owner=read(folder/'owner.json')
    station=lab.sta.station.decode(folder,value,owner,virtual=True)
    require(station==observed['station'] and station['send_accepted'],'station drift')
    note=lab.sta.station.verify_shutdown(value,folder,owner,station,virtual=True)
    require(note['armed'] and not note['disabled'] and
            (note['ms'],note['last_feed_ms'],note['kicks'])==tuple(map(int,re.search(
                r'VM finishing ms=(\d+) last=(\d+) kicks=(\d+)',log).groups())), 'armed finish')
    require(re.findall(r'PSCI Call x0=0x0*8400000([89]) ',(case/'psci.log').read_text())==['8']
            and 'ok=0' not in log and 'stage=15 ' not in log and
            f'mode={mode}\n' in log and 'starts=1' in log and 'stops=1' not in log,
            'guardian or watchdog error')
    require(log.index('SOAK long ')<log.index('STEP l2-admitted-ms=')<log.index('STEP l2-inspect=1')
            and log.count('STEP l2-module-open=')==1 and 'l2-listen' not in log and
            'l2-snapshot' not in log and 'VM intercepted RESTART2 download' in log, 'ordering')
    marker={'silent':'l2-status=110','refuse':'l2-status=19','hung':'export-timeout=1'}[mode]
    require('STEP '+marker in log and f'SOAK return active=1 armed=1 rows={rows} ' in log,
            'no failure isolation')
    require(log.index('STEP '+marker)<log.index('VM finishing ms='), 'late fault')
    print(mode,marker,rows,'samples, verified armed return',note['ms'],note['kicks'],flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
