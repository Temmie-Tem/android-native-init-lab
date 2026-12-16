"""Optional local timing evidence, never a controller or a source of permission.

Only the two pre-bound logical ports' cached hub states are read. No USB transfer,
active enumeration, credential, listener, device handle or worker RPC.
"""
import argparse
import errno
import json
import os
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from attended import ROOT, m4, read, require, pin, verify, publish
from s22plus_native_records_v3 import clock, host_boot
import s22plus_mainline_access_v1 as access

NS = 10**9
STATES = {'not attached','attached','powered','reconnecting','unauthenticated',
          'default','addressed','configured','suspended'}
OUT = ROOT/"workspace/private/outputs/s22plus-v2-port-observations"


def port_file(topology):
    lane = access.target.lane
    require(topology in (lane.SOURCE_TOPOLOGY, lane.CANDIDATE_TOPOLOGY), "unexpected port")
    match = re.fullmatch(r"usb:([0-9]+)-([0-9]+(?:[.][0-9]+)*)", topology)
    require(match is not None, "bad topology")
    bus, path = match.groups()
    ids = path.split(".")
    parent = bus+"-"+".".join(ids[:-1]) if len(ids)>1 else "usb"+bus
    interface = (parent if len(ids)>1 else bus+"-0")+":1.0"
    return Path("/sys/bus/usb/devices")/interface/(parent+"-port"+ids[-1])/"state"


def sample(path):
    try:
        val = path.read_bytes()[:80].strip().decode('ascii',errors='replace')
    except OSError as exc:
        return "missing" if exc.errno==errno.ENOENT else "unreadable"
    return val if val in STATES else 'unrecognized'


def acquire(study):
    from s22plus_mainline_terminal_v1 import bundle
    version = m4.LINK[study]
    base = ROOT/version.owner
    bound = bundle(ROOT, base, current=True, approval=True)
    task = read(verify(bound["task"]))
    require(task['N']==m4.image_for(ROOT,version) and task['recovery_mode']=='attended'
            and task['operation_budget']==1, "wrong observation")
    directory = base/"task-1"
    lane = access.target.lane
    require(task["target"]["topology"] == lane.SOURCE_TOPOLOGY and
            lane.SOURCE_TOPOLOGY != lane.CANDIDATE_TOPOLOGY, "not the paired port")
    stock = port_file(lane.SOURCE_TOPOLOGY)
    candidate = port_file(lane.CANDIDATE_TOPOLOGY)
    grant_path = directory/"grant.json"
    deadline = clock()+60*NS
    while not grant_path.exists():
        require(clock()<deadline, "no grant observed")
        time.sleep(.1)
    grant = pin(grant_path)
    g = read(verify(grant))
    now = clock()
    require(g['host_boot']==host_boot() and g['task']==bound['task'] and
            g['opened_ns']<=now<g['opened_ns']+45*NS and not (directory/'closed.json').exists(),
            'old or foreign task')
    end = min(g['opened_ns']+240*NS,g['deadline_ns'])
    OUT.mkdir(mode=0o700,exist_ok=True)
    dest = OUT/bound['task']['sha256']
    require(dest.resolve()==dest, "indirect evidence folder")
    dest.mkdir(mode=0o700)
    publish(dest/'source.json', dict(task=bound['task'],grant=grant,study=study,host_boot=g['host_boot'],
                                     deadline=end,source=pin(Path(__file__).resolve())))
    stream = dest/'port.jsonl'
    with stream.open('xb',buffering=0) as out:
        for seq in range(4801):
            t = clock()
            if t>=end or (directory/'closed.json').exists():
                break
            raw = json.dumps([seq,t,sample(stock),sample(candidate),clock()]).encode()+b'\n'
            require(out.write(raw)==len(raw), 'short trace write')
            time.sleep(.05)
        os.fsync(out.fileno())
    publish(dest/'end.json',dict(stream=pin(stream),source=pin(dest/'source.json'),end_ns=clock()))
    print('Host observation ended. No device action.')


def port_summary(rows, begin, end):
    """Stock transitions are a control, never an identification of the peer."""
    require(0 <= begin < end and len(rows) <= 4801, "bad interval")
    valid = STATES | {"missing", "unreadable", "unrecognized"}
    stock, candidate = [], []
    previous = None
    last = begin
    gaps = []
    for i, (seq, a, source, target, b) in enumerate(rows):
        require(type(seq) is int and seq == i and type(a) is int and type(b) is int
                and a <= b and (previous is None or previous <= a)
                and source in valid and target in valid, "bad host sample")
        previous = b
        if a >= begin and b <= end:
            gaps.append(b-last)
            last = b
            for state, history in ((source, stock), (target, candidate)):
                if not history or history[-1][1] != state:
                    history.append((round((a-begin)/1e6, 2), state))
    return dict(samples=len(gaps), max_gap_ms=round(max([*gaps, end-last])/1e6, 2),
                stock_changes_ms=stock, candidate_changes_ms=candidate,
                stock_control=any(s == 'configured' for _, s in stock)
                and any(s == 'not attached' for _, s in stock))


def census(handle, manifest):
    # Keep the production parser authoritative. Classify only observations.
    try:
        found=access.endpoint(handle,manifest)
    except ValueError as exc:
        if str(exc)=='wrong USB device on the bound path':
            return 'DESCRIPTOR_MISMATCH'
        if str(exc)=='NCM interface identity differs':
            return 'INTERFACE_MISMATCH'
        return 'INVALID_OR_INCOMPLETE'
    if found:
        return 'NCM_MATCH'
    raw=access.raw.read_stdout(handle,maximum=access.MAX_SYSFS)
    return 'PORT_ABSENT' if json.loads(raw.splitlines()[1])['errno']==errno.ENOENT else 'DESCRIPTOR_ONLY'


