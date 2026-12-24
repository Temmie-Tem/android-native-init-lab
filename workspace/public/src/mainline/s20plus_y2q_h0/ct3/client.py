#!/usr/bin/env python3
"""Operator-owned link. No link configuration, shell setup or privileged PC call."""
from pathlib import Path
import http.client
import ipaddress
import os
import re
import select
import subprocess as sp
import sys
import time

p=Path(__file__).resolve().parent
host=ipaddress.IPv4Address('BOUND_HOST')
env=dict(line.split('=',1) for line in (p/'link.env').read_text().splitlines())
os.umask(0o077)


def ssh(wifi=None):
    name,alias,port,source,target,known=(
        ('ct-operator','ct1',2223,host,wifi,'ct-known') if wifi else
        ('client','y2q-ram',2222,env['HOST_IP'],env['DEVICE_IP'],'known_hosts'))
    return ['ssh','-F','/dev/null','-q','-T','-oBatchMode=yes','-oIdentityAgent=none','-oIdentitiesOnly=yes',
            '-oStrictHostKeyChecking=yes','-oHostKeyAlias='+alias,'-oUpdateHostKeys=no','-oClearAllForwardings=yes',
            '-oGlobalKnownHostsFile=/dev/null','-oUserKnownHostsFile='+str(p/'keys'/known),'-oConnectTimeout=4',
            '-b',str(source),'-p',str(port),'-i',str(p/'keys'/name),'lab@'+str(target)]


def remote(cmd,wifi=None,timeout=9):
    return sp.check_output(ssh(wifi)+[cmd],stdin=sp.DEVNULL,stderr=sp.DEVNULL,timeout=timeout)


def peer():
    data=remote('ip -4 addr show dev wlan0')
    addr,=re.findall(rb'\binet ([0-9.]+)/24\b',data)
    station=ipaddress.IPv4Address(addr.decode())
    if station==host or station not in ipaddress.IPv4Network((host,24),strict=False):
        raise ValueError('station outside bound home network')
    return station


# REQUEST_FUNCTIONS

def latency(addr):
    # Serial command round trips on a single authenticated, non-PTY channel.
    samples=[]
    with sp.Popen(ssh(addr)+['/bin/sh -s'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,bufsize=0) as proc:
        try:
            end=time.monotonic()+45
            for i in range(201):
                want=f'ct2-{i}\n'.encode()
                if time.monotonic()>=end:
                    raise TimeoutError()
                start=time.monotonic_ns()
                proc.stdin.write(f"printf 'ct2-{i}\\n'\n".encode())
                if not select.select([proc.stdout],[],[],6)[0] or proc.stdout.readline(32)!=want:
                    raise OSError('missing command reply')
                if i:
                    samples.append((time.monotonic_ns()-start)//1000)
            proc.stdin.close()
            if proc.wait(timeout=4):
                raise OSError('shell failed')
        finally:
            if proc.poll() is None:
                proc.kill()
    with (p/f'latency-{time.time_ns()}.us').open('x') as out:
        out.writelines(f'{n}\n' for n in samples)
    samples.sort()
    return [0,len(samples),samples[0],samples[99],samples[189],samples[197]]


def observe(name):
    if name=='usb':
        # This authenticated ct1-read poll succeeded while wlan0 was down.
        return [0]
    try:
        addr=peer()
        if name=='load':
            return [load(addr)]
        if name=='latency':
            return latency(addr)
        if name in ('web_before','web_after','wifi_web'):
            ok=web(addr,{'web_before':'before','web_after':'after','wifi_web':'rejoin'}[name])
        elif name in ('login','wifi_ssh'):
            ok=remote('id -u',addr)==b'1000\n'
        else:
            # Guest command only. The PC process never changes privilege.
            ok=remote('sudo -n id -u',addr)==b'0\n'
        return [0 if ok else 1]
    except (ValueError,sp.SubprocessError,OSError,http.client.HTTPException) as err:
        print('check='+name,'value='+type(err).__name__,'limit=success',flush=True)
        return [1]


def main():
    if len(sys.argv)!=1:
        raise SystemExit('usage: ct1-client (operator owns link)')
    end=time.monotonic()+530
    results={}
    posted=set()
    seen=''
    ready=False
    while time.monotonic()<end:
        try:
            # The supervisor creates its clock file before DHCP but applies
            # UTC after routing. Never leave a sample waiting on a slow lease.
            cmd='ct1-read '+str(int(time.time())) if ready else 'ct1-read'
            reply=remote(cmd).decode(errors='replace')
            if reply!=seen:
                print(reply,flush=True)
                seen=reply
            state=reply.split('Diagnostics\n',1)[0]
            if not ready and 'nat=ready' in state and 'clock=ready' not in state:
                ready=True
                continue
            if 'END CT1' in state:
                return 0 if ('RESULT CT1 PASS' in state and len(posted)==9 and
                             all(v[0]==0 for v in results.values())) else 1
            flags={'login':r'^(PASS|FAIL) ssh ', 'sudo_login':r'^(PASS|FAIL|SKIP) sudo ',
                   'web_before':'^start=before$', 'web_after':'^start=after$',
                   'usb':'^down gen=', 'wifi_web':'^start=rejoin$', 'wifi_ssh':'^start=rejoin$',
                   'latency':'^start=throughput$', 'load':'^start=load$'}
            for name,step in flags.items():
                if name in posted or not re.search(step,state,re.M):
                    continue
                if name=='usb' and re.search('^up at=',state,re.M):
                    continue
                if name not in results:
                    results[name]=observe(name)
                remote('ct1-read ack '+name+' '+' '.join(map(str,results[name])))
                posted.add(name)
        except (sp.SubprocessError,OSError):
            print('check=outer_link value=unavailable limit=authenticated',flush=True)
        time.sleep(2)
    raise SystemExit('check=deadline value=530 limit_s=530')


if __name__=='__main__':
    sys.exit(main())
