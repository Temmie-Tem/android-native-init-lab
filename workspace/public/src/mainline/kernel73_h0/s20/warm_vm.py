"""U7cw's existing PCI fixtures. Fresh VM-only SSH keys, RAM and sparse model disks."""
from pathlib import Path
import os
import shutil
import subprocess as sp
import sys

R, M, U, B, D = [Path(os.environ[k]) for k in ('R','M','U','B','D')]
out = R/'workspace/private/analysis/s20-u7cw'
here = B/'ufs12'
station = M.with_name(M.name+'-usbeth')/'workspace/private/analysis/s20plus-y2q-7-station2-20261223'
armed = M.with_name(M.name+'-resident')/'workspace/private/scratch/ram30-armed'
sys.path.insert(0,str(here))
mode = sys.argv[1]
if mode=='prepare':
    out.mkdir()
sys.argv = ['bench.py',str(out),str(station),str(armed),str(M/'workspace/private'),mode]
from render import r
from check7 import focus, trace


def prepare():
    (out/'obj-model').symlink_to(D/'warm/obj-model')
    (out/'tmp').mkdir()
    shutil.copyfile(U/'tmp/u7-test',out/'tmp/u7-test')
    shutil.copytree(U/'tables',out/'tables')
    shutil.copyfile(U/'u7-client.py',out/'u7-client.py')
    for name in ['link.h','peers.h','build-id.h']:
        shutil.copyfile(U/'candidate'/name,out/'candidate'/name)
    keys = out/'keys'
    keys.mkdir()
    for name in ['host.openssh','client']:
        sp.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',keys/name],check=True)
    (keys/'known_hosts').write_bytes(b'y2q-ram '+(keys/'host.openssh.pub').read_bytes())
    ram = r.unpack(sp.check_output(['zstd','-dc',U/'candidate/initrd.gz']))
    for k,name in [('etc/ssh/host','host.openssh'),('etc/ssh/lab.pub','client.pub')]:
        ram[k] = ((keys/name).read_bytes(),*ram[k][1:])
    raw = r.archive(ram)
    packed = sp.check_output(['zstd','-q','-T1','-6','-c'],input=raw)
    if r.unpack(sp.check_output(['zstd','-dc'],input=packed))!=ram:
        raise ValueError('check=model_root value=changed limit=archive round trip')
    (out/'candidate/initrd.gz').write_bytes(packed)


if mode=='prepare':
    prepare()
elif mode=='cases':
    print(*sorted(focus(False)-{'real','normal','absent','no-acm'}))
else:
    script = here/'bench.py'
    if mode not in focus(False):
        raise ValueError(f'check=fixture value={mode} limit=U7cw')
    code = script.read_text().replace('/vm4.lock','/vm3.lock')
    exec(compile(code,str(script),'exec'),dict(__file__=str(script),__name__='__main__'))
    folder = out/('vm-'+mode)
    print(trace(out,r.sha,mode,(folder/'console.log').read_bytes()))
    (folder/'vm.rd').unlink(missing_ok=True)
