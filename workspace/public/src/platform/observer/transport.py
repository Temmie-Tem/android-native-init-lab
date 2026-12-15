"""Isolated VM host. Control, cancellation and observer own disjoint TLS sessions."""
import os
from queue import Queue, Full
import socket
import subprocess
from threading import Event, Lock, Thread
import time
from contextlib import suppress
from common import (Cancellation, Observer, ROLES, NS, SIZE, HEADER, encode, sha, require,
                    hello, machine)


def subnet():
    # No listener, qdisc or client is allowed on an existing host network.
    require(os.geteuid() == 0 and os.getpid() == 1 and
            os.readlink('/proc/self/ns/net') != os.environ['OUTER_NET'] and
            [name for _, name in socket.if_nameindex()] == ['lo'], 'not isolated')
    def ip(*args):
        subprocess.run(['/usr/sbin/ip', *args], check=True, timeout=3)
    for idx, name in enumerate(('lablan', 'labusb'), 1):
        ip('tuntap', 'add', 'mode', 'tap', 'name', name)
        ip('address', 'add', f'10.70.{idx}.1/30', 'dev', name)
        ip('link', 'set', name, 'up')
    require({name for _, name in socket.if_nameindex()} == {'lo','lablan','labusb'}, 'extra link')


def tc(name, *args):
    require(name in ('lablan','labusb') and os.getpid()==1 and
            os.readlink('/proc/self/ns/net') != os.environ['OUTER_NET'], 'lab qdisc only')
    return subprocess.run(['/usr/sbin/tc', args[0], args[1], 'dev', name, *args[2:]],
                          check=True, timeout=2, capture_output=True).stdout


def cut(name):
    tc(name, 'qdisc', 'add', 'clsact')
    tc(name, 'filter', 'add', 'ingress', 'matchall', 'action', 'drop')


class Evidence:
    """Never perform file writes or sync on the control or observer thread."""
    def __init__(self, path):
        self.queue = Queue(512)
        self.lock = Lock()
        self.failed = Event()
        self.frames = 0
        self.writer = Thread(target=self.write, args=(path,), daemon=True)
        self.writer.start()

    def record(self, event, data, *, reader=None):
        with self.lock:
            at = machine.clock()
            if event=='obs':
                # Validate under the same ordering lock as pre-abort, before publication.
                reader.receive(data.encode('ascii'),at)
                self.frames += 1
            if event=='pre-abort':
                data = [*data,self.frames]
            try:
                self.queue.put_nowait([at, event, data])
            except Full:
                self.failed.set()
            return at

    def write(self, path):
        try:
            with path.open('xb', buffering=0) as out:
                last = 0
                while True:
                    item = self.queue.get()
                    if item is None:
                        os.fsync(out.fileno())
                        return
                    data = encode(item)
                    require(len(data)<=1024 and out.write(data)==len(data), 'short journal write')
                    if item[1]=='pre-abort' or item[0]-last>=NS:
                        os.fsync(out.fileno())
                        last = item[0]
        except Exception:
            self.failed.set()

    def close(self):
        self.queue.put_nowait(None)
        self.writer.join(2)
        require(not self.failed.is_set() and not self.writer.is_alive(), 'unconfirmed persistence')


def read_http(sock, run, index, record, blackhole):
    # Match a single fixed body, without persisting application bytes.
    start = machine.clock()
    deadline = start+2*NS
    data = bytearray()
    injected = False
    try:
        sock.settimeout(2)
        sock.connect(('10.70.1.2',8080))
        sock.sendall(b'GET /fixed HTTP/1.0\r\nConnection: close\r\n\r\n')
        while True:
            left = deadline-machine.clock()
            if left<=0:
                raise TimeoutError
            sock.settimeout(left/NS)
            block = sock.recv(65536)
            if not block:
                break
            data.extend(block)
            require(len(data) <= SIZE+len(HEADER), 'HTTP overflow')
            if blackhole is not None and not injected and len(data)>=len(HEADER)+blackhole:
                require(len(data)==len(HEADER)+blackhole, 'missed cut point')
                cut('lablan')
                injected = True
                record('drop-lan', blackhole)
        require(machine.clock()<deadline, 'late GET')
        status = 'ok'
    except TimeoutError:
        status = 'timeout'
    stop = machine.clock()
    size = len(data)-len(HEADER)
    require(data.startswith(HEADER) and 0<=size<=SIZE and
            data[len(HEADER):]==(run.encode()+b'Z'*(SIZE-32))[:size] and
            (status=='timeout' or size==SIZE), 'response integrity')
    record('http',[index, size, start, stop, status])
    return status,size


