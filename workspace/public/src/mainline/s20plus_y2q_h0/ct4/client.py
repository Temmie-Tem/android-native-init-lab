#!/usr/bin/env python3
"""Read only. The link is owned elsewhere. Never supply time or feedback."""
from pathlib import Path
import subprocess as sp
import time
import sys

p=Path(__file__).resolve().parent
env=dict(line.split('=',1) for line in (p/'link.env').read_text().splitlines())
ssh=['ssh','-F','/dev/null','-q','-T','-oBatchMode=yes','-oIdentityAgent=none',
     '-oIdentitiesOnly=yes','-oStrictHostKeyChecking=yes','-oHostKeyAlias=y2q-ram',
     '-oUpdateHostKeys=no','-oClearAllForwardings=yes','-oGlobalKnownHostsFile=/dev/null',
     '-oUserKnownHostsFile='+str(p/'keys/known_hosts'),'-oConnectTimeout=4',
     '-b',env['HOST_IP'],'-p','2222','-i',str(p/'keys/client'),'lab@'+env['DEVICE_IP'],'ct1-read']
if len(sys.argv)!=1:
    raise SystemExit('usage: ct1-client')
until=time.monotonic()+545
prev=''
while time.monotonic()<until:
    try:
        text=sp.check_output(ssh,stdin=sp.DEVNULL,stderr=sp.DEVNULL,timeout=9).decode(errors='replace')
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
