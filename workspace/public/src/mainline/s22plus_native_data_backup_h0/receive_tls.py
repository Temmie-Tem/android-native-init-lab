"""Consume one backup from an already authenticated TLS connection in a fresh private directory."""
import hashlib
import os
import re
import secrets
import struct
import uuid
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from pathlib import Path
from . import model_receive as frame

class Transcript:
    def __init__(self, stream, digest):
        self.stream = stream
        self.digest = digest
    def read(self, count):
        data = self.stream.read(count)
        self.digest.update(data)
        return data

def measure(stream, conn, nonce):
    for index in range(2):
        digest=hashlib.sha256(nonce+bytes([index]))
        for _ in range(256):
            digest.update(frame.exact(stream,65536))
        conn.sendall(b'S22BKCAL'+digest.digest())
    if frame.exact(stream,8)!=b'S22BKRAT':
        raise ValueError('calibration receipt differs')
    return frame.exact(stream,8)

def receive(conn, staging, server_sha256, *, model=False, model_oracle=None, nonce=None, before_permit=None, before_ack=None):
    if conn.version() != 'TLSv1.3' or hashlib.sha256(conn.getpeercert(binary_form=True)).digest() != server_sha256:
        raise ValueError('server certificate differs')
    if not model and model_oracle is not None:
        raise ValueError('model oracle on handset')
    nonce = secrets.token_bytes(32) if nonce is None else nonce
    if len(nonce)!=32 or nonce==bytes(32):raise ValueError("invalid request nonce")
    conn.sendall(b'S22BKREQ' + nonce)
    with conn.makefile('rb') as stream:
        if frame.exact(stream,72) != b'S22BKHEL'+server_sha256+nonce:
            raise ValueError('challenge or candidate mismatch')
        boot = frame.exact(stream,36)
        if str(uuid.UUID(boot.decode())).encode()!=boot:
            raise ValueError('invalid boot identity')
        measured=measure(stream,conn,nonce)
        if before_permit:before_permit(boot.decode(),int.from_bytes(measured,'big'))
        conn.sendall(b'S22BKGO1'+nonce)
        transcript = hashlib.sha256(server_sha256 + nonce + boot + measured)
        wire = Transcript(stream,transcript)
        target = Path(staging)
        flags = os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_CREAT|os.O_EXCL
        with os.fdopen(os.open(target,flags,0o600),'w+b',buffering=0) as dst:
            dst.truncate(frame.BLOCKS*frame.BLOCK_BYTES)
            first = frame.ranges(wire,1)
            for number in (1,2):
                if number==2 and frame.ranges(wire,2)!=first:
                    raise ValueError('second map differs')
                digest=hashlib.sha256()
                for start, count in first:
                    digest.update(struct.pack('<QQ',start,count))
                    dst.seek(start*frame.BLOCK_BYTES)
                    left=count*frame.BLOCK_BYTES
                    while left:
                        buf=frame.exact(wire,min(65536,left))
                        if number==2:
                            if dst.read(len(buf))!=buf: raise ValueError('second pass differs from staging')
                        elif buf.count(0)==len(buf): dst.seek(len(buf),os.SEEK_CUR)
                        elif dst.write(buf)!=len(buf): raise OSError('short destination write')
                        digest.update(buf);left-=len(buf)
                if model_oracle is not None and digest.hexdigest()!=model_oracle:
                    raise ValueError('independent model digest differs')
                if number==1:
                    os.fsync(dst.fileno())
                    initial=digest.digest()
                elif digest.digest()!=initial: raise ValueError('pass digest mismatch')
        if frame.exact(stream,8)!=b'S22BKGAT': raise ValueError('missing final gate')
        gate=frame.exact(stream,frame.exact(stream,1)[0])
        if model:
            if gate!=b'virtio-ro-zero-writes':raise ValueError('wrong VM write counter')
        elif not re.fullmatch(rb'g0q-final-gate-v1 00000000(?: [0-9a-f]{8}){25}\n',gate):
            raise ValueError('invalid physical gate')
        transcript.update(gate)
        digest=transcript.digest()
        if frame.exact(stream,32)!=digest:raise ValueError('terminal transcript differs')
        signature=frame.exact(stream,frame.exact(stream,1)[0])
        public=x509.load_der_x509_certificate(conn.getpeercert(binary_form=True)).public_key()
        public.verify(signature,b'S22-FYG8-BACKUP-FINAL-v1'+digest,ec.ECDSA(hashes.SHA256()))
        if before_ack:before_ack()
        conn.sendall(b'S22BKACK'+digest)
        if frame.exact(stream,40)!=b'S22BKEND'+digest or stream.read(1):
            raise ValueError('completion receipt differs')
    return dict(boot_id=boot.decode(),ranges=len(first),allocation=[list(v) for v in first],blocks=sum(n for _,n in first),
                server_sha256=server_sha256.hex(),nonce=nonce.hex(),calibrated_Bps=int.from_bytes(measured,'big'),
                signature=signature.hex(),source_sha256=initial.hex(),transcript_sha256=digest.hex(),gate=gate.decode())


