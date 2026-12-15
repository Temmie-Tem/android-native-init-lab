"""Read-only rederivation. VM return request, controller receipt and telemetry are separate facts."""
import json
import re
from common import (HEADER, HERE, HEX, NS, Observer, ROLES, SCOPE, SIZE, STALE, encode,
                    fingerprint, load, machine, read, require, sha)
from study import CUTS, HOME, describe, versions

GUARD = {'frozen','control-loss','common-loss'}
MISSING = GUARD | {'late-close','missing-final'}
DIAGNOSTIC = CUTS | {'eof'}


def diagnose(reader, now, body, request):
    if reader.degraded or not reader.last or not 0 <= now-reader.last < STALE or body >= SIZE:
        return 'unknown'
    points = [s for at, s in reader.ring if 0 <= now-at <= 2200000000 and
              s['tcp_valid'] and 1 <= s['request'] <= 8 and s['request']==request and s['state'] == 1]
    if len(points) < 2 or points[-1]['sampled']-points[0]['sampled'] < 400:
        return 'unknown'
    # A write is not a network delivery. TCP ACKs include the HTTP header.
    a, b = points[0], points[-1]
    boundary = body+len(HEADER)
    if b['written'] > boundary and b['acked'] <= boundary and b['unacked'] and b['retrans'] > a['retrans']:
        return 'downstream-stall-pattern'
    if a['sampled'] < b['sampled'] and all(s['written'] == boundary == s['acked'] and
           not (s['unacked'] or s['notsent'] or s['probes'] or s['retrans']) for s in points):
        return 'sender-stall-pattern'
    return 'unknown'


def times(serial, unit, run):
    lines = serial.replace(b'\r\n',b'\n').decode('ascii').splitlines()
    entries = []
    for row in lines:
        match = re.fullmatch(r'OBS1 ([0-9]{1,6}) ([A-Za-z0-9_ ]{1,90})',row)
        require(match,'invalid serial')
        entries.append((int(match[1]),match[2]))
    require(entries and all(b[0]>=a[0] for a,b in zip(entries,entries[1:])), 'guest time')
    boot = entries[0][1].split()[-1]
    require(HEX.fullmatch(boot) and entries[0][1]==f'START {run} {boot}', 'boot identity')
    ticks = [(t,key) for t,key in entries if key.startswith('ACK ')]
    require(ticks and [k for _,k in ticks]==[f'ACK {i}' for i in range(len(ticks))]
            and ticks[0]==entries[1], 'discontinuous control')
    gaps = [b[0]-a[0] for a,b in zip(ticks,ticks[1:])]
    require(all(4500<=v<=5600 for v in gaps), 'control cadence')
    case = unit['case']
    events = [(t,k) for t,k in entries[1:] if not k.startswith('ACK ')]
    want = 'CANCEL' if case in DIAGNOSTIC else 'NORMAL'
    if case in GUARD:
        keys = ['CONTROL_LOST','GUARD_EXPIRED']
        if case=='frozen':
            keys = ['CANCEL','CLEANUP_TIMEOUT',*keys]
        require([k for t,k in events]==keys and 31900<=events[-1][0]-ticks[-1][0]<=33000
                and ticks[-1][0]<=events[-2][0], 'guard or cleanup not proved')
        if case=='frozen':
            require(1990<=events[1][0]-events[0][0]<=2450,'cleanup deadline')
    else:
        last = 'NO_FINAL' if case=='missing-final' else 'FINAL_SENT'
        require([k for t,k in events]==[want,'QUIESCED','VM_SEAL','VM_D_REQUEST',last]
                and 0<=events[3][0]-events[0][0]<=2000 and ticks[-1][0]<=events[3][0],
                'improper teardown')
        if want=='NORMAL':
            require(abs(events[0][0]-ticks[0][0]-unit['seconds']*1000)<600,'wrong duration')
        else:
            require(events[0][0]-ticks[0][0]<unit['seconds']*1000,'not early')
    return boot, ticks, dict((k,t) for t,k in events), gaps


