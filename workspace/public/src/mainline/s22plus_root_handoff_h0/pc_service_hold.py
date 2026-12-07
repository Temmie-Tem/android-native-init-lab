"""Same-boot, on-link service probes with fresh FYG8 battery samples."""
import re
import time
from s22plus_native_records_v3 import clock, publish, read, require, verify
from . import apt_wire as wire
from .apt_http import get_once, verify_response
from .local_service_reboot import ssh_read

UNAVAILABLE = re.compile(rb'POWER-ERROR ([0-9]|[1-5][0-9]|60) ([0-6]) (-[1-9][0-9]{0,3})\n')
SAMPLE = re.compile(rb'POWER ([0-9]|[1-5][0-9]|60) ([0-9]{1,6}|[1-9][0-9]{6}) ([0-9]{1,6}|[1-9][0-9]{6}) (-?[0-9]{1,7}) (-?[0-9]{1,4}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5})\n')


def decode(line, slot, stamp, table):
    failure = UNAVAILABLE.fullmatch(line)
    if failure:
        ordinal, stage, error = map(int,failure.groups())
        require(ordinal==slot and error>=-4095,'invalid power failure')
        return dict(status='UNAVAILABLE',stage=stage,errno=error)
    result = SAMPLE.fullmatch(line)
    require(result is not None,'missing or malformed power sample')
    ordinal,begun,end,processed,deci,soc,voltage,current=map(int,result.groups())
    require(ordinal==slot and 60000<=begun<=end<=stamp and end-begun<=3000 and stamp-end<=3000 and
            table.get(processed)==deci and max(soc,voltage,current)<=65535,'wrong power sample identity or time')
    return battery_values(begun,end,processed,deci,soc,voltage,current)


