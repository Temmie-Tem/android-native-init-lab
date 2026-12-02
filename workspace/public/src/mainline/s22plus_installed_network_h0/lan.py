"""Sealed third USB result and one direct, host-key-pinned LAN SSH challenge."""
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import struct
import uuid

if __package__:
    from ..s22plus_root_handoff_h0 import single_mount_intake as pid1
else:
    import single_mount_intake as pid1

SIZE=196


def decode(module, post, record, witness, key, identity, binding):
    facts=pid1.derive(module,post,witness,key,identity,binding)
    if (len(record)!=SIZE or record[:136]!=b'G0QNET02'+witness[8:136] or
            not hmac.compare_digest(record[164:],pid1.wire.tag(key,identity,32,record[:164]))):
        raise ValueError('invalid installed network frame or witness')
    when,error,flags=struct.unpack_from('<QII',record,136)
    addr,gw,mask=[ipaddress.IPv4Address(record[i:i+4]) for i in (152,156,160)]
    if (not facts['post_uptime_ms']<=when<540000 or error>4095 or flags not in (0,1,3) or
            (error==0)!=(flags==3) or not facts['installed_pid1'] and (flags or error!=19)):
        raise ValueError('inconsistent installed network result')
    if flags:
        lease_network(addr,gw,mask)
    elif int(addr) or int(gw) or int(mask):
        raise ValueError('unexpected address without gateway proof')
    dev,inode,exe=struct.unpack_from('<QQQ',post,152)
    return dict(facts,wifi_ok=bool(flags&1),listening=flags==3,net_errno=error,
                station=str(addr),gateway=str(gw),mask=str(mask),boot=str(uuid.UUID(bytes=binding.boot_id)),
                device=dev,inode=inode,exe=exe,challenge=hashlib.sha256(b'SSH1'+record).hexdigest(),
                control_nonce=hashlib.sha256(facts['control_nonce']+hashlib.sha256(record).digest()).digest())


def valid_lan(ip):
    return any(ip in block for block in (ipaddress.IPv4Network('10.0.0.0/8'),
               ipaddress.IPv4Network('172.16.0.0/12'),ipaddress.IPv4Network('192.168.0.0/16')))


def lease_network(addr, gw, mask):
    if int(mask) & 0x80000000 == 0:
        raise ValueError('invalid lease netmask')
    lease=ipaddress.IPv4Network(f'{addr}/{mask}',strict=False)
    if (lease.prefixlen>30 or addr==gw or gw not in lease or
            not all(valid_lan(ip) for ip in (lease.network_address,lease.broadcast_address)) or
            any(ip in (lease.network_address,lease.broadcast_address) for ip in (addr,gw))):
        raise ValueError('invalid DHCP or gateway result')
    return lease


def direct_route(facts, plan, output):
    net=ipaddress.IPv4Interface(plan['host'])
    peer=ipaddress.IPv4Address(facts['station'])
    if (not facts['listening'] or not valid_lan(net.ip) or peer not in net.network or
            peer in (net.ip,net.network.network_address,net.network.broadcast_address) or
            not re.fullmatch(r'[A-Za-z0-9_-]{1,15}',plan['interface']) or plan['interface']=='lo'):
        raise ValueError('SSH endpoint is not on the selected interface')
    routes=json.loads(output)
    if len(routes)!=1:raise ValueError('ambiguous SSH route')
    route=routes[0]
    if (route.get('dst')!=str(peer) or route.get('dev')!=plan['interface'] or any(k in route for k in ('gateway','via','encap','nexthops','multipath')) or
            route.get('type','unicast')!='unicast' or route.get('prefsrc',route.get('from'))!=str(net.ip)):
        raise ValueError('kernel did not select the direct interface')


def direct(facts, plan, output):
    net=ipaddress.IPv4Interface(plan['host'])
    gateway=ipaddress.IPv4Address(facts['gateway'])
    usb=ipaddress.IPv4Network(plan['usb_network'])
    if net.network.overlaps(usb) or gateway not in net.network:
        raise ValueError('station endpoint is not on the selected LAN')
    direct_route(facts,plan,output)


def command(facts, plan):
    host=str(ipaddress.IPv4Interface(plan['host']).ip)
    helper=Path(__file__).resolve().with_name('pass_fd.py')
    proxy=shlex.join(['/usr/bin/python3','-I',str(helper),facts['challenge']])
    return ['/usr/bin/ssh','-F','/dev/null','-T','-n','-b',host,'-p','2222','-i',plan['client'],
            '-o','HostKeyAlias=g0q-installed','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+plan['known'],
            '-o','GlobalKnownHostsFile=/dev/null','-o','IdentityAgent=none','-o','IdentitiesOnly=yes','-o','BatchMode=yes',
            '-o','ProxyUseFdpass=yes','-o','ProxyCommand='+proxy,'-o','UpdateHostKeys=no','-o','ProxyJump=none','-o','ConnectionAttempts=1','-o','ConnectTimeout=6',
            '-o','PreferredAuthentications=publickey','-o','ClearAllForwardings=yes',
            'probe@'+facts['station'],'root-proof '+facts['challenge']]


def verify_reply(facts,plan,body,*,source_port=None):
    host=str(ipaddress.IPv4Interface(plan['host']).ip)
    lines=body.decode('ascii').splitlines()
    expect=['G0Q_INSTALLED_SSH1',facts['challenge'],facts['boot'],
            f"{os.major(facts['device'])}:{os.minor(facts['device'])} {facts['inode']} {facts['exe']}",'1000 1000 0']
    if len(lines)!=6 or lines[:5]!=expect:raise ValueError('SSH boot, UFS root, identity or challenge differs')
    connection=lines[5].split()
    if (len(connection)!=4 or connection[0]!=host or connection[2:]!=[facts['station'],'2222']
            or not connection[1].isdigit() or not 0<int(connection[1])<=65535
            or source_port is not None and int(connection[1])!=source_port):
        raise ValueError('SSH endpoint differs from WLAN and the selected LAN client')
