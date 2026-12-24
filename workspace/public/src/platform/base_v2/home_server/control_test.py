"""Exercise the rendered RAM endpoint with throwaway inputs, offline."""
import contextlib
import io
from pathlib import Path
from types import SimpleNamespace
import tempfile
from unittest.mock import patch


def check(ram):
    code=ram['debian/server5_keys.py'][0]
    scope={'__name__':'control_test'}
    exec(compile(code,'<RAM service>','exec'),scope)
    nonce=bytes(range(32))
    secret=bytes(reversed(nonce))
    public=b'disk\n'
    frame=scope['enroll'](secret,nonce,'stop',public)
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        key=work/'key'
        key.write_bytes(secret)
        marker=work/'stop'
        scope['Path']={'/etc/ssh/enroll':key,'/slot/stop':marker}.__getitem__
        def send(line):
            out=io.StringIO()
            with patch.object(scope['os'],'urandom',return_value=nonce), \
                 patch.object(scope['sys'],'stdin',SimpleNamespace(buffer=io.BytesIO(line))), \
                 contextlib.redirect_stdout(out):
                scope['serve']()
            assert out.getvalue()==nonce.hex()+'\nupdated\n'
        for bad in (scope['enroll'](secret,bytes(32),'stop',public),
                    scope['enroll'](secret,nonce,'stop',b'other\n'),
                    scope['enroll'](bytes(32),nonce,'stop',public)):
            try:send(bad)
            except ValueError:pass
            else:raise AssertionError('invalid stop accepted')
            assert not marker.exists()
        send(frame)
        assert marker.is_file()
        try:send(frame)
        except FileExistsError:pass
        else:raise AssertionError('second stop acknowledged')
    print('RAM stop authentication, marker and duplicate refusal PASS')