def verify_saved(staging, proof, cert):
    """Reopen the sparse capture and reconstruct the signed wire transcript offline."""
    import io
    import stat
    candidate = cert.fingerprint(hashes.SHA256())
    if proof['server_sha256'] != candidate.hex():
        raise ValueError('saved certificate differs')
    nonce = bytes.fromhex(proof['nonce'])
    boot = str(uuid.UUID(proof['boot_id'])).encode('ascii')
    if len(nonce) != 32 or not any(nonce) or not 0 < proof['calibrated_Bps'] <= 1 << 32:
        raise ValueError('invalid saved calibration or session')
    transcript = hashlib.sha256(candidate + nonce + boot + struct.pack('>Q', proof['calibrated_Bps']))
    rows = proof['allocation']
    if not 0 < len(rows) == proof['ranges'] <= frame.MAX_RUNS:
        raise ValueError('saved map count differs')
    entries = b''.join(struct.pack('<II', start, count) for start,count in rows)
    target = Path(staging)
    with os.fdopen(os.open(target, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC), 'rb') as data:
        before = os.fstat(data.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or
                before.st_size != frame.BLOCKS * frame.BLOCK_BYTES or
                before.st_uid != os.getuid() or before.st_mode & 0o077):
            raise ValueError('unexpected private sparse file')
        for number in (1,2):
            header = b'S22BKH01' + struct.pack('<II',number,len(rows)) + entries
            spans = frame.ranges(io.BytesIO(header),number)
            if sum(count for _, count in spans) != proof['blocks']:
                raise ValueError('saved block count differs')
            transcript.update(header)
            source = hashlib.sha256()
            for start,count in spans:
                data.seek(start*frame.BLOCK_BYTES)
                source.update(struct.pack('<QQ',start,count))
                left=count*frame.BLOCK_BYTES
                while left:
                    piece = frame.exact(data,min(left,1<<20))
                    transcript.update(piece)
                    source.update(piece)
                    left -= len(piece)
            if source.hexdigest() != proof['source_sha256']:
                raise ValueError('saved allocation digest differs')
        def identity(record):
            return (record.st_dev,record.st_ino,record.st_size,record.st_ctime_ns,record.st_mtime_ns)
        if identity(before)!=identity(os.fstat(data.fileno())) or identity(before)!=identity(target.lstat()):
            raise ValueError('staging changed during verification')
    transcript.update(proof['gate'].encode('ascii'))
    if transcript.hexdigest()!=proof['transcript_sha256']:
        raise ValueError('saved bytes do not reproduce the signed transcript')
    cert.public_key().verify(bytes.fromhex(proof['signature']),b'S22-FYG8-BACKUP-FINAL-v1'+transcript.digest(),
                             ec.ECDSA(hashes.SHA256()))
    return source.hexdigest()
