"""Decode the two raw service samples offline. No device operations or authority."""
from pathlib import Path
import hashlib
import re
from mainline.s22plus_root_handoff_h0.pc_service_hold import battery_values


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def calibration():
    data = (Path(__file__).resolve().parents[5]/'private/outputs/s22plus-pc-power-h0-20261206/pc_power_calibration.h').read_bytes()
    require(hashlib.sha256(data).hexdigest()=='4596230590d7827d39938643f89e4a9f13212870af9874a2e357dc1ce20f35e8',
            'FYG8 temperature reference changed')
    return {int(a):int(b) for a,b in re.findall(rb'\{(-?\d+),(-?\d+)\}',data)}


def decode(raw, mode, steps):
    require(mode in ('wfi','deep') and type(steps) is int and 1 < steps <= 50, 'invalid experiment')
    require(0 < len(raw) < 3072 and re.fullmatch(rb'I1(?: (?:0|-?[1-9][0-9]{0,18})){5,103}\n',raw),
            'invalid I1 frame')
    numbers = list(map(int,raw.split()[1:]))
    selected,error,first,count,witnessed = numbers[:5]
    require(selected==int(mode=='deep') and 0<=error<=12 and 0<=count<=2 and 0<=witnessed<=7 and
            len(numbers)==5+49*count and 0<=first<steps, 'wrong mode, status, layout or pending restoration')
    if error:
        return dict(mode=mode,status='UNAVAILABLE',stage=error,recorded_samples=count,
                    last_meter_error=numbers[6+49*(count-1)] if error==10 and count else None)
    require(witnessed==(7 if selected else 3),'missing per-CPU wake witness')
    require(count==2 and first>0 and first+13<steps, 'missing measurement interval')
    samples=[]
    table=calibration()
    for pos in (5,54):
        ms,err,begin,end,processed,deci,soc,voltage,current=numbers[pos:pos+9]
        require(60000 <= ms <= begin <= end < 225000 and end-ms<=3000 and err==0 and
                table.get(processed)==deci and 0<deci<420 and
                all(0<=v<=65535 for v in (soc,voltage,current)), 'invalid meter sample')
        battery=battery_values(begin,end,processed,deci,soc,voltage,current)
        rows=[]
        for cpu in range(8):
            start=pos+9+cpu*5
            values=numbers[start:start+5]
            require(len(values)==5 and all(0<=n<=(ms+1000)*1000 for n in values), 'invalid counter')
            require(values[1]+values[3]<=(ms+1000)*1000, 'time exceeds uptime')
            if not selected:
                require(not any(values[2:]),'deep counter in WFI control')
            rows.append(values)
        samples.append(dict(ms=ms,battery=battery,cpus=rows))
    a,b=samples
    dt=b['ms']-a['ms']
    require(55000<=dt<=65000 and 55000<=b['battery']['started_ms']-a['battery']['started_ms']<=65000,
            'measurement duration differs')
    cpus=[]
    for cpu,(start,end) in enumerate(zip(a['cpus'],b['cpus'])):
        wc,wt,dc,dt_us,reject=[y-x for x,y in zip(start,end)]
        require(min(wc,wt,dc,dt_us,reject)>=0 and wt+dt_us<=(dt+1000)*1000, 'counter reset or time mismatch')
        cpus.append(dict(cpu=cpu,wfi_entries=wc,wfi_us=wt,deep_entries=dc,deep_us=dt_us,rejected=reject,
                         deep_percent=round(dt_us/(10*dt),3),entered=bool(dc and dt_us)))
    active=sum(c['entered'] for c in cpus)
    return dict(mode=mode,status='MEASURED',witness_flags=witnessed,first_step=first,duration_ms=dt,
                deep_cpus=active,deep_entries=sum(c['deep_entries'] for c in cpus),
                deep_core_time_percent=round(sum(c['deep_us'] for c in cpus)/(8*10*dt),3),
                rejected=sum(c['rejected'] for c in cpus),cpus=cpus,
                battery=[s['battery'] for s in samples])
