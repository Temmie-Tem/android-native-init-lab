"""Exercise the delivered RAM service offline with one local WSGI call."""
from io import BytesIO
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile


def check(ram):
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        prefix='debian/opt/honeydispatch/'
        for member,(blob,*_) in ram.items():
            if not member.startswith(prefix) or not member.endswith('.py'):continue
            p=root/member[len(prefix):]
            if not p.resolve().is_relative_to(root):raise ValueError('service path')
            p.parent.mkdir(exist_ok=True,parents=True)
            p.write_bytes(blob)
        sp.run([sys.executable,'-IB',Path(__file__).resolve(),root],cwd=root,
               env=dict(TMPDIR=t,LANG='C.UTF-8'),check=True)


def sample(root):
    def offline(name,args):
        if name.startswith('socket.') or name in ('subprocess.Popen','os.system'):
            raise AssertionError(name)
    sys.addaudithook(offline)
    sys.path.insert(0,str(root))
    import passive
    from honeypot import HoneypotApp,HoneypotConfig
    passive.COUNT=root/'counter'
    os.environ.update(HONEYDISPATCH_STORAGE_ROOT=str(root/'test-volume'),
                      HONEYDISPATCH_CANARY_SEED='fixture',HONEYDISPATCH_APPLY_DELAYS='0')
    cfg=HoneypotConfig.from_root(root)
    app=HoneypotApp(cfg)
    status=[]
    app({'REQUEST_METHOD':'GET','PATH_INFO':'/','wsgi.input':BytesIO()},
        lambda line,headers:status.append(line))
    assert len(status)==1 and not status[0].startswith('5')
    assert passive.COUNT.read_text()=='1\n'
    print('RAM HoneyDispatch WSGI and record count PASS')


if __name__=='__main__':sample(Path(sys.argv[1]))
