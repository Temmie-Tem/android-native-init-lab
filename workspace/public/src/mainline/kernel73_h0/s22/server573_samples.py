"""Replay only closed observations. Output numeric summaries, never raw journals."""
from collections import Counter
from statistics import linear_regression, median
import ipaddress
import re
import tarfile

from server573m import AP
from server573 import MAIN, PRIVATE, SIX, OLD_AP, NEW_AP, check, read, pin, verify
from server5_history import rows
import s22plus_early_station_v1 as station
import s22plus_soak12h_owner_v1 as soak


def signed(ap,seconds):
    runs=MAIN/'runs/s22plus-lean'
    # Select by the actual image and closed receipt, independent of run numbering.
    eligible=[f for f in runs.glob('*/result.json') if read(f).get('status')=='ANDROID_CLOSED_HEALTHY'
              and read(f).get('ap_sha256')==ap]
    if not eligible:
        raise ValueError('check=closed_count value=0 limit=>0')
    end=max(eligible,key=lambda f:f.stat().st_mtime_ns)
    run=end.parent
    folder=run/'station'
    result=read(end)
    v=read(verify(read(run/'task.json')['station']))
    owner=read(folder/'consumed.json')['owner']
    window=read(folder/'soak-intent.json')['owner']
    decoded=station.decode(folder,v,owner)
    report=soak.proof_bound(v,folder,decoded,owner,window)['report']
    check('schedule',report['end'],seconds)
    check('terminal',report['verdict'],'AWAITING_DOWNLOAD')
    note=report['shutdown']
    intent=pin(run/'restore/intent.json')
    stamp=read(verify(intent))['boottime_ns']
    check('receipt',result['armed_finish']==dict(note,download_ns=stamp,restore_intent=intent))
    records={}
    for tail in folder.glob('usb-tail-*.json'):
        for r in read(tail)['rows']:
            check('tail_overlap',records.setdefault(r['seq'],r)==r)
    check('authenticated_coverage',len(records),report['samples'])
    last=records[len(records)]
    print('signed',len(records),'feed age ms',note['ms']-note['last_feed_ms'],
          'last row to shutdown ms',note['ms']-last['boot'],'receipt to Download ms',
          round((stamp-note['received_ns'])/1e6,3),'remaining ms',round((note['download_before_ns']-stamp)/1e6,3))
    return [records[i] for i in range(1,len(records)+1)]


def exports(name,op,series):
    minutes={}
    paths=sorted((PRIVATE/'scratch'/name).glob('export-*.tar'))
    app=0
    for p in paths:
        with tarfile.open(p) as t:
            for r in rows(t.extractfile('minutes.txt').read()):
                check('minute_overlap',minutes.setdefault(r['minute'],r)==r)
            journal=t.extractfile('journal.txt').read()
            app=max(app,sum(m.size for m in t if m.name not in ('journal.txt','minutes.txt')))
    for i,r in minutes.items():
        check('minutes_available',r['available_kib'],series[2*i]['available'])
        check('minutes_slab',r['slab_kib'],series[2*i]['slab'])
    log=MAIN/'ops/20261224/runs'/op
    points=[]
    for l in log.read_text().splitlines():
        r={k:int(v) for k,v in re.findall(r'(\w+)=(-?\d+)',l)}
        check('matched_monitor',minutes.get(r['minute']),r)
        points.append(r)
    def endpoints(label,a):
        print(label,len(a),a[0]['minute'],a[-1]['minute'],
              'delta KiB',*[a[-1][k]-a[0][k] for k in ('available_kib','free_kib','slab_kib')])
    endpoints('operator',points)
    endpoints('minutes',[minutes[i] for i in sorted(minutes)])
    lines=journal.splitlines()
    accepted=re.findall(rb'Accepted publickey for \S+ from (\S+) ',journal)
    print('loopback accepted',sum(ipaddress.ip_address(addr.decode()).is_loopback for addr in accepted))
    print('tars',len(paths),'journal bytes',len(journal),'lines',len(lines),
          'sshd lines',sum(b' sshd[' in l for l in lines),'accepts',journal.count(b'Accepted publickey'),
          'app bytes max',app)
    print('minute available minus free range',min(r['available_kib']-r['free_kib'] for r in minutes.values()),
          max(r['available_kib']-r['free_kib'] for r in minutes.values()))

    pids=Counter(int(v) for v in re.findall(rb'systemd-journald\[(\d+)\]',journal))
    if pids:
        pid=pids.most_common(1)[0][0]
        rss=[dict(row['rss']).get(pid,0) for row in series]
        print('journal RSS first, peak, last',rss[0],max(rss),rss[-1],
              'downsteps >1MiB (minutes)',[i/2 for i in range(1,len(rss)) if rss[i-1]-rss[i]>1024 and rss[i]])


def trends(a):
    rss=[dict(r['rss']) for r in a]
    common=set.intersection(*(set(r) for r in rss))
    persistent=[sum(r[p] for p in common) for r in rss]
    print('always visible',len(common),'RSS KiB',persistent[0],persistent[-1],
          'largest PID increases',sorted([rss[-1][p]-rss[0][p] for p in common],reverse=True)[:3],
          'omitted histogram',sorted(Counter(r['omitted'] for r in a).items()))
    frequent=[]
    for pid in sorted(set.union(*(set(r) for r in rss))-rss[0].keys()):
        values=[r[pid] for r in rss if pid in r]
        if len(values)>len(rss)//2:
            frequent.append((len(values),min(values),max(values)))
    print('later PIDs visible in most rows (count, min, max KiB)',frequent)
    print('PID 1 growth',rss[-1][1]-rss[0][1])
    # Median of fixed bins resists short export/login peaks. Times are elapsed
    # service intervals, not wall clock. Endpoints below retain the final U.
    for key in ('available','slab'):
        y=[r[key] for r in a]
        if key=='available': print('max grid lag ms',max(r['elapsed']-i*30000 for i,r in enumerate(a)))
        bins=[median(y[i:i+60]) for i in range(0,720,60)]
        print('endpoint delta KiB',y[-1]-y[0])
        print(key,'KiB at 0,30s,1m,30m,6h',y[0],y[1],y[2],y[60],y[720],
              'hour medians',*[round(median(y[i:i+120])) for i in range(0,720,120)])
        print('half-hour medians',*bins)
        slope=lambda start:linear_regression([i/2 for i in range(start,len(bins))],bins[start:]).slope/1024
        print('MiB/h full, after 30 min, last 3h, last 2h',*[round(slope(i),3) for i in (0,1,6,8)])
        if key=='available':
            print('loss MiB day 7/30, first 30m median once plus post-start slope',
                  *[round((y[0]-bins[0])/1024-slope(1)*(d*24-.25),1) for d in (7,30)])
            print('naive endpoint x28/x120 MiB',*[round((y[0]-y[-1])/1024*n,1) for n in (28,120)])
            for i in range(1,len(a)):
                if a[i]['renew']!=a[i-1]['renew']:
                    print('renew minute',i//2,'step KiB',y[i]-y[i-1])
            print('worst',min(y),'dips >4MiB followed by recovery >4MiB',
                  sum(y[i-1]-y[i]>4096 and y[i+1]-y[i]>4096 for i in range(1,len(y)-1)))


if __name__=='__main__':
    for run,name,op,ap in [(28,'server5','server5-health.txt',OLD_AP),
                           (32,'server5-73','server573-health.txt',AP)]:
        print('run',run)
        a=signed(ap,SIX)
        exports(name,op,a)
        trends(a)
    print('run 30 short reference')
    signed(NEW_AP,1800)
