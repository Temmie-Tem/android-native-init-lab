"""Strict S12 v2 decoder. Raw interval and boot evidence have to agree."""
import hashlib
import math
import re
import struct
from pathlib import Path

if __package__:
    from . import plan,wire
else:
    import plan
    import wire

require=wire.require
LAN=struct.Struct(">QQQH32s")
NS=plan.NS


def trace(raw,p,steps,calibration):
    require(len(raw)==plan.TRACE and 1<steps<plan.MAX_STEPS,"bad payload length")
    start,stop,end,window,*u=plan.HEAD.unpack_from(raw)
    busy=u[:8]
    scans,mode,error,zones,gap,count,mask,meters,reserved=u[8:17]
    policies=[u[j:j+4] for j in (17,21,25)]
    peaks=u[29:46]
    first,meter_error,checks=u[-3:]
    n=p.seconds
    counts=p.counts()
    require(60000<=window<105000 and not (stop or error or meter_error or reserved)
            and mode==8 and zones==17 and mask==15 and scans==counts["scans"] and 0<gap<750
            and count==counts["rows"] and meters==counts["battery"] and checks==n
            and 1<=first<steps and abs(start-window-16000)<500
            and abs(end-start-1000*n)<500 and end<p.limits()["service"]*1000,
            "load or counter mismatch")
    require(all(0<t<=1000*n+1000 for t in busy[:4]) and not any(busy[4:]) and
            all(10<=t<700 for t in peaks) and
            all(1000<=a<=c<=d<=b<=40000 for a,b,c,d in policies),"worker or policy")
    battery=[]
    base=plan.HEAD.size
    for i in range(meters):
        a,b,adc,t=plan.METER.unpack_from(raw,base+i*plan.METER.size)
        require(window<=a<=b<=min(a+3000,p.limits()["meter"]*1000) and
                calibration.get(adc)==t and 0<t<(380 if i else 350) and
                (55000<=a-battery[-1][0]<=65000 if i else b<=start),"gauge range")
        if i:
            require(-3500<=a-battery[0][0]-i*60000<=3000 and b-battery[-1][1]<65000,
                    "gauge drift or stale completion")
        battery.append((a,b,t))
    offset=base+plan.MAX_METERS*plan.METER.size
    require(not any(raw[base+meters*plan.METER.size:offset]) and
            0<=end-battery[-1][1]<=66000,"extra or stale gauge")
    samples=[]
    for i in range(count):
        ms,peak,*fields=plan.ROW.unpack_from(raw,offset+i*plan.ROW.size)
        total=fields.pop()
        require(10<=peak<(700 if i else 450) and abs(ms-start-i*10000)<500 and
                all(1000<=v<=40000 for v in fields) and
                all(fields[3*j+2]<=policies[j][1] for j in range(3)),"invalid CPU row")
        if samples:
            require(samples[-1][0]<ms and 0<total-samples[-1][1]<=200000,"work discontinuity")
        samples.append((ms,total,peak,tuple(fields[2::3])))
    require(not any(raw[offset+count*plan.ROW.size:]) and
            max(r[2] for r in samples)==max(peaks) and end<=samples[-1][0]<end+500,"final row")
    return dict(start=start,end=end,window=window,scans=scans,first=first,checks=checks,meters=battery,rows=samples,
                elapsed_s=(end-start)/1000,max_gap_ms=gap,peak_c=max(peaks)/10,
                lower_ceilings=[sum(row[3][j]<policies[j][3] for row in samples) for j in range(3)])


def http_summary(raw,boot,p,lower,upper,*,spacing=plan.GET_NS):
    require(type(spacing) is int and (spacing==plan.GET_NS or
            (p.name in ("check","edge") and spacing==plan.LEGACY_NS)),"invalid request interval")
    raw_limit=(p.seconds+18)*NS//spacing
    require(0<len(raw)<=raw_limit*LAN.size and len(raw)%LAN.size==0,"HTTP capacity")
    expected=hashlib.sha256(boot.encode()+b"\n"+b"Z"*(65536-37)).digest()
    last=None
    rows=[]
    for start,connected,end,port,digest in LAN.iter_unpack(raw):
        require(0<start<connected<end<start+2*NS and port>0 and digest==expected,"HTTP receipt")
        if last:
            require(start>=last[0]+spacing and last[1]<=start<last[1]+NS,"HTTP interruption")
        rows.append((start,end))
        last=rows[-1]
    lo=max(lower,rows[0][0])
    hi=min(upper,rows[-1][1])
    interval=p.overlap*NS
    require(hi-lo>=interval,"insufficient same-boot overlap")
    begin=lo+(hi-lo-interval)//2
    bins=[[] for _ in range(p.overlap//10)]
    latencies=[]
    for start,end in rows:
        if begin<=start and end<=begin+interval:
            t=end-start
            latencies.append(t)
            bins[(start-begin)//(10*NS)].append(t)
    require(all(bins),"empty HTTP interval")
    def p95(data):
        return round(sorted(data)[math.ceil(.95*len(data))-1]/1e6,3)
    return dict(verified_seconds=p.overlap,requests=len(latencies),bytes=len(latencies)*65536,
                p95_ms=p95(latencies),raw_count=len(rows),first_request=rows[0][0],last_end=rows[-1][1],
                windows=[(i*10,len(x),p95(x)) for i,x in enumerate(bins)])