class Lab:
    def __init__(self, folder, profile, servers):
        self.log = Evidence(folder/'stream.jsonl')
        self.record = self.log.record
        self.profile = profile
        self.case = profile['Case']
        self.channels = {}
        self.servers = servers
        self.ready = Event()
        self.await_work = Event()
        self.stop = Event()
        self.observer = Observer()
        self.failures = []
        self.threads = []
        self.listeners = {}
        for port, role in enumerate(ROLES,4411):
            s = socket.socket()
            s.settimeout(15)
            s.bind(('10.70.2.1',port))
            s.listen(1)
            self.listeners[role] = s
            if role!='observe' or self.case!='disabled':
                self.spawn(self.handle,role)
        self.spawn(self.workload)

    def spawn(self, fn, *args):
        def run():
            try:
                fn(*args)
            except Exception as exc:
                self.failures.append((fn.__name__,type(exc).__name__,str(exc)[:120]))
        t = Thread(target=run, daemon=True)
        t.start()
        self.threads.append(t)

    def handle(self, role):
        ctx, pin = self.servers[role]
        raw, peer = self.listeners[role].accept()
        raw.settimeout(6)
        with raw, ctx.wrap_socket(raw,server_side=True) as c:
            require(peer[0]=='10.70.2.2' and sha(c.getpeercert(True))==pin and
                    c.selected_alpn_protocol()=='lab1-'+role, 'peer mismatch')
            with c.makefile('rb') as f:
                run = self.profile['Run']
                boot = hello(f.readline(128),role,run)
                self.record('bind',[role, run, boot, pin])
                self.channels[role] = (c, boot)
                if role=='control':
                    self.control(c,f)
                elif role=='work':
                    self.await_work.set()
                    self.stop.wait(64)
                else:
                    c.settimeout(3)
                    try:
                        while True:
                            b = f.readline(513)
                            if not b:
                                return
                            require(len(b)<=512, 'frame bound')
                            self.record('obs',b.decode('ascii'),reader=self.observer)
                    except ValueError:
                        self.record('observer-rejected',self.observer.seq)
                    except OSError:
                        if not self.stop.is_set():
                            self.record('observer-unavailable',self.observer.seq)

    def control(self,c,f):
        c.settimeout(7)
        i = 0
        try:
            while True:
                line = f.readline(96)
                if not line:
                    break
                if line.startswith(b'FINAL '):
                    self.record('final',line.decode('ascii'))
                    return
                require(line==f'STEP {i}\n'.encode(),'bad control')
                c.sendall(f'CONT {i}\n'.encode())
                self.record('cont',i)
                if i==0:
                    self.ready.set()
                if (i==0 and self.case=='control-loss') or (i==1 and self.case=='late-close'):
                    break
                i+=1
        except (ValueError,OSError) as exc:
            if not isinstance(exc,OSError) and not self.stop.is_set():
                raise
        self.record('control-lost',i)

    def workload(self):
        require(self.ready.wait(18) and self.await_work.wait(3),'missing handshake')
        p = self.profile
        channel,boot = self.channels['work']
        require(boot==self.channels['control'][1],'different boot for cancellation')
        last = p['Request']
        cancel = Cancellation(p['Run'],boot,p['Nonce'],last)
        # Start at a fixed offset, independent of any observer traffic.
        time.sleep(3 if self.case=='collision' else 1.8)
        for n in range(1,last+1):
            with socket.socket() as sock:
                sock.bind(('10.70.1.1',0))
                loss = p['Cut'] if self.case=='blackhole' and n==last else None
                status,size = read_http(sock,p['Run'],n,self.record,loss)
                if status!='ok':
                    require(n==last,'unexpected early failure')
                    def marker():
                        self.record('pre-abort',[n,size])
                    channel.settimeout(.25)
                    cancel.send(marker,channel)
                    self.record('sent',n)
                    return
        if self.case=='common-loss':
            cut('labusb')
            self.record('drop-usb',1)

    def close(self):
        self.stop.set()
        for listener in self.listeners.values():
            listener.close()
        # Tap shutdown does not guarantee a TCP FIN. Wake pending reads after VM exit.
        for channel,_ in tuple(self.channels.values()):
            with suppress(OSError):
                channel.shutdown(socket.SHUT_RDWR)
        for thread in self.threads:
            thread.join(1)
        self.log.close()
        require(not self.failures and not any(t.is_alive() for t in self.threads),
                'lab handler failed '+repr(self.failures))
