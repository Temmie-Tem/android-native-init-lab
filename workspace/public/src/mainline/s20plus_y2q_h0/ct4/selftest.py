"""Runs on the phone's private synthetic network peer. Never uses operator keys."""
import http.client
import os
import select
import subprocess as sp
import sys
import time

addr,host,action=sys.argv[1:]
ssh=['ssh','-q','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes',
     '-oIdentityAgent=none','-oStrictHostKeyChecking=yes','-oHostKeyAlias=ct1',
     '-oGlobalKnownHostsFile=/dev/null','-oUserKnownHostsFile=/etc/test-known',
     '-oConnectTimeout=5','-oClearAllForwardings=yes','-i','/run/testclient','-p','2223']
user='lab@'+addr


def login(cmd,expected):
    output=sp.check_output(ssh+['-T',user,cmd],stdin=sp.DEVNULL,timeout=9)
    if output.strip()!=expected:
        print('check=identity value=other limit='+expected.decode())
        return 1
    return 0


def latency():
    stats=[]
    with sp.Popen(ssh+['-T',user,'/bin/sh -s'],stdin=sp.PIPE,stdout=sp.PIPE,bufsize=0) as child:
        try:
            for i in range(201):
                start=time.monotonic_ns()
                child.stdin.write(('echo check%d\n'%i).encode())
                if not select.select([child.stdout],[],[],5)[0] or child.stdout.readline(32)!=('check%d\n'%i).encode():
                    print('check=replies value=%d limit=200'%len(stats))
                    return 1
                if i:
                    stats.append((time.monotonic_ns()-start)//1000)
            child.stdin.close()
            if child.wait(timeout=4):
                return 1
        finally:
            if child.poll() is None:
                child.kill()
    stats.sort()
    print('commands=200 p50_us=%d p95_us=%d p99_us=%d'%(stats[99],stats[189],stats[197]))
    return 0


# REQUEST_FUNCTIONS

def error(kind,exc,tb):
    if isinstance(exc,(sp.SubprocessError,OSError)):
        print('check='+action,'value='+str(getattr(exc,'returncode',kind.__name__)),'limit=success')
    else:
        print('check='+action,'value='+kind.__name__,'limit=success')

sys.excepthook=error

if action=='latency':
    sys.exit(latency())
if action=='login' or action=='wifi_ssh':
    sys.exit(login('id -u',b'1000'))
if action=='sudo_login':
    sys.exit(login('sudo -n id -u',b'0'))
if action=='banner':
    msg=sp.check_output(ssh+['-tt',user],input=b'exit\n',timeout=12)
    for k in (b'Server status',b'UTC ntp',b'HoneyDispatch listening',b'storage RAM',b'battery ',b'Wi-Fi up',b'peak '):
        if k not in msg:
            print('check=banner value=absent limit='+k.decode().strip().replace(' ','_'))
            sys.exit(1)
    sys.exit(0)
if action=='load':
    sys.exit(load(addr))
if action in ('before','after','rejoin','fill'):
    sys.exit(int(not web(addr,action)))
sys.exit(2)
