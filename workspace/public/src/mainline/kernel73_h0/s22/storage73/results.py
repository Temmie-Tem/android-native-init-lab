"""Replay paired VM observations after disposing of the guest disks."""
from paths73 import BASE,PRIVATE,OUT,IMAGE72,X,digest,check,pins
import hashlib
import json
import re
import sys
sys.path.append(str(BASE))
import audit
import proof
from profiles import MODEL
import refusals


def compare(version,full):
    root=PRIVATE/'home-server'/('run-'+version)
    image=IMAGE72 if version=='72' else digest(OUT/'Image')
    rows={}

    def receipt(mode):
        item=json.loads((root/(mode+'.json')).read_bytes())
        check(mode+' kernel',item['kernel_sha256'],image)
        check(mode+' outside_extent',item['outside_extent_unchanged'],True)
        console,=(p for p in root.glob(mode+'-*.log') if digest(p)==item['console_sha256'])
        rows[mode]=item
        return console.read_bytes()

    for name in ('init','cut','recover'):
        raw=receipt(name)
        proof.verify(name,raw,MODEL)
        if name=='cut':
            events=[json.loads(line) for line in (root/'watchdog.jsonl').read_bytes().splitlines()]
            check('watchdog',[e['data']['action'] for e in events if e.get('event')=='WATCHDOG'],['reset'])
            check('shutdown',[e['data']['reason'] for e in events if e.get('event')=='SHUTDOWN'],['guest-reset'])
        else:
            summary=re.findall(rb'GATE_CLOSED commands=(\d+) blocks=(\d+) flushes=(\d+) pending=0 denied=0',raw)
            check(name+' close',len(summary),1)
            print(version,name,'commands, blocks, flushes',*[int(n) for n in summary[0]])
    for name in refusals.CASES:
        refusals.verify(name,receipt(name))
        check(name+' unchanged',rows[name]['unchanged'],True)
    for name in ('station','resume'):
        proof.station(receipt(name),MODEL,resume=name=='resume')
        print(version,name,'blocks, flushes',rows[name]['blocks'],rows[name]['flushes'])
    if full:
        for name in ('heat-idle','heat-apt'):
            proof.heat(receipt(name),MODEL,name)
            check('priority',rows[name]['nice'],0)
            print(version,name,rows[name]['elapsed_ms'])
        print(version,'lease cases',len(audit.leases(root,image)))
        print(version,'publication cut points',len(audit.publications(root,image)))
    return rows


if __name__=='__main__':
    pins()
    a=(X/'commands72.log').read_bytes()
    b=(X/'commands73.log').read_bytes()
    check('commands',hashlib.sha256(b).hexdigest(),hashlib.sha256(a).hexdigest())
    check('transaction',a.rstrip().endswith(b'PASS 22 22 9'),True)
    full=sys.argv[1:]!=['core']
    old=compare('72',full)
    new=compare('73',full)
    for case in refusals.CASES:
        check(case,new[case]['check'],old[case]['check'])
    print('paired verification PASS')
