"""Boot one unshared, diskless virt lab. No access to a phone or ordinary LAN."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import HERE, NS, ROLES, SCOPE, machine, require, sha, encode, load, read, put, publish
from identity import pair
from transport import Lab, subnet, tc

HOME = HERE.parents[3]/'private/outputs/s22plus-platform-v2'


GUEST_GO = ('main.go','monitor.go','worker.go')


def sources(guest):
    require({p.name for p in guest.glob('*.go')}==set(GUEST_GO), 'unexpected Go source set')
    return [guest/name for name in GUEST_GO]


def build(path):
    guest = HERE/'guest'
    files = sources(guest)
    subprocess.run(['aarch64-linux-gnu-gcc','-std=c11','-Wall','-Wextra','-Werror','-c',
                    guest/'layout.c','-o',path.parent/'layout.o'], check=True,timeout=15)
    subprocess.run(['go','build','-trimpath','-buildvcs=false','-o',path,*files],
                   check=True, env=dict(os.environ,GOARCH='arm64',GOOS='linux',CGO_ENABLED='0',GOFLAGS='',
                   GOTOOLCHAIN='local',GOPROXY='off',GOWORK='off',GOENV='off'),timeout=120)
    for f in (path,path.parent/'layout.o'):
        desc = subprocess.check_output(['file','-b',f])
        require(b'ARM aarch64' in desc and (path!=f or b'statically linked' in desc),'wrong ABI')
    return sha(load(path,16<<20))


def command(ram):
    cmd = machine.command(HOME,ram)
    i = cmd.index('-nic')
    cmd[i:i+2] = ['-device','virtio-rng-device']
    for n,name in enumerate(('lablan','labusb'),1):
        cmd += ['-netdev',f'tap,id={name},ifname={name},script=no,downscript=no',
                '-device',f'virtio-net-device,netdev={name},mac=52:54:00:76:00:0{n}']
    return [sys.executable,'-I','-S','-c',machine.BIND,str(os.getpid()),str(HOME/'assets/lib'),*cmd]


def run(folder):
    subnet()
    spec = read(folder/'intent.json')
    require(machine.assets(HOME)==spec['assets'],'asset change')
    if spec['case']=='flood':
        tc('labusb','qdisc','add','root','tbf','rate','128kbit','burst','2048','latency','90ms')
    binary = machine.checked(folder.parent/'init',spec['binary'])
    profile = dict(Run=spec['run'],Case=spec['case'],Cut=spec['cut'],Seconds=spec['seconds'],Request=spec['request'],
                   Nonce=secrets.token_hex(16),Cred={})
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
        folder_tmp = Path(tmp)
        servers = {}
        for role in ROLES:
            ctx,pin,material = pair(folder_tmp,role)
            servers[role]=(ctx,pin)
            profile['Cred'][role]=material
        ram = folder_tmp/'ram.cpio'
        put(ram,machine.initramfs(binary,encode(profile)))
        entry = dict(SCOPE,run=spec['run'],pins={r:v[1] for r,v in servers.items()},
                     image=sha(load(ram,16<<20)),opened=machine.clock())
        publish(folder/'launch.json',entry)
        lab = Lab(folder,profile,servers)
        with (folder/'serial.log').open('xb',buffering=0) as log:
            try:
                p = subprocess.Popen(command(ram),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                                     env={'LANG':'C'},close_fds=True)
                try:
                    while p.poll() is None:
                        require(machine.clock()-entry['opened']<63*NS and os.fstat(log.fileno()).st_size<65536,
                                'VM budget exceeded')
                        try:
                            p.wait(timeout=.1)
                        except subprocess.TimeoutExpired:
                            continue
                finally:
                    if p.poll() is None:
                        p.kill()
                    p.wait()
                    os.fsync(log.fileno())
            finally:
                lab.close()
        publish(folder/'exit.json',dict(code=p.returncode,end=machine.clock(),
                serial=sha(load(folder/'serial.log',65536)),stream=sha(load(folder/'stream.jsonl',512<<10))))


if __name__=='__main__':
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve(strict=True))
