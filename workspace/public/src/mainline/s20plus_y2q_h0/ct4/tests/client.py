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
    result=subprocess.run(['/bin/sh',Path(__file__).resolve().parents[1]/'ct1-read',*args],timeout=3)
    assert result.returncode==2
print('retired clock and acknowledgement inputs refused')
