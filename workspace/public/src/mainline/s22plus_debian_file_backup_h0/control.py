"""Offline/control-machine verification for the candidate file stream."""
import hashlib
import socket
import threading
import time
import uuid
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from mainline.s22plus_native_data_backup_h0 import receive_tls as base

def check(condition, reason):
    if not condition: raise ValueError(reason)

def signed(stream, cert, nonce, boot, rate, label, length):
    read=base.frame.exact
    check(read(stream,8)==label,'wrong signed stage')
    body=read(stream,length) if length else b''
    size=read(stream,1)[0]
    check(8<=size<=72,'invalid signature length')
    sig=read(stream,size)
    identity=cert.fingerprint(hashes.SHA256())
    cert.public_key().verify(sig,b'S22-FILE-CONTROL-v1'+label+identity+nonce+boot+rate+body,ec.ECDSA(hashes.SHA256()))
    return body,sig

CALIBRATION_SECONDS = 30

def measure_calibration(stream, control, nonce, record, deadline_ns):
    """Stop a silent USB stream at the absolute post-route cutoff, including partial records."""
    def remaining():
        return (deadline_ns-time.clock_gettime_ns(time.CLOCK_BOOTTIME))/1e9
    def expire():
        try: control.shutdown(socket.SHUT_RDWR)
        except OSError: pass
    budget=remaining()
    if budget<=0: raise TimeoutError('file calibration deadline')
    timer=threading.Timer(budget,expire)
    timer.daemon=True
    timer.start()
    try:
        try: rate=base.measure(stream,control,nonce,record)
        except (EOFError,OSError,ValueError) as e:
            if remaining()<=0: raise TimeoutError('file calibration deadline') from e
            raise
    finally:
        timer.cancel()
        timer.join()
    if remaining()<=0: raise TimeoutError('file calibration deadline')
    return rate

def capture(control, expected, nonce, route_record, permit, collect_ssh, before_ack, *, on_calibration, owner_deadline_ns):
    read=base.frame.exact
    check(len(nonce)==32 and nonce!=bytes(32),'fresh nonce')
    cert=x509.load_der_x509_certificate(control.getpeercert(binary_form=True))
    check(control.version()=='TLSv1.3' and cert.fingerprint(hashes.SHA256())==expected,'control peer')
    control.sendall(b'S22BKREQ'+nonce)
    with control.makefile('rb') as stream:
        check(read(stream,72)==b'S22BKHEL'+expected+nonce,'hello binding')
        boot=read(stream,36)
        check(str(uuid.UUID(boot.decode())).encode()==boot,'boot identity')
        route=base.receive_route(stream,cert,nonce,boot)
        route_time=time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        route_record(route)
        base.admit_route(route)
        rate=measure_calibration(stream,control,nonce,on_calibration,
                                 min(owner_deadline_ns,route_time+CALIBRATION_SECONDS*1_000_000_000))
        check(0<int.from_bytes(rate,"big")<=1<<32,"unusable measured rate")
        on_calibration(dict(event='witness_wait',at_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME),
                            calibrated_Bps=int.from_bytes(rate,'big')))
        stamp,wsig=signed(stream,cert,nonce,boot,rate,b'S22FWIT1',8)
        check(60000<=int.from_bytes(stamp,'big')<240000,'witness window')
        permit(boot,rate,stamp,wsig)
        control.sendall(b'S22FGO01'+nonce)
        _,ready=signed(stream,cert,nonce,boot,rate,b'S22FRDY1',0)
        length,digest=collect_ssh()
        body,signature=signed(stream,cert,nonce,boot,rate,b'S22FFIN1',40+252)
        result=length.to_bytes(8,'big')+bytes.fromhex(digest)
        check(0<length<=8<<30 and body[:40]==result,'archive digest or byte count')
        gate=body[40:]
        import re
        check(re.fullmatch(rb'g0q-final-gate-v1 00000000(?: [a-f0-9]{8}){25}\n',gate),'gate write count or shape')
        before_ack()
        control.sendall(b'S22FACK1'+result)
        check(read(stream,48)==b'S22FEND1'+result,'missing end')
        return dict(nonce=nonce.hex(),boot_id=boot.decode(),rate=rate.hex(),witness=stamp.hex(),witness_signature=wsig.hex(),ready_signature=ready.hex(),
                    size=length,digest=digest,gate=gate.decode(),signature=signature.hex())

def verify_final(cert, nonce, boot, rate, witness, proof):
    """Revalidate terminal evidence against the retained intent, permit and SSH bytes."""
    check(proof['nonce']==nonce.hex() and proof['boot_id']==boot and proof['rate']==rate.to_bytes(8,'big').hex(), 'control receipt binding')
    stamp=bytes.fromhex(proof['witness'])
    check(len(stamp)==8 and 60000<=int.from_bytes(stamp,'big')<240000 and stamp.hex()==witness,'receipt witness')
    gate=proof['gate'].encode('ascii')
    import re
    check(re.fullmatch(rb'g0q-final-gate-v1 00000000(?: [a-f0-9]{8}){25}\n',gate),'retained write gate')
    check(type(proof['size'])==int and 0<proof['size']<=8<<30 and re.fullmatch('[0-9a-f]{64}',proof['digest']),'retained archive dimensions')
    final=proof['size'].to_bytes(8,'big')+bytes.fromhex(proof['digest'])+gate
    context=cert.fingerprint(hashes.SHA256())+nonce+boot.encode('ascii')+rate.to_bytes(8,'big')
    for label,body,key in ((b'S22FWIT1',stamp,'witness_signature'),(b'S22FRDY1',b'','ready_signature'),(b'S22FFIN1',final,'signature')):
        cert.public_key().verify(bytes.fromhex(proof[key]),b'S22-FILE-CONTROL-v1'+label+context+body,ec.ECDSA(hashes.SHA256()))
