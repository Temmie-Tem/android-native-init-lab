"""No connections. Six hours with a transient refusal and a lost boot binding."""
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import subprocess
import sys
import tarfile

src=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(src/'port'))
import server5_pc as client

duration=21600
beat=[]
pull=[]
ticks=110
lost=False
data=io.BytesIO()
with tarfile.open(mode='w',fileobj=data) as tar:
    item=tarfile.TarInfo('server5-health')
    item.size=448
    tar.addfile(item,io.BytesIO(b'S5 minute=1'.ljust(447)+b'\n'))


def remote(cmd,**kw):
    global lost
    request=cmd[-1]
    if request=='cat /proc/sys/kernel/random/boot_id':
        return b'1'*36+b'\n'
    assert request.startswith('test "$(') and '1'*36 in request
    if lost:
        raise subprocess.CalledProcessError(1,[])
    if 'panel status' in request:
        return b'110 0\nconfirmed=1 admitted=1 end_s=21600 '
    if 'heartbeat' in request:
        if ticks==600:
            raise subprocess.CalledProcessError(1,[])
        beat.append(ticks)
    elif 'labctl export' in request:
        pull.append(ticks)
        return data.getvalue()
    return b''


def wait(delay):
    global ticks
    ticks+=delay


class Inline:
    def __init__(self,**kw):
        pass
    def __enter__(self):
        return self
    def __exit__(self,*args):
        pass
    def submit(self,fn):
        fn()
        return None


with TemporaryDirectory() as tmp:
    client.work=Path(tmp)
    client.sp.check_output=remote
    client.time.sleep=wait
    client.time.monotonic=lambda:ticks
    client.ThreadPoolExecutor=Inline
    client.watch([],duration,False)
    assert pull==[110]+client.schedule(duration,110)
    assert max(b-a for a,b in zip(beat,beat[1:]))==20 and beat[-1]==21590
    for path in Path(tmp).glob('*.tar'):
        with tarfile.open(path) as tar:
            assert tar.getnames()==['server5-health','health.jsonl','status.txt','kernel.log']
            assert tar.extractfile('health.jsonl').read()==b'{"minute": 1}\n'
    lost=True
    try:
        client.watch([],duration,False)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError('boot binding lost')
print('watch simulated 6 h, gap 20 s, pulls',len(pull),'changed boot refused')
