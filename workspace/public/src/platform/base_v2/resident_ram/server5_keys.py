"""Operator enrollment. A lab shell alone cannot change the root-owned list."""
import base64
import fcntl
import hmac
import os
from pathlib import Path
import socket
import sys

SOCKET='/run/server5-keys.sock'
STORE=Path('/etc/ssh/operators')
TAG=b'S5 operator list v1\x00'


def parse(data, *, verify=True):
    if len(data)>65536 or b'\x00' in data:
        raise ValueError('invalid operator list')
    result=[]
    for raw in data.split(b'\n'):
        line=raw.strip(b' \r\t')
        if not line or line.startswith(b'#'):
            continue
        words=line.split(None,2)
        if len(words)<2 or len(line)>4096 or any(c<32 and c!=9 for c in line):
            raise ValueError('bad key line')
        kind,enc=words[:2]
        if kind not in (b'ssh-ed25519',b'ssh-rsa',b'ecdsa-sha2-nistp256',b'ecdsa-sha2-nistp384',b'ecdsa-sha2-nistp521'):
            raise ValueError('unsupported public key format or options')
        decoded=base64.b64decode(enc,validate=True)
        key=kind+b' '+enc+b'\n'
        if (not decoded.startswith(len(kind).to_bytes(4,'big')+kind)
                or base64.b64encode(decoded)!=enc or key in result or len(result)>=32):
            raise ValueError('invalid or duplicate key')
        if verify:
            from cryptography.hazmat.primitives.serialization import load_ssh_public_key, Encoding, PublicFormat
            public=load_ssh_public_key(key.strip())
            if (public.public_bytes(Encoding.OpenSSH,PublicFormat.OpenSSH)!=key.strip()
                    or kind==b'ssh-rsa' and public.key_size<2048):
                raise ValueError('invalid public key')
        result.append(key)
    return b''.join(result)


def enroll(secret,nonce,op,public):
    cmd=op.encode()+b' '+public
    return hmac.digest(secret,TAG+nonce+cmd,'sha256').hex().encode()+b' '+cmd


def serve():
    nonce=os.urandom(32)
    print(nonce.hex(),flush=True)
    line=sys.stdin.buffer.readline(4600)
    tag,op,public=line.split(b' ',2)
    secret=Path('/etc/ssh/enroll').read_bytes()
    if (op not in (b'add',b'remove') or not public.endswith(b'\n') or not public.strip()
            or not hmac.compare_digest(line,enroll(secret,nonce,op.decode(),public))
            or parse(public,verify=False)!=public):
        raise ValueError('denied')
    with open('/run/server5-lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        keys=STORE.read_bytes().splitlines(keepends=True)
        if op==b'add':
            keys.append(public)
        else:
            keys.remove(public)
        data=parse(b''.join(keys),verify=False)
        if STORE==Path('/slot/operators'):
            # Only RAM systemd can reach this socket. The storage owner
            # acknowledges after a durable update and authenticated readback.
            with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as owner:
                owner.settimeout(8)
                owner.connect('/slot/enroll')
                if owner.send(b'K'+data)!=1+len(data) or owner.recv(2)!=b'K':
                    raise ValueError('check=key_commit value=uncertain limit=ack')
        else:
            tmp=STORE.with_suffix('.next')
            tmp.write_bytes(data)
            tmp.chmod(0o644)
            tmp.replace(STORE)
    print('updated',flush=True)


def relay():
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(12)
        sock.connect(SOCKET)
        with sock.makefile('rb') as stream:
            sys.stdout.buffer.write(stream.readline(66))
            sys.stdout.buffer.flush()
            sock.sendall(sys.stdin.buffer.readline(4600))
            if stream.readline(16)!=b'updated\n':
                raise ValueError('change refused')
            print('updated')


if __name__=='__main__':
    if sys.argv[1:]==['serve'] and os.getuid()==0:
        serve()
    elif sys.argv[1:]==['relay']:
        relay()
    else:
        sys.exit(2)