def journal(raw, unit, launch, end, boot, ticks, events):
    case, run, request = unit['case'], unit['run'], unit['request']
    expected_roles = set(ROLES) - ({'observe'} if case=='disabled' else set())
    reader = Observer()
    bound = set()
    rows = []
    controls = []
    prefix = bytearray()
    marker = sent = final = pre_hash = None
    stale = lost = lan_cut = usb_cut = False
    hypothesis = 'unknown'
    last = launch['opened']
    before = []
    frames = event_count = 0
    for line in raw.splitlines(keepends=True):
        require(0<len(line)<=1024, 'journal bound')
        item = json.loads(line)
        require(type(item) is list and len(item)==3 and line==encode(item), 'journal encoding')
        at, key, v = item
        require(type(at) is int and last<at<=end and type(key) is str,'invalid host clock')
        last = at
        if marker is None:
            prefix.extend(line)
        if key=='bind':
            role = v[0]
            require(role in expected_roles-bound and v==[role,run,boot,launch['pins'][role]],'wrong mTLS role')
            bound.add(role)
        elif key=='obs':
            require('observe' in bound and type(v) is str and not stale,'observer session')
            frames += 1
            reader.receive(v.encode(),at)
            event_count += int(reader.ring[-1][1]['event']>0)
        elif key in ('observer-unavailable','observer-rejected'):
            require((key=='observer-rejected')==(case=='invalid'),'unexpected diagnostic rejection')
            require('observe' in bound and not stale and type(v) is int and v==reader.seq,'observer loss evidence')
            stale = True
        elif key=='cont':
            require('control' in bound and not lost and final is None and type(v) is int
                    and v==len(controls),'control receipt')
            controls.append(at)
        elif key=='control-lost':
            # On an injected close the host stops inside the turn before advancing i.
            expected = len(controls)-int(case in ('control-loss','late-close'))
            require(controls and not lost and final is None and type(v) is int and v==expected,'loss order')
            lost = True
        elif key=='drop-lan':
            require(case=='blackhole' and len(rows)==request-1 and not lan_cut and v==unit['cut'],'LAN cut')
            lan_cut = at
        elif key=='drop-usb':
            require(case=='common-loss' and len(rows)==request and not usb_cut and v==1,'USB cut')
            usb_cut = at
        elif key=='http':
            i,n,a,b,status = v
            require({'work','control'}<=bound and controls and all(type(x) is int for x in (i,n,a,b))
                    and i==len(rows)+1<=request and (rows[-1][3] if rows else controls[0])<=a<b<=at,
                    'request identity')
            if i==request and case in DIAGNOSTIC:
                require(status=='timeout' and n==unit['cut'] and 2*NS<=b-a<2500000000,'wrong timeout')
            else:
                require(n==SIZE and status=='ok' and b-a<2*NS,'incomplete response')
            rows.append(v)
        elif key=='pre-abort':
            require(case in DIAGNOSTIC and marker is None and len(rows)==request and
                    encode(v)==encode([request,rows[-1][1],frames]) and not lost and final is None,
                    'wrong pre-abort point')
            marker = at
            pre_hash = sha(prefix)
            if not stale:
                hypothesis = diagnose(reader,at,rows[-1][1],request)
            before = [f for ts,f in reader.ring if f['request']==request and f['tcp_valid']]
        elif key=='sent':
            require(marker and not sent and final is None and type(v) is int and v==request and
                    at-rows[-1][3]<=250000000,'late or repeated cancellation')
            sent = at
        elif key=='final':
            mode = 'CANCEL' if case in DIAGNOSTIC else 'NORMAL'
            require(not final and not lost and controls and len(rows)==request and
                    (mode=='NORMAL' or sent) and v==f'FINAL {len(ticks)-1} {mode}\n','wrong terminal')
            final=at
        else:
            raise ValueError('unknown journal event')
    require(bound==expected_roles and len(rows)==request and len(controls)==len(ticks)
            and bool(lan_cut)==(case=='blackhole') and bool(usb_cut)==(case=='common-loss')
            and bool(sent)==(case in DIAGNOSTIC) and bool(lost)==(case in MISSING)
            and bool(final)==(case not in MISSING), 'incomplete or contradictory evidence')
    if lan_cut:
        require(rows[-1][2]<lan_cut<rows[-1][3],'cut outside failing GET')
    if case=='collision':
        require(len(controls)>=2 and abs(controls[1]-sent)<500000000,'no collision')
    if case=='flood':
        require(3<=event_count<=4,'missing pressure evidence')
    if case=='normal' and unit['seconds']>=34:
        require(0<len(reader.ring)<frames and reader.last-reader.ring[0][0]<=30*NS,'ring did not wrap')
    witness = final or end
    silent = not reader.last or witness-reader.last>=STALE
    observed = 'disabled' if case=='disabled' else 'unknown' if silent or stale or reader.degraded else 'fresh'
    if case=='invalid':
        require(stale and frames==1,'missing invalid frame check')
    if case in ('observer-loss','common-loss','invalid'):
        require(observed=='unknown', 'stale telemetry called fresh')
    if case=='control-loss':
        require(not silent and reader.seq>10, 'observer did not outlive control')
    if case in ('normal','flood'):
        require(observed=='fresh', 'no live observer')
    want = {'sender':'sender-stall-pattern','blackhole':'downstream-stall-pattern'}.get(case)
    if want:
        require(hypothesis==want,'ambiguous or wrong transport pattern')
    samples = [s for _,s in reader.ring]
    worker = 'unknown' if observed!='fresh' else 'sampled' if samples[-1]['sampled'] else 'silent'
    if case=='frozen':
        require(worker=='silent','observer liveness cannot substitute for a worker sample')
    return dict(worker=worker,event_count=event_count,receipt='received' if final else 'unknown',observation=observed,frames=frames,
                retained=len(reader.ring),diagnosis=hypothesis,control=len(controls),
                prefix_sha256=pre_hash,body_bytes=rows[-1][1],http=rows[-1][-1],
                cancellation_ms=round((sent-rows[-1][3])/1e6,3) if sent else None,
                receipt_ms=round((final-rows[-1][3])/1e6,3) if final and sent else None,
                tcp_before=[{k:s[k] for k in ('seq','written','acked','unacked','notsent','retrans')}
                            for s in before[-3:]])


