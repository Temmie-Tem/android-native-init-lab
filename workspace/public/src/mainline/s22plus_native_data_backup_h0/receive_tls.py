"""Consume one backup from an already authenticated TLS connection in a fresh private directory."""
import hashlib
import os
import re
import secrets
import struct
import socket
import threading
import time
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

def receive_route(stream, cert, nonce, boot):
    if frame.exact(stream,8)!=b'S22BKMX1':
        raise ValueError('missing USB switch receipt')
    raw=frame.exact(stream,832)
    signature=frame.exact(stream,frame.exact(stream,1)[0])
    peer=cert.fingerprint(hashes.SHA256())
    record=dict(raw=raw.hex(),signature=signature.hex(),boot_id=boot.decode(),nonce=nonce.hex(),peer=peer.hex())
    verify_route_signature(cert,record)
    return record


def verify_route_signature(cert,record):
    peer=cert.fingerprint(hashes.SHA256())
    nonce=bytes.fromhex(record['nonce'])
    raw=bytes.fromhex(record['raw'])
    if peer.hex()!=record['peer'] or len(raw)!=832 or len(nonce)!=32 or raw[:4]!=struct.pack('<I',2):
        raise ValueError('invalid USB route record')
    message=b'S22-FYG8-USB-ROUTE-v1'+peer+nonce+record['boot_id'].encode('ascii')+raw
    cert.public_key().verify(bytes.fromhex(record['signature']),message,ec.ECDSA(hashes.SHA256()))


def admit_route(record):
    """Validate the pre-client snapshot before calibrating or sending GO."""
    from mainline.s22plus_canary_h0 import max77705_route_record as mx
    raw=bytes.fromhex(record['raw'])
    if len(raw)!=mx.SIZE:
        raise ValueError('USB switch snapshot size')
    if raw[35]==1 and raw[40]==mx.GATE.index('stale'):
        # Real V13 outcome: a route payload reached the mailbox but the
        # dispatch window expired before its start strobe. Retain the signed
        # observation, then stop. A later USB endpoint cannot settle it.
        raise ValueError('USB route payload with expired start window')
    out=mx.decode(raw,before_client=True)
    if out['route_writes']:
        if out['write_status']!='ok' or out['write_echo']!=6:
            raise ValueError('USB route outcome uncertain')
        pre=[e for e in out['events'] if e['kind']=='prewrite']
        writes=[e for e in out['events'] if e['kind']=='write']
        if (len(pre)!=1 or len(writes)!=1 or pre[0]['ctrl1']!=mx.OPEN
                or pre[0]['t_ms']>out['write_ms'] or out['write_ms']>=120000
                or writes[0]['t_ms']<out['write_ms'] or writes[0]['bc_status']&0x80==0
                or writes[0]['bc_status']&3 not in (1,2) or writes[0]['cc_status0']&7!=1):
            raise ValueError('USB route gate preconditions differ')
    elif out['adapter']!='ok' and (any(raw[40:48]) or any(raw[48:56])):
        raise ValueError('unidentified adapter carries route state')
    return out


SAMPLE_BYTES = 16 << 20
CHECKPOINT_BYTES = 4 << 20


def measure(stream, conn, nonce, on_progress=None):
    """Report bytes returned by TLS and local ACK timings on the host boot clock."""
    clock = lambda: time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    def record(event, **fields):
        if on_progress is not None:
            on_progress(dict(event=event, at_ns=clock(), sample=sample,
                             received_bytes=received, **fields))

    for sample in (1, 2):
        received = 0
        next_checkpoint = CHECKPOINT_BYTES
        digest = hashlib.sha256(nonce + bytes([sample - 1]))
        record('sample_start')
        while received < SAMPLE_BYTES:
            try:
                # read1 exposes a partial TLS record before the next read can time out.
                chunk = stream.read1(min(65536, SAMPLE_BYTES - received))
                if not chunk:
                    raise EOFError('EOF in calibration sample')
            except (OSError, EOFError) as error:
                record('sample_error', error=type(error).__name__)
                raise
            first = received == 0
            received += len(chunk)
            digest.update(chunk)
            if first or received >= next_checkpoint:
                record('sample_progress')
                if received >= next_checkpoint:
                    next_checkpoint += CHECKPOINT_BYTES
        record('ack_intent')
        ack = b'S22BKCAL' + digest.digest()
        started = clock()
        try:
            conn.sendall(ack)
        except OSError as error:
            record('ack_error', ack_started_ns=started, error=type(error).__name__)
            raise
        record('ack_sent', ack_started_ns=started)

    receipt = bytearray()
    record('rate_wait')
    try:
        while len(receipt) < 16:
            part = stream.read1(16-len(receipt))
            if not part:
                raise EOFError('EOF in calibration rate receipt')
            receipt.extend(part)
            if len(receipt)>=8 and receipt[:8]!=b'S22BKRAT':
                raise ValueError('calibration receipt differs')
    except (OSError, EOFError, ValueError) as error:
        record('rate_error', rate_received_bytes=len(receipt), error=type(error).__name__)
        raise
    record('rate_received', rate_received_bytes=len(receipt))
    return bytes(receipt[8:])


