"""One station LAN address and peer, one Debian CONNECT destination. No TLS termination."""
import contextlib
import ipaddress
import select
import socket
import socketserver
import threading
import time

SITE=b'deb.debian.org'
TARGET=SITE+b':443'


def require(test,name):
    if not test: raise ValueError(name)


def read(s,n):
    require(0<=n<=16384,'length')
    data=bytearray()
    while len(data)<n:
        part=s.recv(n-len(data))
        require(part,'truncated')
        data+=part
    return bytes(data)


def hello(s):
    header=read(s,5)
    require(header[:2]==b'\x16\x03','TLS')
    data=read(s,int.from_bytes(header[3:],'big'))
    pos=0
    def take(n):
        nonlocal pos
        pos+=n
        require(pos<=len(data),'hello length')
        return data[pos-n:pos]
    def size(n): return int.from_bytes(take(n),'big')
    require(size(1)==1 and size(3)==len(data)-4,'single ClientHello')
    take(34)
    for n in (1,2,1): take(size(n))
    require(size(2)==len(data)-pos,'extensions length')
    selected=[]
    while pos<len(data):
        kind=size(2)
        body=take(size(2))
        if kind==0: selected.append(body)
        require(kind!=0xfe0d,'encrypted name')
    name=b'\0'+len(SITE).to_bytes(2,'big')+SITE
    require(selected==[len(name).to_bytes(2,'big')+name],'SNI')
    return header+data


def request(s):
    data=b''
    while len(data)<4096 and not data.endswith(b'\r\n\r\n'): data+=read(s,1)
    require(data.endswith(b'\r\n\r\n'),'header length')
    line,*fields=data[:-4].split(b'\r\n')
    require(line in (b'CONNECT '+TARGET+b' HTTP/1.1',b'CONNECT '+TARGET+b' HTTP/1.0'),'CONNECT')
    for field in fields:
        k,sep,v=field.partition(b':')
        require(sep and k.lower() in (b'host',b'user-agent',b'proxy-connection',b'connection'),'header')
        if k.lower()==b'host': require(v.strip() in (SITE,TARGET),'host')


def serve(s):
    s.settimeout(10)
    request(s)
    s.sendall(b'HTTP/1.1 200 Connection established\r\n\r\n')
    first=hello(s)
    # No caller-provided DNS labels, no second resolver lookup at connect.
    results=socket.getaddrinfo(SITE.decode(),443,socket.AF_INET,socket.SOCK_STREAM)
    require(results and all(ipaddress.ip_address(x[4][0]).is_global and
                            not ipaddress.ip_address(x[4][0]).is_multicast for x in results),'DNS')
    with socket.socket() as upstream:
        upstream.settimeout(10)
        upstream.connect(results[0][4])
        upstream.sendall(first)
        deadline=time.monotonic()+180
        budget=256<<20
        while time.monotonic()<deadline and budget>0:
            incoming,_,_=select.select([s,upstream],[],[],10)
            if not incoming: return
            for sender in incoming:
                data=sender.recv(min(65536,budget))
                if not data:return
                budget-=len(data)
                (s if sender==upstream else upstream).sendall(data)


@contextlib.contextmanager
def relay(host,peer,live):
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            if self.client_address[0]!=str(peer) or not live(): return
            try: serve(self.request)
            except (ValueError,OSError) as error:
                print('Mirror refused',str(error) if isinstance(error,ValueError) else error.errno,flush=True)
    class Pool(socketserver.ThreadingTCPServer):
        daemon_threads=True
        allow_reuse_address=True
        def verify_request(self,s,address):
            return address[0]==str(peer) and threading.active_count()<7
    with Pool((str(host),3143),Handler) as server:
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try: yield
        finally:
            server.shutdown()
            t.join()


def test():
    """No Internet or bound ports. Real TLS library input over a socket pair."""
    import ssl
    def feed(fn,data,expected):
        left,right=socket.socketpair()
        with left,right:
            left.sendall(data)
            left.shutdown(socket.SHUT_WR)
            try: fn(right)
            except ValueError: ok=False
            else: ok=True
            assert ok==expected
    valid=b'CONNECT '+TARGET+b' HTTP/1.1\r\nHost: '+TARGET+b'\r\n\r\n'
    feed(request,valid,True)
    for x in (valid.replace(b'443',b'80'),valid.replace(SITE,b'other.invalid'),valid[:-1],
              valid.replace(b'CONNECT',b'GET'),valid.replace(b'Host:',b'Location:')):
        feed(request,x,False)
    for site in (SITE.decode(),'other.invalid',None):
        out=ssl.MemoryBIO()
        client=ssl.create_default_context().wrap_bio(ssl.MemoryBIO(),out,server_hostname=site)
        try:client.do_handshake()
        except ssl.SSLWantReadError:pass
        packet=out.read()
        feed(hello,packet,site==SITE.decode())
        feed(hello,packet[:-1],False)
    print('CONNECT and TLS allow/deny PASS')


if __name__=='__main__':
    test()
