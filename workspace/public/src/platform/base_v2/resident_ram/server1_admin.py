"""Diskless guest. systemd supplies connected sockets, never a shell or client environment."""
import fcntl
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import time

HONEY = ('honey-app.service', 'honey-proxy.service')
WEB = ('resident-http.service',)
UNITS = HONEY + WEB + ('resident-ssh.service', 'resident-keys.service', 'systemd-journald.service')
STAMP = Path('/run/server1.utc')


def admin(request):
    # Reject option strings, extra tokens and arbitrary systemd units.
    if request == ['status']:
        args = ['status', *UNITS]
    elif len(request) == 2 and request[0] == 'status' and request[1] in UNITS:
        args = request
    elif request == ['restart', 'web']:
        args = ['restart', *WEB]
    elif request == ['restart', 'honey'] and STAMP.is_file():
        args = ['restart', *HONEY]
    elif request == ['utc'] and not STAMP.exists():
        print('UTC?',flush=True)
        stamp = sys.stdin.buffer.readline(21).decode('ascii').rstrip('\n')
        if len(stamp) != 19 or not stamp.isdecimal() or not 1767225600 <= int(stamp)//10**9 < 1893456000:
            raise ValueError('UTC outside trial era')
        # One clock writer, one step. No change to monotonic or BOOTTIME deadlines.
        with Path('/run/server1.once').open('x') as f:
            time.clock_settime_ns(time.CLOCK_REALTIME, int(stamp))
            f.write(stamp+'\n')
        Path('/run/server1.once').rename(STAMP)
        args = ['start', *HONEY]
    else:
        raise ValueError('unsupported operation')
    # Queue operations and let the PC observe readiness separately. A slow
    # namespace setup must not turn successful submission into an ambiguous timeout.
    if args[0] != 'status':
        args.insert(0,'--no-block')
    result = subprocess.run(['/usr/bin/systemctl', '--no-pager', '--full', *args],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=9)
    if result.returncode and args[0] != 'status':
        raise RuntimeError('unit operation failed')
    return result.stdout


def snapshot():
    # Only hdapp reads the data volume. Copy under the writer lock, release before SSH.
    root = Path('/var/lib/hdlogs/data/logs')
    buf = io.BytesIO()
    with (root/'.log.lock').open('rb') as lock, tarfile.open(fileobj=buf, mode='w') as tar:
        fcntl.flock(lock, fcntl.LOCK_SH)
        for path in sorted(root.rglob('*')):
            if path.is_file() and not path.is_symlink():
                tar.add(path, arcname=str(path.relative_to(root)), recursive=False)
    return buf.getvalue()


def serve(mode):
    request = sys.stdin.buffer.readline(80)
    if not request.endswith(b'\n'):
        raise ValueError('incomplete command')
    words = request.decode('ascii').split()
    if mode == 'admin' and os.getuid() == 0:
        data = admin(words)
    elif mode == 'logs' and os.getuid() == 981 and words == ['export']:
        data = snapshot()
    else:
        raise PermissionError()
    sys.stdout.buffer.write(len(data).to_bytes(8, 'big')+data)


def client(words):
    export = words == ['export']
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(16)
        sock.connect('/run/server1-'+('logs' if export else 'admin')+'.sock')
        sock.sendall((' '.join(words)+'\n').encode('ascii'))
        with sock.makefile('rb') as stream:
            if words == ['utc']:
                if stream.readline(6) != b'UTC?\n':
                    raise ValueError('clock already set or denied')
                print('UTC?', flush=True)
                sock.sendall(sys.stdin.buffer.readline(21))
            header = stream.read(8)
            size = int.from_bytes(header, 'big')
            if len(header) != 8 or size > 10 << 20:
                raise ValueError('operation refused')
            data = stream.read(size)
            if len(data) != size:
                raise ValueError('short response')
    if export:
        # Build the final tar as lab, with the same journal access as an ordinary login.
        journal = subprocess.check_output(['journalctl','--utc','--no-pager','-o','short-iso-precise'],
                                          timeout=12)
        buf = io.BytesIO(data)
        with tarfile.open(fileobj=buf, mode='a') as tar:
            member = tarfile.TarInfo('journal.txt')
            member.size, member.mtime = len(journal), int(time.time())
            tar.addfile(member, io.BytesIO(journal))
        data = buf.getvalue()
    sys.stdout.buffer.write(data)


if __name__ == '__main__':
    if sys.argv[1:] in (['admin'], ['logs']):
        serve(sys.argv[1])
    elif sys.argv[1] == 'client':
        client(sys.argv[2:])
