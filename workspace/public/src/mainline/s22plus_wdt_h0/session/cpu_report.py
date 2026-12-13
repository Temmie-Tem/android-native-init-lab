"""Offline CPU trace. No field can trigger a device action."""
import base64
import re
import struct
try:
    from .idle_report import decode, decode_performance, require
except ImportError:
    from idle_report import decode, decode_performance, require

CASES = ('auto','burst','soak','little','paced','service48','service52','little52')
HEAD = struct.Struct('<I51H')  # begin, 8 scalars, 12 limits, 17 sensors, 8 thread times, 6 IRQ totals
ROW = struct.Struct('<14H')
PROBE = struct.Struct('<I6H')


def trace(tail, case):
    service = case in ('service48','service52','little52')
    duration = 52 if case in ('service52','little52') else 48
    expected = duration//2 + 3
    size = 1156 if service else 944
    match = re.fullmatch(rb'([0-7]) ([0-5]) ([0-5]) ([01]) ([A-Za-z0-9+/]{1259,1542}={1,2})\n',tail)
    require(match is not None and case in CASES, 'invalid D1 tail')
    mode, calls, restored, refused = map(int,match.groups()[:4])
    packed = base64.b64decode(match[5],validate=True)
    require(len(packed)==size and base64.b64encode(packed)==match[5] and mode==CASES.index(case),
            'wrong D1 case or length')
    start, actor, error, zones, scans, gap, stopped, count, mask, *v = HEAD.unpack_from(packed)
    require(mode==actor and count<=expected and restored<=calls and (mode==1 or calls==restored==0),
            'invalid D1 header')
    ranges=[v[i:i+4] for i in range(0,12,4)]
    temps=v[12:29]
    busy=v[29:37]
    irq=[None if 65535 in (x,y) or y<x else y-x for x,y in zip(v[37:40],v[40:43])]
    rows=[]
    for i in range(count):
        elapsed,peak,*row=ROW.unpack_from(packed,106+28*i)
        require((i==0 and elapsed==0) or (i>0 and rows[-1]['elapsed_ms']<elapsed<=60000),'nonmonotonic D1 times')
        rows.append(dict(elapsed_ms=elapsed,peak_deci_c=peak,
                         khz=[[x*100 for x in row[j:j+3]] for j in (0,3,6)],chunks=row[9:]))
    probes=[]
    for i in range(5):
        mid,*row=PROBE.unpack_from(packed,(920 if service else 864)+16*i)
        probes.append(dict(cpu4_ns=mid,post_khz=[[x*100 for x in row[j:j+2]] for j in (0,2,4)]))
    result=dict(case=case, begin_ms=start, error=error, zone_count=zones, scans=scans, max_gap_ms=gap,
                stop_ms=stopped, workers=mask, governor_calls=calls, restores=restored, refused=refused,
                limits_khz=[[x*100 for x in a] for a in ranges], sensor_peaks_deci_c=temps, busy_ms=busy,
                irq_delta=irq, samples=rows,probes=probes)
    if service:
        ticks = struct.unpack_from('<78H',packed,1000)
        result['http_us'] = [10*t for t in ticks]
    if error or refused:
        return dict(result,status='STOPPED')
    if service:
        require(all(0<t<=10000 for t in ticks),'HTTP slot incomplete')
        if duration==48:
            require(not any(packed[106+28*27:920]),'unused service rows')
    require((calls,restored)==((5,5) if mode==1 else (0,0)), 'missing governor restore')
    require(60000<start<155000 and count==expected and zones==17 and scans==5*(duration+6)+1 and 0<gap<750 and not stopped,
            'incomplete D1 interval')
    require(all(10<=t<700 for t in temps) and max(t['peak_deci_c'] for t in rows)==max(temps)
            and rows[0]['peak_deci_c']<450 and rows[1]['peak_deci_c']<450,'thermal trace differs')
    require(all(1000<=a<=c<=d<=b<=40000 for a,b,c,d in ranges),'bad policy limits')
    require(mask==(0 if mode<2 else 15 if mode in (3,7) else 255),'unexpected CPU set')
    for j,t in enumerate(busy):
        require((0<t<=(duration+1)*1000) if mask&(1<<j) else not t,'wrong thread time')
    for i,r in enumerate(rows):
        require(abs(r['elapsed_ms']-((duration+6)*1000 if i==expected-1 else i*2000))<1000 and 10<=r['peak_deci_c']<700,
                'off-cadence D1 sample')
        for j,values in enumerate(r['khz']):
            require(all(100000<=n<=4000000 for n in values) and values[2]<=100*ranges[j][1],
                    'invalid policy reading')
            if mode<2 or (mode in (3,7) and j) or i==0:
                require(not r['chunks'][j],'work outside CPU set')
    if service:
        # Workers start just before sample 1. Any chunks already complete
        # at that boundary are excluded from the timed intervals.
        for i,row in enumerate(rows):
            if i==1:
                continue
            for j,n in enumerate(row['chunks']):
                active=2<=i<expected-1 and (mode!=7 or j==0)
                require(bool(n)==active,'missing or misplaced service work')
    if mask:
        require(all(sum(r['chunks'][j] for r in rows)>0 for j in range(1 if mode in (3,7) else 3)),'missing work')
    for probe in probes:
        require(0<probe['cpu4_ns']<2_000_000_000 and all(100000<=n<=4000000
                for pair in probe['post_khz'] for n in pair),'bad burst')
    return dict(result,status='MEASURED')


def measurement(raw, case, steps):
    if case in ('lan180','lan360','lan610'):
        if __package__:
            from .sustain import measurement as sustained
        else:
            from sustain import measurement as sustained
        return sustained(raw,case,steps)
    require(0<len(raw)<3072 and raw.count(b' D1 ')==1 and raw.count(b'\n')==1,'D1 framing')
    body,tail=raw.split(b' D1 ')
    facts=trace(tail,case)
    if facts['status']!='MEASURED':
        return dict(status='STOPPED',cpu=facts,idle=decode(body.split(b' P1 ')[0]+b'\n','deep',steps))
    perf=decode_performance(body+b'\n','current',steps)
    require(perf['status']=='MEASURED','D1 without complete P1')
    if case!='auto':
        require(perf['idle']['battery'][0]['battery_deci_c']<350, 'CPU gate battery refusal')
    if 'http_us' in facts:
        first,last=perf['idle']['battery']
        begin=facts['begin_ms']
        require(first['ended_ms']<=begin+facts['samples'][1]['elapsed_ms'] and
                begin+facts['samples'][-2]['elapsed_ms']<=last['started_ms'],'service work outside meter')
    for i,r in enumerate(perf['rows']):
        require(abs(r['at_ms']-facts['begin_ms']-facts['samples'][1+5*i]['elapsed_ms'])<1000,'CPU/P1 alignment')
    return dict(perf,cpu=facts)
