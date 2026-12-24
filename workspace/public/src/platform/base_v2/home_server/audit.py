"""Re-read normal publication, negative and station evidence before packaging."""
import hashlib
import json
import re
from pathlib import Path

import proof
from home_server import refusals
import shared


def expect(ok,name):
    if not ok:raise ValueError(f'check={name} measured=inconsistent limit=verified')


def publications(work,kernel):
    from publication import POINTS
    results={}
    for point in POINTS:
        name='new-'+point
        rec=json.loads((work/(name+'.json')).read_bytes())
        expect(rec['kernel']==kernel and rec['point']==point,'publication_kernel')
        lost=(work/(name+'.log')).read_bytes()
        expect(lost.count(('PUBLICATION_LOSS '+point+'\r\n').encode())==1 and b'PUBLICATION_LOGIN' not in lost,'loss_'+point)
        for k in (1,2):
            raw=(work/(name+str(k)+'.log')).read_bytes()
            row,=re.findall(rb'PUBLICATION_LOGIN first=(\d) replay=(\d) keys=(\d+)',raw)
            first,replay,keys=map(int,row)
            expect([first,replay,keys]==rec['results'][k-1] and keys>0 and replay==(k==1),name)
            if k==2 or point=='publish_parent':expect(not first,name+'_reuse')
            if k==1 and point not in ('publish','publish_parent'):expect(first,name+'_fresh')
            if k==1 and point not in ('generation','mkdir','midcopy','publish','publish_parent'):
                expect(b'VM STEP verified-A' in raw,name+'_rescue')
            expect(b'RAM_END good=1' in raw and b'GATE_CLOSED' in raw and b'pending=0 denied=0' in raw,name+'_gate')
        results[point]=rec
    expect(len({r['fixture'] for r in results.values()})==1,'one_publication_fixture')
    for point,reason in [('C_parent','selector_open'),('selector_parent','operator_open')]:
        expect(('RAM_FALLBACK check='+reason+' ').encode() in (work/('old-'+point+'1.log')).read_bytes(),reason)
    return results


def extra(work,kernel,model):
    checks={}
    for mode in ('test','offline','repair','repair-error',*(p for p in refusals.CASES if p not in ('spent','absent'))):
        receipt=json.loads((work/(mode+'.json')).read_bytes())
        raw=max(work.glob(mode+'-*.log')).read_bytes()
        if mode=='repair':
            raw=max(p for p in work.glob('repair-*.log') if p.stem[7:].isdigit()).read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        expect(receipt['kernel_sha256']==kernel and receipt['outside_extent_unchanged'] and
               receipt['console_sha256']==digest and receipt['mode']==mode,mode)
        if mode in refusals.CASES:refusals.verify(mode,raw)
        elif mode.startswith('repair'):proof.repair(raw,mode)
        else:proof.verify(mode,raw,model)
        checks[mode]=digest
    return checks


def leases(work,kernel):
    results={}
    for mode in ('withdraw-before','withdraw-apt','withdraw-idle','silent'):
        rec=json.loads((work/(mode+'.json')).read_bytes())
        log=max(work.glob(mode+'-*.log')).read_bytes()
        expect(rec['kernel_sha256']==kernel and rec['mode']==mode and rec['outside_extent_unchanged']
               and rec['console_sha256']==hashlib.sha256(log).hexdigest(),mode)
        proof.revocation(log,mode)
        results[mode]=rec
    return results


def image(ram):
    import honey_check
    honey_check.check(ram)
    from profiles import lease_policy
    for field in ('debian/server5_keys.py','init'):
        expect(lease_policy()['scope'].encode() in ram[field][0],'permit_scope_'+field)
    expect(b'permit %llu' in ram['g0q_ml030.ko'][0] and
           b'withdraw' in ram['g0q_ml030.ko'][0],'kernel_permit')
    from ipaddress import IPv4Address
    local=IPv4Address((127<<24)+1)
    ram_ssh=ram['debian/etc/ssh/sshd_config'][0].decode()
    rule=f'Match User lab Address {local} LocalAddress {local} LocalPort 2222'
    head,_,tail=ram_ssh.partition(rule+'\n')
    expect('/run/self.pub' not in head and
           b'/run/self.pub' not in ram['debian/etc/ssh/home.conf'][0] and
           tail.split()==('AuthorizedKeysFile /run/self.pub ForceCommand id -u '
                          'PermitTTY no DisableForwarding yes').split(),'probe_only')
    expect(b'DISK_ROOT parent=nullfs pinned=1' in ram['s7/manager'][0],'root_parent')
    expect(b'BOOT_RAM' not in ram['init'][0] and 'vm' not in ram,'no_vm_adapter')
    expect(b'AuthorizedKeysFile none' in ram['s7/config'][0] and
           b'Banner ' not in ram['s7/config'][0],'guest_ssh')
    expect(not any(line.strip().startswith(b'dpkg --configure') for line in ram['s7/start'][0].splitlines()),
           'no_auto_repair')
    for name,dest in [('banner.py','s7/banner.py'),('nettime.py','debian/nettime.py'),
                      ('journald.conf','debian/etc/systemd/journald.conf'),('journald.conf','s7/journal'),
                      ('retention.py','debian/opt/honeydispatch/retention.py')]:
        expect(ram[dest][0]==(shared.SHARED/name).read_bytes(),dest)
    expect(b'prune(' in ram['debian/opt/honeydispatch/honeypot/log_store.py'][0],'log_retention')
    expect(b'clock_settime' not in ram['debian/server1_admin.py'][0],'host_time_removed')
    units='debian/etc/systemd/system/'
    expect(b'hosts: files dns' in ram['debian/etc/nsswitch.conf'][0].splitlines(),'clock_dns')
    expect(b'Wants=s7-clock.service' in ram[units+'resident.target'][0],'network_time')
    expect([k for k,(data,*_) in ram.items() if k.startswith(units) and b'CAP_SYS_TIME' in data]==
           [units+'s7-clock.service'],'clock_capability')
    for key in ('init','s7/manager','s7/configure','s7/start'):
        expect(not any(x in ram[key][0] for x in (b'testpeer',b'simulate_late',b'HEAT_LATCH',b'PUBLICATION_LOSS',
                b'VM_EXPIRY',b'cut-spent',b'repair-error',b'fixture-ca',b'panic-test')),'fixture_'+key)
