"""Only used on the isolated virtio guest cable. No host TCP connections."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'port'))
from server5_pc import update, inspect, parse


def exercise_home(o,d):
    os.chdir(o)
    with tempfile.TemporaryDirectory(dir=o) as tmp:
        key=Path(tmp)/'test'
        sp.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',key],check=True)
        def ssh(channel):
            private,user=(d/'keys/client','lab') if channel<=2 else (key,'operator')
            return ['ssh','-F','/dev/null','-T','-o',f'ProxyCommand=nc -U ch{channel}',
                    '-o','HostKeyAlias=y2q-ram','-o','StrictHostKeyChecking=yes',
                    '-o','UpdateHostKeys=no','-o','UserKnownHostsFile='+str(d/'keys/known_hosts'),
                    '-o','GlobalKnownHostsFile=/dev/null','-o','IdentitiesOnly=yes','-o','IdentityAgent=none',
                    '-o','BatchMode=yes','-o','ConnectTimeout=10','-i',private,user+'@y2q-ram']
        pub=parse(key.with_suffix('.pub').read_bytes())
        secret=(d/'keys/enrollment').read_bytes()
        update(ssh(1),secret,'add',pub)
        out=sp.check_output(ssh(3)+['test "$(id -u)" = 1001 && test ! -w /sys/kernel/y2q_pulse '
                '&& test ! -w /sys/kernel/y2q_panel && test ! -r /etc/ssh/enroll && labctl export'],timeout=16)
        assert inspect(out)['cpu_max_mc']>0
        update(ssh(2),secret,'remove',pub)
        rc=sp.run(ssh(4)+['true'],capture_output=True,timeout=16)
        assert rc.returncode==255 and b'Permission denied' in rc.stderr
        (o/'home.ok').write_text('lease renew refusal rebind add export isolated uid remove denied\n')
