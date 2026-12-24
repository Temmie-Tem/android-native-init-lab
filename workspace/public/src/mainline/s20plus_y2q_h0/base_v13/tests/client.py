"""No actual connections. Prove the reader sends exactly one command."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import subprocess
import sys
import time
from unittest.mock import patch

p=Path(sys.argv[1])
program=p/'ct1-client'
assert program.read_bytes()==(Path(__file__).resolve().parents[1]/'client.py').read_bytes()
for verdict,code in [('PASS',0),('FAIL',1)]:
    calls=[]
    def poll(args,**kw):
        calls.append(args)
        assert len(calls)<=3 and args[0]=='ssh'
        assert args[-1]=='ct1-read' and args[-2].startswith('lab@')
        assert '-oBatchMode=yes' in args and '-oStrictHostKeyChecking=yes' in args
        assert not any('sudo' in str(word) for word in args)
        assert kw['stdin']==subprocess.DEVNULL
        if len(calls)==1:
            raise OSError()
        if len(calls)==2:
            return b'PASS clock\nDiagnostics\nRESULT CT1 PASS stage=serving\nEND CT1\n'
        return f'RESULT CT1 {verdict} stage=serving\nEND CT1\n'.encode()
    with patch.object(sys,'argv',[str(program)]),patch.object(subprocess,'check_output',poll), \
            patch.object(time,'sleep',lambda _:None),redirect_stdout(StringIO()):
        try:
            runpy.run_path(str(program))
        except SystemExit as exc:
            assert exc.code==code and len(calls)==3
        else:
            raise AssertionError('reader failed to terminate')
print('passive command only, loss, misleading diagnostics and final states passed')
for args in (['ack','login','0'],['1798110000']):
    result=subprocess.run(['/bin/sh',Path(__file__).resolve().parents[1]/'guest/ct1-read',*args],timeout=3)
    assert result.returncode==2
print('retired clock and acknowledgement inputs refused')
assert (p/'s20').read_bytes()==program.read_bytes()
cap=int((p/'duration').read_text())
for confirmed,admitted in [(0,0),(1,0),(1,1)]:
    calls=[]
    def remote(args,**kw):
        command=args[-1]
        assert args[0]=='ssh' and all('sudo' not in word for word in args)
        if command.startswith('cat /proc/sys/kernel/random/boot_id'):
            return b'a'*36
        assert 'test "$(' in command and 'a'*36 in command
        if 'panel status' in command:
            return f'1785.2 0\nconfirmed={confirmed} admitted={admitted} end_s={cap} '.encode()
        assert command.endswith('{ heartbeat && ct1-read; }')
        calls.append(command)
        return b'READY\n'
    tick=[0]
    def advance(seconds):
        assert seconds==10
        tick[0]+=seconds
    with patch.object(sys,'argv',[str(p/'s20'),'watch']),patch.object(time,'monotonic',lambda:tick[0]), \
          patch.object(time,'sleep',advance),patch.object(subprocess,'check_output',remote),redirect_stdout(StringIO()):
        try:
            runpy.run_path(str(p/'s20'),run_name='__main__')
        except SystemExit as exc:
            assert (exc.code in (None,0))==(cap==1800 and confirmed and admitted)
        else:
            raise AssertionError('watch did not finish')
    assert len(calls)==(2 if cap==1800 and confirmed and admitted else 0)
print('watch requires this boot, duration, confirmation and admission, scheduled beats only')
