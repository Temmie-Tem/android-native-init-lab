"""Build the RAM subtree from selected files of the retained trixie VM disk."""
from pathlib import Path
import os
import re
import subprocess as sp

HERE = Path(__file__).resolve().parent
LIB = 'usr/lib/aarch64-linux-gnu'


def systemd_unit(after, start, options=''):
    return (f'[Unit]\nDefaultDependencies=no\nRequires={after}\nAfter={after}\n'
            f'[Service]\nStandardOutput=null\nStandardError=journal\n{options}ExecStart={start}\n')


def subtree(src, public):
    rows = {}

    def add(name, data=b'', mode=0o40755, uid=0):
        key = 'debian/'+name if name else 'debian'
        if key in rows:
            return
        if name:
            add(name.rpartition('/')[0])
        rows[key] = (data, mode, uid, 0, 0)

    def config(name, data):
        add(name, data.encode(), 0o100644)

    def link(name, target):
        add(name, target.encode(), 0o120777)

    for prefix in ('usr', 'etc'):
        for path in sorted((src/prefix).rglob('*')):
            if path.is_file():
                add(str(path.relative_to(src)), path.read_bytes(),
                    0o100755 if path.stat().st_mode & 0o100 else 0o100644)
    for name in ('dev','sys','proc','run','root','var/log','var/lib','etc/ssh','etc/systemd/system'):
        add(name)
    add('tmp', mode=0o41777)
    add('home/lab', mode=0o40700, uid=1000)
    for name in ('bin','sbin','lib'):
        link(name,'usr/'+name)
    link('usr/lib/ld-linux-aarch64.so.1','aarch64-linux-gnu/ld-linux-aarch64.so.1')
    link('usr/sbin/init','../lib/systemd/systemd')
    link('etc/os-release','../usr/lib/os-release')
    link('var/run','../run')
    for name in 'sh cat grep id head mkdir readlink cmp wget ip sleep touch mount ls echo uname df ps'.split():
        link('usr/bin/'+name,'busybox')
    config('etc/machine-id','')
    config('etc/hostname','s20-resident\n')
    config('etc/nsswitch.conf','passwd: files\ngroup: files\nhosts: files\n')
    config('etc/hosts',os.linesep.join(['.'.join(map(str,(127,0,0,1)))+' localhost s20-resident','']))
    config('etc/passwd','root:*:0:0::/root:/bin/sh\nlab:*:1000:1000::/home/lab:/bin/sh\n'
           'sshd:*:996:65534::/run/sshd:/bin/sh\nwww-data:*:33:33::/:/bin/sh\n'
           'nobody:*:65534:65534::/:/bin/sh\n')
    config('etc/group','root:x:0:\ntty:x:5:\nlab:x:1000:\nwww-data:x:33:\nnogroup:x:65534:\n'
           'systemd-journal:x:999:\nadm:x:4:\n')
    config('etc/systemd/system.conf','[Manager]\nRuntimeWatchdogSec=0\nRebootWatchdogSec=0\nKExecWatchdogSec=0\n')
    config('etc/systemd/journald.conf','[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\nRuntimeMaxFileSize=2M\n'
           'RateLimitIntervalSec=30s\nRateLimitBurst=200\n')
    config('etc/ssh/lab.pub',public.read_text())
    config('etc/ssh/sshd_config','''Port 2222
AddressFamily inet
HostKey /etc/ssh/host
PidFile /run/sshd.pid
AuthorizedKeysFile /etc/ssh/lab.pub
AllowUsers lab
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
DisableForwarding yes
PermitUserRC no
UsePAM no
''')
    config('etc/nginx.conf','''daemon off;
user www-data;
pid /run/http.pid;
error_log stderr;
events {}
http {
    access_log off;
    client_body_temp_path /run/client;
    proxy_temp_path /run/proxy;
    fastcgi_temp_path /run/fastcgi;
    uwsgi_temp_path /run/uwsgi;
    scgi_temp_path /run/scgi;
    server {
        listen 8081;
        location = / { return 200 "resident-ok\\n"; }
        location / { return 404; }
    }
}
''')
    units = 'etc/systemd/system/'
    services = 'resident-ssh.service resident-http.service'
    config(units+'resident.target',f'[Unit]\nDefaultDependencies=no\nRequires={services}\nAfter={services}\n')
    config(units+'resident-keys.service',systemd_unit('systemd-journald.service',
           '/bin/sh -e /keys.sh','Type=oneshot\nRemainAfterExit=yes\n'))
    config(units+'resident-ssh.service',systemd_unit('resident-keys.service',
           '/usr/sbin/sshd -D -e -f /etc/ssh/sshd_config'))
    config(units+'resident-http.service',systemd_unit('resident-keys.service',
           '/usr/sbin/nginx -e stderr -c /etc/nginx.conf'))
    return rows
