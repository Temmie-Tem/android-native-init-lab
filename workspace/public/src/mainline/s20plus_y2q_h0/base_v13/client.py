#!/usr/bin/env python3
"""Unprivileged, provisioned link only. Default operation is passive."""
from pathlib import Path
import subprocess as sp
import re
import time
import sys

p=Path(__file__).resolve().parent
env=dict(line.split('=',1) for line in (p/'link.env').read_text().splitlines())
ssh=['ssh','-F','/dev/null','-q','-T','-oBatchMode=yes','-oIdentityAgent=none',
     '-oIdentitiesOnly=yes','-oStrictHostKeyChecking=yes','-oHostKeyAlias=y2q-ram',
     '-oUpdateHostKeys=no','-oClearAllForwardings=yes','-oGlobalKnownHostsFile=/dev/null',
     '-oUserKnownHostsFile='+str(p/'keys/known_hosts'),'-oConnectTimeout=4',
     '-b',env['HOST_IP'],'-p','2222','-i',str(p/'keys/client'),'lab@'+env['DEVICE_IP']]
args=sys.argv[1:]
cap=int((p/'duration').read_text())
def remote(command):
    return sp.check_output(ssh+[command],stdin=sp.DEVNULL,timeout=8)

def watch():
    # Only the same boot may receive a pulse. Never drive the panel here.
    read='cat /proc/sys/kernel/random/boot_id'
    boot=remote(read).decode().strip()
    if not re.fullmatch('[0-9a-f-]{36}',boot):
        raise SystemExit('check=identity value=invalid limit=uuid')
    guard='test "$('+read+')" = '+boot+' && '
    started=time.monotonic()
    stamp,state=remote(guard+'{ cat /proc/uptime; panel status; }').split(b'\n',1)
    elapsed=float(stamp.split()[0])
    if not (0<=elapsed<cap and b'confirmed=1 admitted=1' in state and f'end_s={cap} '.encode() in state):
        raise SystemExit(f'check=admission value={elapsed} limit=confirmed_and_admitted_before_{cap}')
    seen=set()
    while time.monotonic()-started+elapsed<cap:
        tick=time.monotonic()
        try:
            data=remote(guard+'{ heartbeat && ct1-read; }').decode(errors='replace')
            for line in data.splitlines():
                if line not in seen:
                    print(line,flush=True)
                    seen.add(line)
        except (OSError,sp.SubprocessError):
            print('check=pulse value=refused_or_unavailable limit_s=30',flush=True)
            # No immediate retries. A later scheduled beat also verifies identity.
        time.sleep(max(0,tick+10-time.monotonic()))

if args==['watch'] and cap>552:
    watch()
    sys.exit()
if args[:1]==['usb']:
    command=' '.join(args[1:])
    if command in ('ct1-read','status','panel status') or (cap>552 and command in
            ['panel '+k for k in ('read','hold','off','confirm-dark','still-lit','admit')]):
        raise SystemExit(sp.call(ssh+[command],stdin=sp.DEVNULL,timeout=14))
if args:
    raise SystemExit('usage: ./ct1-client or ./s20 usb status|ct1-read|panel ACTION or ./s20 watch')
until=time.monotonic()+545
prev=''
while time.monotonic()<until:
    try:
        text=sp.check_output(ssh+["ct1-read"],stdin=sp.DEVNULL,stderr=sp.DEVNULL,timeout=9).decode(errors='replace')
        if text!=prev:
            print(text,flush=True)
            prev=text
        lines=text.split('Diagnostics\n',1)[0].splitlines()
        if 'END CT1' in lines:
            sys.exit(0 if 'RESULT CT1 PASS stage=serving' in lines else 1)
    except (OSError,sp.SubprocessError):
        print('check=outer_link value=unavailable limit=authenticated',flush=True)
    time.sleep(3)
raise SystemExit('check=reader value=timeout limit_s=545')
