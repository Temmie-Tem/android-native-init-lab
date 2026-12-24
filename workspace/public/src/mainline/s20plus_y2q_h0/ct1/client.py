#!/usr/bin/env python3
"""Private, attended PC client. Operate only after the usual outer SSH link is ready."""
from pathlib import Path
import ipaddress
import os
import re
import subprocess as sp
import time
import sys

p=Path(__file__).resolve().parent
os.umask(0o077)
host=ipaddress.IPv4Address('BOUND_HOST')
if sys.argv[1:]==['--wait']:
    sp.run([p/'connect.sh','up'],check=True,timeout=200)
elif sys.argv[1:]:
    raise SystemExit('usage: ct1-client [--wait]')
deadline=time.monotonic()+495
seen=''
login=False
while time.monotonic()<deadline:
    try:
        result=sp.check_output([p/'connect.sh','ssh','ct1-read',str(int(time.time()))],
                               stderr=sp.DEVNULL,text=True,timeout=12)
        if result!=seen:
            print(result,flush=True)
            seen=result
        if 'END CT1' in seen:
            raise SystemExit(0 if 'RESULT CT1 PASS' in seen and login else 1)
        if 'sudo=installed' in seen and not login:
            ips=sp.check_output([p/'connect.sh','ssh','ip -4 addr show dev wlan0'],timeout=12)
            peer,=re.findall(rb'\binet ([0-9.]+)/24\b',ips)
            target=ipaddress.IPv4Address(peer.decode())
            if target not in ipaddress.IPv4Network((host,24),strict=False) or target==host:
                raise SystemExit('check=station value=misbound limit=other-home-peer')
            cmd=['ssh','-F','/dev/null','-q','-T','-oBatchMode=yes','-oIdentityAgent=none',
                 '-oIdentitiesOnly=yes','-oStrictHostKeyChecking=yes','-oHostKeyAlias=ct1',
                 '-oUserKnownHostsFile='+str(p/'keys/ct-known'),'-oGlobalKnownHostsFile=/dev/null',
                 '-oUpdateHostKeys=no','-oConnectTimeout=6','-b',str(host),'-p','2223',
                 '-i',p/'keys/ct-operator','lab@'+str(target),
                 'test "$(id -u)" = 1000 && test "$(sudo -n id -u)" = 0 && touch ~/login && echo CT1_LOGIN_OK']
            login=sp.check_output(cmd,timeout=15,stderr=sp.DEVNULL)==b'CT1_LOGIN_OK\n'
    except (sp.SubprocessError,OSError,ValueError):
        print('check=client value=unavailable limit=authenticated',flush=True)
    time.sleep(4)
raise SystemExit('check=timeout value=495 limit_s=495')
