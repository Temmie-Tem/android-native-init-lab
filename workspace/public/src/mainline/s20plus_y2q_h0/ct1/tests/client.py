"""Exercise the PC command and result parser with no live transport."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import ipaddress
import subprocess
import sys
import time
from unittest.mock import patch

p=Path(sys.argv[1]).resolve()
script=(p/'ct1-client').read_text()
pc=ipaddress.IPv4Address(script.split("IPv4Address('")[1].split("'")[0])
home=ipaddress.IPv4Network((pc,24),strict=False)
peer=home[13] if home[13]!=pc else home[14]
for case,expected in [('good',0),('bad',1),('early',1),('wrong',None)]:
    calls=[]
    def remote(cmd,**kw):
        calls.append(cmd)
        assert len(calls)<6
        if 'ct1-read' in cmd:
            assert cmd[-1].isdecimal() and cmd[0]==p/'connect.sh'
            if len(calls)==1 and case!='early':
                return 'CT1 start\nsudo=installed\n'
            return 'RESULT CT1 '+('FAIL' if case=='bad' else 'PASS')+'\nEND CT1\n'
        if cmd[0]==p/'connect.sh':
            return f'inet {pc if case=="wrong" else peer}/24'.encode()
        assert cmd[0]=='ssh' and cmd[-2]=='lab@'+str(peer) and cmd[cmd.index('-p')+1]=='2223'
        assert cmd[cmd.index('-b')+1]==str(pc) and '-oStrictHostKeyChecking=yes' in cmd
        assert cmd[cmd.index('-i')+1]==p/'keys/ct-operator' and 'sudo -n id -u' in cmd[-1]
        return b'CT1_LOGIN_OK\n'
    with patch.object(subprocess,'check_output',remote),patch.object(time,'sleep',lambda _:None), \
            patch.object(sys,'argv',['ct1-client']),redirect_stdout(StringIO()):
        try:
            exec(compile(script,'ct1-client','exec'),{'__file__':str(p/'ct1-client')})
        except SystemExit as exc:
            if expected is None:
                assert 'misbound' in str(exc)
            else:
                assert exc.code==expected
        else:
            raise AssertionError(case)
    print(case,'ok')
