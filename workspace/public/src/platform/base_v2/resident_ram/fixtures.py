"""Change only disposable VM inputs. Never add fault actions to the AP."""
from ram_build import WORK, sk, require, sha, compress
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


def make():
    src=WORK/'vm-final'
    require(sha(src/'init.cpio.xz')==(src/'public.sha256').read_text(),'wrong VM source')
    ram=sk.unpack((src/'init.cpio.gz').read_bytes())
    for name in ('missing',*FAULTS):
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
            member={'full':'keys.sh','unit':'etc/systemd/system/resident-http.service'}.get(name,'fault.sh')
            extra=sk.archive({'debian/'+member:(FAULTS[name].encode(),0o100644,0,0,0)})
            blob=(src/'init.cpio.xz').read_bytes()+extra
        (folder/'init.cpio.xz').write_bytes(blob)
        (folder/'public.sha256').write_text(sha(folder/'init.cpio.xz'))


if __name__=='__main__':
    os.umask(0o077)
    make()
