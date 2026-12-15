"""Read-only V2 LAN diagnostics. A USB session says nothing about LAN liveness."""
from pathlib import Path
import hashlib
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from baseline import SRC, require, read, verify, pin
from mainline.s22plus_wdt_h0.session import sustain

PHASES = ('first-ssh','prepare','between','flush','finalize','bind','connect','peer','send','first-byte',
          'headers','body','eof','validate','record')


def failure(res):
    stage = res.get('failure')
    if stage is None:
        return 'unknown'
    phase=stage['phase']
    require(phase in PHASES and type(stage['at']) is int and stage['at']<=res['ended'], 'bad failure stage')
    if phase not in PHASES[:5]:
        n=stage['sequence']
        require(type(n) is int and n==res['count']+1 and
                all(type(stage[k]) is int for k in ('wire_bytes','body_bytes','start')) and
                0<=stage['body_bytes']<=stage['wire_bytes']<=sustain.SIZE+4097, 'bad failed request')
        stamps=[stage[k] for k in ('start','connected','sent','first_byte','last_byte','ended','at') if k in stage]
        require(all(type(x) is int for x in stamps) and stamps==sorted(stamps),'nonmonotonic request')
        if phase=='connect':
            require('connected' not in stage and not stage['wire_bytes'],'invalid connect failure')
        if phase in ('first-byte','headers','body','eof'):
            require('connected' in stage and 'sent' in stage and
                    (phase=='first-byte')==(stage['wire_bytes']==0),'invalid response stage')
        if phase=='body':
            require(stage['body_bytes']<sustain.SIZE,'complete body')
        if phase=='eof':
            require(stage['body_bytes']>=sustain.SIZE,'short body')
    return phase


def classify(folder, cpu, refs=None):
    """Only authenticated, complete 180s observations can produce a throughput."""
    def get(name):
        return read(folder/name)
    if refs is not None:
        for name in ('lan-intent.json','lan-result.json'):
            present=(folder/name).exists()
            require((name in refs)==present and (not present or refs[name]==pin(folder/name)),
                    'LAN receipt mismatch')
    if not (folder/'lan-result.json').is_file():
        return dict(status='MISSING',mbps=None)
    permit=get('consumed.json')
    sw=get('switch-consumed.json')
    row=get('lan-result.json')
    start=get('perf-start.json')
    require(permit['boot']==sw['boot'] and permit['task']==sw['task'] and permit['image']==sw['image']
            and row['context']==permit['context']==start['context'] and row['step']==start['step']==cpu['first_step']+1
            and row['status'] in ('INCOMPLETE','ENDED') and type(row['count']) is int
            and 0<=row['count']<=65536 and cpu['status']=='MEASURED' and cpu['case']=='lan180',
            'LAN identity mismatch')
    if not (folder/'lan-intent.json').is_file():
        require(not row['count'] and row['status']=='INCOMPLETE','unbound LAN request')
        return dict(status='NO_REQUEST_EVIDENCE',phase=failure(row),mbps=None)
    req=get('lan-intent.json')
    expected=hashlib.sha256(permit['boot'].encode()+b'\n'+b'Z'*(sustain.SIZE-37)).digest()
    require(req['step']==row['step'] and req['context']==permit['context'] and req['image']==permit['image']
            and req['peer']==[read(verify(sw['received']))['station'],8080] and req['expected']==expected.hex()
            and req['seconds']==180 and row['response_bytes']==req['response_bytes']==sustain.SIZE
            and row['min_period_ns']==req['min_period_ns']==0,'LAN binding mismatch')
    if (folder/'owner.json').exists():
        owner=get('owner.json')
        require(owner['image']==req['image'] and all(owner['wifi'][k]==req[k]
                for k in ('local','interface','ifindex')), 'LAN interface mismatch')
    if row['status']=='ENDED':
        require(not (set(row) & {'failure','error','completed_sha256'}),'contradictory outcome')
        return dict(status='MEASURED',**sustain.lan(folder,cpu))
    result=dict(status='INCOMPLETE',phase=failure(row),error=row.get('error'),mbps=None,completed=row['count'])
    path=folder/'lan-samples.bin'
    if not path.exists():
        return dict(result,partial='missing')
    length=row['count']*sustain.WIRE.size
    require(path.resolve()==path and path.is_file() and path.stat().st_size==length,'partial LAN length')
    body=path.read_bytes()
    require(len(body)==length,'partial LAN size changed')
    if 'failure' in row:
        require(hashlib.sha256(body).hexdigest()==row['completed_sha256'],'partial LAN hash')
    last=get(f"step-{row['step']:02x}.json")['at']
    for sent,connected,ended,port,digest in sustain.WIRE.iter_unpack(body):
        require(last<=sent<connected<ended<sent+2*sustain.NS and 0<port<=65535
                and digest==expected,'partial LAN rows')
        last=ended
    require(last<=row.get('failure',{}).get('start',row['ended'])<=row['ended'],'partial LAN order')
    return dict(result,partial='verified' if 'failure' in row else 'legacy-unpinned')
