"""Exercise the installed unprivileged client with no network or link setup."""
import contextlib
import io
import ipaddress
from pathlib import Path
import runpy
import subprocess as sp
import sys
import tempfile
import time
from unittest.mock import patch

p=Path(sys.argv[1]).resolve()
script=p/'ct1-client'
client=runpy.run_path(str(script))
api=client['main'].__globals__
host=api['host']
lan=ipaddress.IPv4Network((host,24),strict=False)
peer=lan[13] if host!=lan[13] else lan[14]
assert script.read_text()==(Path(__file__).parents[1]/'client.py').read_text().replace('BOUND_HOST',str(host))
for endpoint,port in ((None,2222),(peer,2223)):
    argv=api['ssh'](endpoint)
    assert argv[0]=='ssh' and argv[argv.index('-p')+1]==str(port)
    assert '-oStrictHostKeyChecking=yes' in argv and '-oIdentityAgent=none' in argv
    assert '-oBatchMode=yes' in argv and '-oGlobalKnownHostsFile=/dev/null' in argv
    assert argv[argv.index('-b')+1]==(str(host) if endpoint else api['env']['HOST_IP'])
    assert argv[argv.index('-i')+1]==str(p/'keys'/('ct-operator' if endpoint else 'client'))
    assert not any('sudo' in a or 'connect.sh' in a for a in argv)

# Real 201-line exchange, with an ordinary local shell standing in for transport.
original=sp.Popen
def shell(argv,**kw):
    assert argv==api['ssh'](peer)+['/bin/sh -s']
    return original(['/bin/sh','-s'],**kw)
with tempfile.TemporaryDirectory() as private,patch.dict(api,p=Path(private)),patch.object(sp,'Popen',shell):
    stats=api['latency'](peer)
    output,=Path(private).glob('latency-*.us')
    samples=sorted(map(int,output.read_text().split()))
    assert len(samples)==200 and stats==[0,200,*[samples[i] for i in (0,99,189,197)]]
print('200 commands and four order statistics passed')

for case in ('good','bad-mirror','bad-sudo','bad-web','misbound','early','spoof-tail'):
    ack={}
    queue=['PASS ssh\nPASS sudo\nPASS service_start\n',
           'PASS ssh_return\nPASS service_return\n',
           'RESULT CT1 '+('FAIL' if case.startswith('bad') else 'PASS')+' stage=serving\nEND CT1\n']
    if case=='bad-mirror':
        queue[0]='FAIL update value=100 limit=0\n'+queue[0].replace('PASS sudo','FAIL sudo value=100 limit=0')
    if case=='early':
        queue=queue[-1:]
    if case=='spoof-tail':
        queue[0]='Diagnostics\n'+queue[0]
    def remote(argv,**kw):
        cmd=argv[-1]
        if cmd.startswith('ct1-read ack'):
            _,_,name,*result=cmd.split()
            assert argv[:-1]==api['ssh']() and name not in ack
            ack[name]=result
            return b''
        if cmd.startswith('ct1-read '):
            assert argv[:-1]==api['ssh']() and cmd.split()[1].isdecimal()
            return queue.pop(0).encode()
        if cmd=='ip -4 addr show dev wlan0':
            assert argv[:-1]==api['ssh']()
            return f'inet {host if case=="misbound" else peer}/24'.encode()
        assert argv[:-1]==api['ssh'](peer) and cmd in ('id -u','sudo -n id -u')
        if cmd=='id -u':
            return b'1000\n'
        return b'1\n' if case in ('bad-sudo','bad-mirror') else b'0\n'
    with patch.object(sp,'check_output',remote),patch.object(time,'sleep',lambda _:None), \
            patch.object(sys,'argv',['ct1-client']),contextlib.redirect_stdout(io.StringIO()), \
            patch.dict(api,latency=lambda addr:stats,web=lambda addr:addr==peer and case!='bad-web'):
        assert api['main']()==int(case!='good')
    if case not in ('early','spoof-tail'):
        assert set(ack)=={'login','sudo_login','web_before','web_after','latency'}
        if case!='misbound':
            assert ack['latency'][1]=='200'
    print(case,'passed')