def route_summary(folder, value, task_pin, op, g):
    """Signed guest evidence exists only if an authenticated peer got through."""
    owner=read(folder/'owner.json')
    require(owner['runner_task']==task_pin and owner['grant']==op['grant'] and
            owner['operation']==pin(folder.parent.parent/'operation.json') and
            owner['host_boot']==g['host_boot'] and owner['station_start']=='USB1',
            'wrong host observation')
    if not (folder/'start-permit.json').is_file():
        return None
    return signed_route(folder, value, owner, read(folder/'start-permit.json'))


def signed_route(folder, value, owner, permit):
    from cryptography import x509
    from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature,admit_route
    from mainline.s22plus_canary_h0.max77705_route_record import decode
    from cryptography.hazmat.primitives import hashes
    import uuid
    hello=verify(permit['hello'])
    require(hello.parent==folder and owner['from_ns']<=permit['at']<owner['last_permit_ns'],
            'foreign start receipt')
    cert=x509.load_pem_x509_certificate(verify(value['credentials']['server.crt']).read_bytes())
    require(owner['server_sha256']==cert.fingerprint(hashes.SHA256()).hex()
            and owner['from_ns']<=read(hello)['at']<=permit['at'],'wrong peer or hello time')
    raw=bytes.fromhex(read(hello)['hello'])
    require(len(raw)>973 and len(raw)==973+raw[972] and raw[:40]==b'W12HEL01'+verify(value['binding']).read_bytes()
            and raw[8:40].hex()==permit['task']==owner['task'] and any(raw[40:72]) and any(raw[72:104])
            and raw[104:140].decode('ascii')==permit['boot']==str(uuid.UUID(permit['boot']))
            and owner['image']==permit['image']==value['runtime_sources']['initramfs']['sha256']
            and hello.name=='hello-'+raw[40:72].hex()+'.json', 'wrong authenticated hello')
    record=dict(raw=raw[140:972].hex(),signature=raw[973:].hex(),boot_id=permit['boot'],
                nonce=raw[40:72].hex(),peer=cert.fingerprint(hashes.SHA256()).hex())
    verify_route_signature(cert,record)
    admit_route(record)
    decoded=decode(raw[140:972],before_client=True)
    return dict(last_udc=decoded['udc_last'], events=[dict(ms=x['t_ms'],state=x['udc'])
                for x in decoded['events'] if x['udc'] is not None],elapsed_ms=decoded['elapsed_ms'])


def summary(study):
    version=m4.BRIDGE[study]
    base=ROOT/version.owner/'task-1'
    closed=read(base/'closed.json')
    task_pin=pin(base/'task.json')
    require(closed['task']==task_pin and closed['operation']==pin(base/'operation-0001/operation.json')
            and read(verify(task_pin))['N']==m4.image_for(ROOT,version),'foreign completed task')
    op=read(verify(closed['operation']))
    require(op['task']==task_pin and op['grant']==closed['grant'] and
            op['N']==read(verify(task_pin))['N'], 'not the original operation')
    g=read(verify(closed['grant']))
    require(g['task']==task_pin,'grant mix')
    value=read(verify(op['N']['qualification']))
    plan=dict(candidate_id=version.ap,network=value['network'],port=value['port'])
    folder=base/'operation-0001/io-mainline-evidence'
    index={row['receipt']['path']:row['receipt'] for row in read(verify(closed['raw_captures']))['captures']}
    samples=[]
    for path in sorted((folder/'network-W').glob('usb-*.capture.json')):
        require(pin(path)==index.get(str(path)),'foreign endpoint record')
        h=access.raw.load_handle(path)
        state=census(h,plan)
        samples.append(state)
    witness=folder/'watchdog'
    result=dict(study=study, samples={s:samples.count(s) for s in sorted(set(samples))},
                signed_route=None, port_history=None, authority=False)
    if (witness/'owner.json').exists():
        result['signed_route']=route_summary(witness,value,task_pin,op,g)
    dest=OUT/task_pin['sha256']
    if (dest/'end.json').is_file():
        end=read(dest/'end.json')
        origin=read(verify(end['source']))
        require(end['source']==pin(dest/'source.json') and origin['task']==task_pin and
                origin['grant']==closed['grant'] and origin['study']==study and
                origin['source']==pin(Path(__file__).resolve()) and
                origin['host_boot']==g['host_boot'] and end['stream']==pin(dest/'port.jsonl'),
                'not this run')
        rows=[json.loads(line) for line in verify(end['stream']).read_bytes().splitlines()]
        require(all(g['opened_ns']<=r[1]<origin['deadline'] for r in rows)
                and origin['deadline']==min(g['deadline_ns'], g['opened_ns']+240*NS),
                'trace outside observation window')
        window=read(verify(closed['canonical_timeline']))['events']
        limits={row['event']:row['seconds'] for row in window}
        begin=limits.get('candidate_flash_done')
        stop=limits.get('rollback_flash_start')
        if begin is not None and stop is not None:
            result['port_history']=port_summary(rows,g['opened_ns']+round(begin*NS),g['opened_ns']+round(stop*NS))
    return result


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("sample","report"))
    parser.add_argument("--study",required=True)
    args=parser.parse_args()
    if args.mode=="sample":
        acquire(args.study)
    else:
        print(json.dumps(summary(args.study),sort_keys=True))