PREP_WAIT_SECONDS = 315
PREP_STAGES = ('go_received', 'module_start', 'module_result', 'partition_result')
PREP_REASONS = ('ok', 'module_open', 'finit_module', 'module_close',
                'partition_receipt_timeout', 'partition_receipt_format', 'partition_node_create',
                'partition_open', 'partition_ioctl', 'partition_geometry', 'write_gate')


def verify_prep(cert, nonce, boot, measured, raw, signature, expected, previous_ms, *, model=False):
    peer = cert.fingerprint(hashes.SHA256())
    cert.public_key().verify(signature, b'S22-FYG8-UFS-PREP-v1'+peer+nonce+boot+measured+raw,
                             ec.ECDSA(hashes.SHA256()))
    stage, reason, ms, error, report_error, worker_rc, worker_step = struct.unpack('<IIQiiii', raw)
    if stage != expected or stage not in range(1,5) or not previous_ms <= ms < 780000:
        raise ValueError('unexpected preparation stage or guest clock')
    if not 0 <= error <= 4095 or not 0 <= report_error <= 4095:
        raise ValueError('invalid preparation errno')
    allowed = {1: (0,), 2: (0,), 3: range(4), 4: (0,4,5,6,7,8,9,10)}
    if reason not in allowed[stage] or bool(error) != bool(reason):
        raise ValueError('inconsistent preparation result')
    if not model and stage>=2 and ms<60000:
        raise ValueError('physical module stage before floor')
    if model and reason in (4,5,6):
        raise ValueError('VM has no physical partition receipt')
    if reason==4 and ms<300000:
        raise ValueError('premature partition wait expiration')
    if reason in (5,9,10) and error!={5:71,9:19,10:71}[reason]:
        raise ValueError('partition rejection errno differs')
    has_worker = stage==3 and not error and not model and not report_error
    if has_worker:
        if not -4095<=worker_rc<=0 or not 0<=worker_step<=12:
            raise ValueError('invalid kernel worker snapshot')
    elif worker_rc or worker_step or (report_error and (stage!=3 or error or model)):
        raise ValueError('unexpected module worker fields')
    return dict(stage=PREP_STAGES[stage-1], guest_boot_ms=ms, reason=PREP_REASONS[reason],
                errno=error, report_errno=report_error, worker_rc=worker_rc if has_worker else None,
                worker_step=worker_step if has_worker else None, raw=raw.hex(), signature=signature.hex())


def receive_prep(stream, conn, cert, nonce, boot, measured, record, *, model=False):
    # One absolute window for all four messages, nested inside the owner's
    # existing N+805 s/grant deadline. Incoming bytes cannot restart it.
    before=conn.gettimeout()
    end=time.clock_gettime_ns(time.CLOCK_BOOTTIME)+PREP_WAIT_SECONDS*1_000_000_000
    expired=threading.Event()
    def expire():
        expired.set()
        try: conn.shutdown(socket.SHUT_RDWR)
        except OSError: pass
    timer=threading.Timer(PREP_WAIT_SECONDS,expire)
    timer.daemon=True
    timer.start()
    last_ms=0
    module=None
    try:
        for expected in range(1,5):
            remaining=(end-time.clock_gettime_ns(time.CLOCK_BOOTTIME))/1e9
            if remaining<=0: raise TimeoutError('UFS preparation deadline expired')
            conn.settimeout(remaining)
            if frame.exact(stream,8)!=b'S22BKUF1': raise ValueError('missing UFS preparation frame')
            raw=frame.exact(stream,32)
            size=frame.exact(stream,1)[0]
            if not 8<=size<=72: raise ValueError('invalid UFS preparation signature size')
            event=verify_prep(cert,nonce,boot,measured,raw,frame.exact(stream,size),expected,last_ms,model=model)
            if time.clock_gettime_ns(time.CLOCK_BOOTTIME)>=end: raise TimeoutError('UFS preparation deadline expired')
            record(event)
            last_ms=event['guest_boot_ms']
            if event['errno']:
                raise ValueError('device preparation failed at '+event['reason']+' (errno '+str(event['errno'])+')')
            if expected==3: module=event
            if expected==4 and module['worker_rc'] is not None and (module['worker_rc'],module['worker_step'])!=(0,12):
                raise ValueError('ready partition contradicts kernel worker result')
        if time.clock_gettime_ns(time.CLOCK_BOOTTIME)>=end:
            raise TimeoutError('UFS preparation deadline expired')
    except (ValueError, OSError, EOFError) as error:
        if expired.is_set() and not isinstance(error,TimeoutError):
            raise TimeoutError('UFS preparation deadline expired') from error
        raise
    finally:
        timer.cancel()
        conn.settimeout(before)


def receive(conn, staging, server_sha256, *, model=False, model_oracle=None, nonce=None, before_permit=None, before_ack=None, on_route=None, on_calibration=None, on_prep=None):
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
        if on_route is not None:
            cert=x509.load_der_x509_certificate(conn.getpeercert(binary_form=True))
            route=receive_route(stream,cert,nonce,boot)
            on_route(route)
            admit_route(route)
        measured=measure(stream,conn,nonce,on_calibration)
        if before_permit:before_permit(boot.decode(),int.from_bytes(measured,'big'))
        conn.sendall(b'S22BKGO1'+nonce)
        if on_prep is not None:
            cert=x509.load_der_x509_certificate(conn.getpeercert(binary_form=True))
            receive_prep(stream,conn,cert,nonce,boot,measured,on_prep,model=model)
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
