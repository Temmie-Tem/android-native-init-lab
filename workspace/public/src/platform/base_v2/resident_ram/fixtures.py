"""Change only disposable VM inputs. Never add fault actions to the AP."""
from ram_build import ARMED, INITRD, WORK, build, sk, require, sha, compress
import os
import shutil

FAULTS = {
    'full': '''mkdir /run/limit
mount -t tmpfs -o size=4096 tmpfs /run/limit
cat /etc/ssh/moduli >/run/limit/fill || echo "RAM full tmpfs" >&2
ssh-keygen -q -t ed25519 -N '' -C full -f /run/limit/host
''',
    'unit': '''[Unit]
DefaultDependencies=no
[Service]
Type=oneshot
ExecStart=/bin/sh -c "echo 'RAM broken unit' >&2; exit 1"
StandardError=tty
TTYPath=/dev/ttyAMA0
''',
    'hung': '''cd /sys/fs/cgroup
mkdir frozen-init
echo 1 >frozen-init/cgroup.procs
echo 1 >frozen-init/cgroup.freeze
while ! grep -qx 'frozen 1' frozen-init/cgroup.events; do sleep .05; done
test "$(cat frozen-init/cgroup.procs)" = 1
echo 'RAM frozen PID 1'
''',
    'network': '''ip addr flush dev wlan0
echo 'RAM lost WLAN address'
''',
}


def honey_faults(ram):
    # These run inside the diskless VM only. Add a route to a documentation
    # address so a missing default route cannot explain an outbound refusal.
    quota = ram['debian/keys.sh'][0].decode()+'''python3 -IB - >&2 <<'PY'
import errno, ipaddress, os, socket, subprocess
from pathlib import Path
outside = str(ipaddress.IPv4Address(bytes((198, 51, 100, 9))))
subprocess.run(['ip','route','add',outside+'/32','dev','wlan0'], check=True)
for user in (0, 981, 982, 1000):
    child = os.fork()
    if child == 0:
        os.setgroups([])
        os.setgid(user)
        os.setuid(user)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.sendto(b'', (outside, 9))
            except OSError as error:
                os._exit(int(error.errno != errno.EPERM))
            os._exit(1)
    if os.waitpid(child, 0)[1]:
        raise RuntimeError('unexpected routed send')
print('RAM routed EPERM x4', flush=True)
for name, mib in [('hdstore',1), ('hdlogs',8)]:
    d = Path('/var/lib')/name
    v = os.statvfs(d)
    assert d.is_mount() and v.f_blocks*v.f_frsize == mib<<20 and not list(d.iterdir())
    with (d/'fill').open('wb') as f:
        os.posix_fallocate(f.fileno(), 0, v.f_bavail*v.f_frsize)
    try:
        for i in range(300):
            (d/str(i)).touch()
    except OSError as error:
        assert error.errno == errno.ENOSPC
    v = os.statvfs(d)
    assert v.f_bavail == v.f_favail == 0
    print('RAM full', name, flush=True)
PY
'''
    return {'quota':quota, **{name:f'''unit=honey-{name}.service
pid=$(systemctl show -p MainPID --value "$unit")
test "$pid" -gt 1
grep -E '^(CapEff|Seccomp|NoNewPrivs):' /proc/"$pid"/status
cat /sys/fs/cgroup/honey.slice/"$unit"/memory.max
kill -KILL "$pid"
while ! systemctl is-failed --quiet "$unit"; do sleep .05; done
echo "RAM failed $unit"
''' for name in ('app','proxy')}}


def make():
    src=WORK/'vm-final'
    require(sha(src/INITRD)==(src/'public.sha256').read_text(),'wrong VM source')
    ram=sk.unpack((src/'init.cpio.gz').read_bytes())
    faults=dict(FAULTS)
    if 'debian/opt/honeydispatch/passive.py' in ram:
        faults.update(honey_faults(ram))
    if ARMED:
        faults.update(start="echo 'RAM stalled startup' >&2\nsleep 120\n",
                      http="""cd /sys/fs/cgroup/system.slice/resident-http.service
echo 1 >cgroup.freeze
while ! grep -qx 'frozen 1' cgroup.events; do sleep .05; done
echo 'RAM frozen HTTP'
""")
    for name in (('hung','start','http') if ARMED else ('missing',*faults)):
        folder=WORK/('vm-'+name)
        folder.mkdir(mode=0o700)
        for file in ('peer_constants.h','board.inc'):
            shutil.copyfile(src/file,folder/file)
        shutil.copytree(src/'keys',folder/'keys')
        if name=='missing':
            (folder/'init.cpio.gz').write_bytes(sk.archive({k:v for k,v in ram.items() if not k.startswith('debian')}))
            compress(folder)
            continue
        else:
            # The kernel accepts concatenated, individually compressed newc archives.
            member={'start':'keys.sh','full':'keys.sh','quota':'keys.sh','unit':'etc/systemd/system/resident-http.service'}.get(name,'fault.sh')
            rows={'debian/'+member:(faults[name].encode(),0o100644,0,0,0)}
            if name=='quota':
                name_journal='debian/etc/systemd/journald.conf'
                data,*meta=ram[name_journal]
                rows[name_journal]=(data+b'ForwardToConsole=yes\nTTYPath=/dev/ttyAMA0\n',*meta)
            extra=sk.archive(rows)
            blob=(src/INITRD).read_bytes()+extra
        (folder/INITRD).write_bytes(blob)
        (folder/'public.sha256').write_text(sha(folder/INITRD))
    if ARMED:
        build('vm',WORK/'vm-blocked',seconds=300)


if __name__=='__main__':
    os.umask(0o077)
    make()
