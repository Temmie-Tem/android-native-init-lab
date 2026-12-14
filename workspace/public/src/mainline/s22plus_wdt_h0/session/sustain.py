"""Offline sustained CPU + on-link HTTP reductions. Never opens sockets or grants authority."""
import base64
import hashlib
import math
import statistics
import struct
from pathlib import Path

if __package__:
    from .idle_report import calibration, require
else:
    from idle_report import calibration, require

DURATIONS = {'lan180':180,'lan360':360,'lan610':610}
HEAD = struct.Struct('<12I46H')
METER = struct.Struct('<IIii')
ROW = struct.Struct('<II10H')
WIRE = struct.Struct('>QQQH32s')
SIZE = 1 << 20
NS = 10**9


def measurement(raw,case,steps):
    require(case in DURATIONS and type(steps) is int and 1<steps<=154,'long case')
    duration=DURATIONS[case]
    require(0<len(raw)<3072 and raw.startswith(b'I1 1 L1 ') and raw.endswith(b'\n'),'long frame')
    packed=base64.b64decode(raw[8:-1],validate=True)
    require(len(packed)==2052 and base64.b64encode(packed)==raw[8:-1],'long layout')
    begin,stop,end,window,*v=HEAD.unpack_from(packed)
    busy=v[:8]
    mode,error,zones,scans,gap,count,mask,meters=v[8:16]
    ranges=[v[i:i+4] for i in range(16,28,4)]
    peaks=v[28:45]
    first,power_error,checks=v[51:54]
    require(mode==8+list(DURATIONS).index(case) and count<=62 and meters<=11 and
            power_error in (0,1) and 60000<=window<105000,'wrong long mode or window')
    if error or stop or power_error:
        return dict(status='STOPPED',case=case,error=error,stopped_ms=stop,meter_error=power_error,
                    peak_c=max(peaks)/10,scans=scans,busy_ms=busy)
    require(zones==17 and mask==15 and checks==duration and 0<gap<750 and
            scans==5*(duration+6)+1 and count==duration//10+1 and
            1<=first and first+duration//5+1<steps and
            abs(begin-window-16000)<500 and abs(end-begin-duration*1000)<500 and
            end<749000 and steps>=duration//5,'incomplete sustained load')
    require(all(0<t<=duration*1000+1000 for t in busy[:4]) and busy[4:]==[0]*4 and
            all(10<=t<700 for t in peaks) and all(1000<=a<=c<=d<=b<=40000 for a,b,c,d in ranges),
            'worker or sensor range')
    require(meters==1+duration//60,'gauge count')
    cal=calibration()
    power=[]
    for i in range(11):
        x,y,adc,deci=METER.unpack_from(packed,140+i*16)
        if i>=meters:
            require(not any((x,y,adc,deci)),'extra readings')
            continue
        require(window<=x<=y<=min(x+3000,750000) and cal.get(adc)==deci and
                0<deci<(380 if i else 350) and
                (55000<=x-power[-1]['begin_ms']<=65000 if i else y<=begin),'bad battery reading')
        power.append(dict(begin_ms=x,end_ms=y,temperature_c=deci/10))
    require(0<=end-power[-1]['end_ms']<=66000,'stale final reading')
    samples=[]
    for i in range(62):
        ms,total,peak,*pol=ROW.unpack_from(packed,316+i*28)
        if i>=count:
            require(not any((ms,total,peak,*pol)),'extra rows')
            continue
        require(10<=peak<700 and (i or peak<450) and abs(ms-begin-i*10000)<500 and
                all(1000<=v<=40000 for v in pol) and
                all(pol[3*j+2]<=ranges[j][1] for j in range(3)), 'invalid long sample')
        row=dict(ms=ms,blocks=total,peak_c=peak/10,policies_khz=[[n*100 for n in pol[j:j+3]]
                                                                for j in (0,3,6)])
        if i:
            last=samples[-1]
            require(last['ms']<ms and 0<total-last['blocks']<=200000,'missing work')
            row['work_mps']=round((total-last['blocks'])*131072/((ms-last['ms'])*1000),4)
        samples.append(row)
    require(max(x['peak_c'] for x in samples)==max(peaks)/10 and end<=samples[-1]['ms']<end+500,
            'thermals or final sample differ')
    def rate(a,b):
        return (b['blocks']-a['blocks'])*131072/((b['ms']-a['ms'])*1000)
    head,tail=rate(samples[0],samples[6]),rate(samples[-7],samples[-1])
    return dict(status='MEASURED',case=case,begin_ms=begin,end_ms=end,window_ms=window,
                elapsed_s=(end-begin)/1000,scans=scans,max_gap_ms=gap,busy_ms=busy,
                peak_c=max(peaks)/10,first_step=first,battery=power,samples=samples,
                limits_khz=[[n*100 for n in vals] for vals in ranges],
                lower_ceilings=[sum(r['policies_khz'][j][2]<ranges[j][3]*100 for r in samples)
                                for j in range(3)],
                mean_mps=round(rate(samples[0],samples[-1]),3),first60_mps=round(head,3),
                last60_mps=round(tail,3),drift_pct=round(100*(tail/head-1),3))


def _period(req, res, duration, rows):
    # Historical unpaced captures predate the two fields. Recheck the
    # declared cadence independently using the raw timestamps.
    if 'min_period_ns' not in req and 'min_period_ns' not in res:
        return None
    expected = NS // 4 if duration in (360, 610) else 0
    for obj in (req, res):
        require(type(obj.get('min_period_ns')) is int and obj['min_period_ns'] == expected,
                'wrong LAN request period')
    require(all(b[0] - a[0] >= expected for a, b in zip(rows, rows[1:])), 'LAN burst')
    return expected


def _body_bytes(req, res, duration):
    if 'response_bytes' not in req and 'response_bytes' not in res:
        return SIZE  # previous unpaced and paced whole-body records
    expected = 65536 if duration in (360, 610) else SIZE
    for obj in (req, res):
        require(type(obj.get('response_bytes')) is int and obj['response_bytes'] == expected and
                'min_period_ns' in obj, 'wrong LAN response length')
    return expected


def lan(folder, cpu):
    """Work backwards from the two ACKs bounding the first gauge read.
    Use only complete response bodies wholly inside the central window.
    Report TCP connect through EOF, with no inference of link capacity.
    """
    from s22plus_native_records_v3 import read, verify
    folder=Path(folder)
    def get(name):
        return read(folder/(name+'.json'))
    step=cpu['first_step']+1
    duration=DURATIONS[cpu['case']]
    permit=get('consumed')
    switch=get('switch-consumed')
    req=get('lan-intent')
    res=get('lan-result')
    frame=get('idle')
    done=get('done')
    size = _body_bytes(req, res, duration)
    expected=hashlib.sha256(permit['boot'].encode()+b'\n'+b'Z'*(size-37)).digest()
    require(res['status']=='ENDED' and req['context']==res['context']==permit['context']==frame['context']
            and permit['boot']==switch['boot'] and permit['task']==switch['task']
            and req['image']==permit['image']==switch['image'] and req['expected']==expected.hex()
            and req['peer']==[read(verify(switch['received']))['station'],8080] and
            res['step']==req['step']==step and req['seconds']==duration and done['steps']==frame['steps']
            and cpu==measurement(bytes.fromhex(frame['raw']),cpu['case'],frame['steps']),'wrong LAN identity')
    path=verify(res['samples'],maximum=65536*WIRE.size)
    require(path==folder.resolve()/'lan-samples.bin' and 0<res['count']<=65536,'LAN receipt')
    if (folder/'owner.json').exists():
        meta=get('owner')
        wifi=meta['wifi']
        require(meta['image']==req['image'] and meta['lan_seconds']==duration and
                all(wifi[k]==req[k] for k in ('interface','ifindex','local')), 'LAN route differs')
    rows=list(WIRE.iter_unpack(path.read_bytes()))
    require(rows and len(rows)==res['count'], 'missing LAN results')
    period = _period(req, res, duration, rows)
    ack=get(f'step-{step:02x}')['at']
    after=get(f'step-{step+1:02x}')['at']
    ssh=get(f'perf-ssh-{step:02d}/result')
    require(ssh['status']=='VERIFIED' and ssh['context']==req['context'] and
            ack<=ssh['finished']<=rows[0][0] and len(rows)==res['count'] and
            rows[-1][2]<=res['ended']<req['deadline']<=ack+(duration+18)*NS and
            res['ended']<done['at'] and 0<after-ack<8*NS,'LAN interval')
    previous=rows[0][0]
    for start,connected,end,port,digest in rows:
        require(previous<=start<previous+NS and start<connected<end<start+2*NS and digest==expected and 0<port<=65535,
                'invalid completed GET')
        previous=end
    # Use the conservative intersection plus one additional second on either
    # side. A 610 s worker can yield a 600 s subset without summing boots.
    offset=cpu['battery'][0]['begin_ms']
    lower=max(after+(cpu['begin_ms']-offset)*10**6+NS,rows[0][0])
    upper=min(ack+(cpu['end_ms']-offset)*10**6-NS,rows[-1][2])
    seconds=duration-10
    require(upper-lower>=seconds*NS,'insufficient same-boot overlap')
    start=(lower+upper-seconds*NS)//2
    finish=start+seconds*NS
    selected=[r for r in rows if start<=r[0] and r[2]<=finish]
    latencies=sorted((r[2]-r[0])/1e6 for r in selected)
    bins=[0]*(seconds//10)
    for row in selected:
        bins[(row[2]-start)//(10*NS) if row[2]<finish else -1]+=1
    require(min(bins)>0,'LAN outage')
    fields = {} if period is None else dict(min_period_ns=period)
    if 'response_bytes' in req:
        fields['response_bytes'] = size
    return dict(**fields,seconds=seconds,requests=len(selected),bytes=len(selected)*size,
                mbps=round(len(selected)*size*8/seconds/1e6,4),total_requests=len(rows),
                mbps_per_10s=[round(x*size*.8/1e6,4) for x in bins],
                median_ms=round(statistics.median(latencies),3),
                p95_ms=round(latencies[math.ceil(.95*len(selected))-1],3),
                max_ms=round(max(latencies),3),
                max_gap_ms=round(max(b[0]-a[2] for a,b in zip(selected,selected[1:]))/1e6,3))
