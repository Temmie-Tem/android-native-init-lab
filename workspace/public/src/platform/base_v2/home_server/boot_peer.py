"""QEMU only. An unprivileged local client of the real RAM enrollment socket.
An isolated fixture key is mounted before PID 1 changes root. No grant lookup.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

sys.path.insert(0,'/')
import server5_keys as endpoint

boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
key=bytes.fromhex(sys.argv[1])
policy=endpoint.POLICY
# Deliberately request a different command. The self key must only return UID.
probe=subprocess.check_output(['ssh','-F','/dev/null','-p','2222','-i','/run/self',
       '-oBatchMode=yes','-oIdentitiesOnly=yes','-oStrictHostKeyChecking=yes',
       '-oUserKnownHostsFile=/run/known_hosts','lab@localhost','false'],timeout=7)
assert probe==b'1000\n'
print('BOOT_FORCED_UID',flush=True)
os.setgroups([])
os.setgid(1000)
os.setuid(1000)
while not Path('/slot/closed').exists():
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
        sock.settimeout(10)
        sock.connect(endpoint.SOCKET)
        with sock.makefile('rb') as stream:
            nonce=bytes.fromhex(stream.readline(66).decode())
            assert len(nonce)==32
            start=int.from_bytes(nonce[:8],'big')
            fields=(boot,start,start+policy['duration_ms'],policy['blocks'],policy['flushes'],
                    policy['scope'],'1'*64)
            body=(' '.join(map(str,fields))+'\n').encode()
            sock.sendall(endpoint.enroll(key,nonce,'permit',body))
            assert stream.readline(16)==b'updated\n'
    print('BOOT_PERMIT',policy['blocks'],policy['flushes'],flush=True)
    time.sleep(int(sys.argv[2]))