def battery_values(begun,end,processed,deci,soc,voltage,current):
    """Convert an already-validated FYG8 ADC and gauge sample."""
    uv=voltage*625//8
    require(2000000<=uv<=5000000,'out-of-range gauge voltage')
    signed=current if current<32768 else current-65536
    ua=(1 if signed>=0 else -1)*(abs(signed)*15625*5//100)
    return dict(status='OBSERVED' if 0<deci<420 else 'THERMAL_STOP',started_ms=begun,ended_ms=end,
                processed=processed,battery_deci_c=deci,soc_raw=soc,soc_permille=min(1000,soc*10//256),
                voltage_raw=voltage,voltage_uv=uv,current_raw=current,current_ua=ua)



def ten_minute_trend(samples):
    """Describe the final three measured minutes and all eleven current readings."""
    require(len(samples)==11 and [s['slot'] for s in samples]==list(range(11)) and
            all(s['power']['status']=='OBSERVED' for s in samples), 'incomplete ten-minute battery series')
    tail = samples[-4:]
    temperatures = [s['power']['battery_deci_c'] for s in tail]
    currents = [s['power']['current_ua'] for s in samples]
    return dict(late_from_slot=tail[0]['slot'], late_to_slot=tail[-1]['slot'],
                late_span_ms=tail[-1]['guest_ms']-tail[0]['guest_ms'],
                late_temperatures_deci_c=temperatures, late_delta_deci_c=temperatures[-1]-temperatures[0],
                late_range_deci_c=max(temperatures)-min(temperatures),
                charging_samples=sum(i>0 for i in currents), zero_current_samples=currents.count(0),
                discharging_samples=sum(i<0 for i in currents))


def service_temperature_trend(samples, minutes):
    """Summarize the observed tail; thermal classification is independent of service success."""
    require(minutes in (30,60) and len(samples)==minutes+1 and [s['slot'] for s in samples]==list(range(minutes+1)) and
            all(s['power']['status']=='OBSERVED' for s in samples), 'incomplete battery series')
    temps=[s['power']['battery_deci_c'] for s in samples]
    currents=[s['power']['current_ua'] for s in samples]
    stable=None
    for slot in range(minutes-9):
        tail=temps[slot:]
        if (samples[-1]['guest_ms']-samples[slot]['guest_ms']>=600000 and
                max(tail)-min(tail)<=5 and abs(sum(tail[-3:])-sum(tail[:3]))<=6):
            stable=dict(from_slot=slot, to_slot=minutes, min_deci_c=min(tail), max_deci_c=max(tail))
            break
    return dict(plateau=stable, last_ten_minute_samples_deci_c=temps[-11:],
                late_delta_deci_c=temps[-1]-temps[-11], late_span_ms=samples[-1]['guest_ms']-samples[-11]['guest_ms'],
                charging_samples=sum(v>0 for v in currents), zero_current_samples=currents.count(0),
                discharging_samples=sum(v<0 for v in currents))


def thirty_minute_trend(samples):
    return service_temperature_trend(samples, 30)


def collect(folder,receive,reply,guard,until,plan,value,boot,station,ms,tree,block,app,expected,identity,*,ten_minutes=False,minutes=None,supply=False,panel_off=False):
    calibration=verify(value['power_calibration'])
    table=dict(tuple(map(int,line.split())) for line in calibration.read_bytes().splitlines())
    require(len(table)==13769,'wrong FYG8 calibration')
    samples=[]
    if minutes is None:
        minutes = 10 if ten_minutes else 3
    require(minutes in (3,10,30,60) and (not ten_minutes or minutes==10), 'invalid service interval')
    require(not (supply and panel_off), 'one display observer per boot')
    if supply:
        from . import panel_supply
        require(minutes==3, 'wrong supply observer budget')
    if panel_off:
        # True: the current PANELOFF3 decoder; 'v1': the retained r2 PANELOFF2 decoder for the closed PC_PANEL_OFF run.
        require(panel_off in (True,'v1'), 'unknown panel-off decoder')
        if panel_off == 'v1':
            from . import panel_off_v1 as display_off
        else:
            from . import panel_off as display_off
        require(minutes==3, 'wrong panel-off budget')
    last_slot=1 if supply or panel_off else minutes
    interval=last_slot*60
    stamp_limit,release_limit={3:(490000,540000),10:(760000,805000),30:(1960000,2005000),60:(3760000,3805000)}[minutes]
    for slot in range(last_slot+1):
        name='service-'+str(slot)
        row,pkt,who,nonce,data=receive(name,wire.HTTP)
        stamp,root_hash,content,uid,gid,inode=wire.WEB.unpack(data)
        require(who==boot and row['station']==station and ms<=stamp<stamp_limit and
                (root_hash,content,uid,gid,inode)==(tree,app,33,33,value['init_inode']),'wrong service identity')
        if samples:
            require(55000<=stamp-samples[-1]['guest_ms']<=65000,'service slot cadence changed')
        path=folder/('sample-'+str(slot))
        if guard:
            guard();path.mkdir(mode=0o700)
            if slot==last_slot:
                wait=(samples[0]['host_ns']+interval*1_000_000_000-clock())/1e9
                require(wait<7,'final slot too early')
                if wait>0:time.sleep(wait)
                guard()
            publish(path/'http-get-intent.json',dict(boot=boot.hex(),lease=station,sha256=app.hex()))
            get_once(plan,station,expected,min(until,clock()+12_000_000_000)/1e9,guard,
                     lambda capture:publish(path/'http-response.json',capture))
        require(read(path/'http-get-intent.json')==dict(boot=boot.hex(),lease=station,sha256=app.hex()),'wrong HTTP intent')
        capture=read(path/'http-response.json')
        require(capture['complete'],'partial HTTP reply')
        http=verify_response(bytes.fromhex(capture['raw']),expected)
        def battery(line):
            if panel_off:
                sample,separator,raw=line.partition(b'\n')
                require(bool(separator),'missing panel-off reader suffix')
                power=decode(sample+separator,slot,stamp,table)
                return dict(power,**{display_off.FIELD:display_off.decode(raw,slot)})
            if not supply:
                return decode(line,slot,stamp,table)
            sample,separator,raw=line.partition(b'\n')
            require(bool(separator),'missing supply reader suffix')
            power=decode(sample+separator,slot,stamp,table)
            return dict(power,display_supply=panel_supply.decode(raw,slot))
        host_key,finished,power=ssh_read(path,plan,value['installed_ssh'],station,nonce,boot,expected,until,guard,
                                         power_decoder=battery)
        require(row['at']<=finished<until,'SSH sample outside active exchange')
        stop=power['status']!='OBSERVED'
        reply(name,row,pkt,b'D' if stop else b'S')
        require(finished<=read(folder/(name+'-send-intent.json'))['at'],'reply predates service measurement')
        samples.append(dict(slot=slot,guest_ms=stamp,host_ns=finished,http=http,ssh_uid=1000,
                            ssh_host_pub_sha256=host_key,power=power))
        if stop:break
    row,pkt,who,nonce,data=receive('release',wire.RELEASE)
    require(who==boot and row['station']==station,'foreign release')
    wire.released(data,b'B',identity,block,app,tree,stamp,0,before_ms=release_limit)
    reply('release',row,pkt,b'D')
    measured=len(samples)==last_slot+1 and all(s['power']['status']=='OBSERVED' for s in samples)
    if measured:
        require(samples[-1]['host_ns']-samples[0]['host_ns']>=interval*1_000_000_000 and
                samples[-1]['guest_ms']-samples[0]['guest_ms']>=interval*1000,'full interval not observed')
    status=f'PC_USB_SERVICE_POWER_{interval}S' if measured else 'NO_PROOF'
    if supply:
        status=panel_supply.STATUS if measured and samples[-1]['power']['display_supply']['status']=='OBSERVED' else 'NO_PROOF'
    if panel_off:
        status=(display_off.STATUS if measured and
                samples[-1]['power'][display_off.FIELD]['status']=='OFF_SEQUENCE_COMPLETED' else 'NO_PROOF')
    return dict(status=status,service_boot=boot.hex(),
                samples=samples,http=http,post_tree=tree.hex(),post_block=block.hex(),write_commands=0,write_blocks=0)