def unit_result(folder, unit, meta):
    spec, launch, exited, closed = (read(folder/(s+'.json')) for s in ('intent','launch','exit','closed'))
    require(HEX.fullmatch(spec['run']) and encode(spec)==encode(dict(unit,run=spec['run'],
                assets=meta['assets'],binary=meta['binary'],study=fingerprint(meta)))
            and closed==dict(intent=fingerprint(spec),launch=fingerprint(launch),end=fingerprint(exited)),
            'wrong launch identity')
    require(set(launch)==set(SCOPE)|{'run','pins','image','opened'} and
            encode({k:launch[k] for k in SCOPE})==encode(SCOPE) and launch['run']==spec['run'] and
            set(launch['pins'])==set(ROLES) and len(set(launch['pins'].values()))==3 and
            all(re.fullmatch('[a-f0-9]{64}',v) for v in [launch['image'],*launch['pins'].values()]),
            'role pins')
    serial = load(folder/'serial.log',65536)
    stream = load(folder/'stream.jsonl',512<<10)
    require(encode(exited)==encode(dict(code=0,end=exited['end'],serial=sha(serial),stream=sha(stream)))
            and type(exited['end']) is type(launch['opened']) is int and
            0<exited['end']-launch['opened']<=63*NS, 'VM evidence or time bound')
    boot,ticks,events,gaps = times(serial,spec,spec['run'])
    facts = journal(stream,spec,launch,exited['end'],boot,ticks,events)
    return dict(facts,raw=fingerprint(closed),terminal=list(events)[-1],gaps_ms=gaps,
                guard_ms=events['GUARD_EXPIRED']-ticks[-1][0] if 'GUARD_EXPIRED' in events else None,
                cleanup_ms=events['VM_D_REQUEST']-events['CANCEL'] if 'VM_D_REQUEST' in events and
                'CANCEL' in events else None), (boot,spec['run'],*launch['pins'].values())


def status(root):
    meta = read(root/'manifest.json')
    return dict(SCOPE,name=root.name,units={u['id']:'recorded' if (root/u['id']/'closed.json').is_file()
                else 'unresolved' if (root/u['id']).exists() else 'not started' for u in meta['study']['cases']})


def verify(root):
    meta = read(root/'manifest.json')
    manifest = describe(read(root/'recipe.json'))
    require(encode(meta)==encode(dict(name=root.name,study=manifest,assets=machine.assets(HOME),
            binary=sha(load(root/'init',16<<20)),nonce=meta['nonce'])) and
            HEX.fullmatch(meta['nonce']), 'study or runtime changed')
    results = {}
    seen = set()
    for unit in manifest['cases']:
        name = unit['id']
        facts,keys = unit_result(root/name,unit,meta)
        require(len(set(keys))==len(keys) and not seen.intersection(keys),'identity reused')
        seen.update(keys)
        results[name] = facts
    return dict(SCOPE,study=fingerprint(meta),producer=versions(),checker=sha(load(HERE/'verify.py')),
                verified=True,units=results)
