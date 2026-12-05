"""One direct HTTP/1.x GET to the already authenticated station and exact body."""
import hashlib,ipaddress,socket,time
from pathlib import Path

def verify_response(raw,expected):
    if not 0<len(expected)<=1024 or len(raw)>7168:raise ValueError('bounded response required')
    header,sep,body=raw.partition(b'\r\n\r\n')
    if not sep or len(header)>6144 or body!=expected:raise ValueError('HTTP body mismatch')
    lines=header.split(b'\r\n')
    if lines[0] not in (b'HTTP/1.0 200 OK',b'HTTP/1.1 200 OK'):raise ValueError('HTTP status')
    headers={}
    for line in lines[1:]:
        key,colon,value=line.partition(b':')
        if not colon or not key or not all(c in b'abcdefghijklmnopqrstuvwxyz0123456789-' for c in key.lower()):raise ValueError('invalid HTTP header')
        headers.setdefault(key.lower(),[]).append(value.strip())
    if headers.get(b'content-length')!=[str(len(body)).encode()] or b'transfer-encoding' in headers or b'content-encoding' in headers or b'location' in headers:
        raise ValueError('HTTP framing or redirect')
    return {'http_status':200,'body_bytes':len(body),'body_sha256':hashlib.sha256(body).hexdigest()}

def get_once(plan,station,expected,deadline,guard,preserve):
    host=ipaddress.IPv4Interface(plan['host']);station=ipaddress.IPv4Address(station)
    if not host.is_private or station not in host.network or station in (host.ip,host.network.network_address,host.network.broadcast_address) or socket.if_nametoindex(plan['interface'])!=plan['ifindex']:raise ValueError('wrong link')
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,plan['interface'].encode()+bytes(1))
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE,1);sock.bind((str(host.ip),0))
        def check():
            guard();remaining=deadline-time.clock_gettime(time.CLOCK_BOOTTIME)
            if remaining<=0:raise TimeoutError('HTTP observation expired')
            sock.settimeout(min(remaining,5))
        check();sock.connect((str(station),8080))
        if sock.getsockname()[0]!=str(host.ip) or sock.getpeername()!=(str(station),8080):raise ValueError('unexpected endpoint')
        check();sock.sendall(f'GET /retained.txt HTTP/1.0\r\nHost: {station}:8080\r\nConnection: close\r\n\r\n'.encode())
        raw=bytearray()
        complete=False
        try:
            while len(raw)<=7168:
                check()
                block=sock.recv(min(4096,7169-len(raw)))
                if not block:
                    complete=True
                    break
                raw.extend(block)
        finally:
            preserve(dict(raw=raw.hex(),complete=complete))
        if not complete:raise ValueError('oversize HTTP response')
        return bytes(raw)
