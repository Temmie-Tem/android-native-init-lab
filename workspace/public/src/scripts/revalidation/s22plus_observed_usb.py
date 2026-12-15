"""FYG8 observed pilot only. No grant, watchdog messages or recovery entry points."""
import collections
import hashlib
import re
import socket
import struct
import threading

from s22plus_native_records_v3 import clock, pin, publish, read, require, verify, host_boot

ROLES = ('observe','cancel')
NAMES = ('client.crt','server.crt','client.key')
FRAME = struct.Struct('<28q')
ROW = struct.Struct('<Q28q')
LIMIT = 1200
NS = 10**9


def contexts(credentials):
    from s22plus_mainline_backup_v1 import tls_context
    from cryptography.hazmat.primitives import hashes
    require(set(credentials)==set(ROLES),'unexpected observer keys')
    result = {}
    for role in ROLES:
        require(set(credentials[role])==set(NAMES),'role key set')
        ctx,cert = tls_context(dict(credentials=credentials[role]))
        ctx.set_alpn_protocols(['svc1-'+role])
        result[role] = ctx,cert.fingerprint(hashes.SHA256()).hex()
    return result


def exact(sock,n):
    data = bytearray()
    while len(data)<n:
        part = sock.recv(n-len(data))
        if not part:
            raise EOFError
        data.extend(part)
    return bytes(data)


class Stream:
    def __init__(self):
        self.seq = self.drop = self.tick = self.time = self.regular = 0
        self.events = collections.deque()
        self.ring = collections.deque(maxlen=64)
        self.gaps = 0

    def accept(self,at,v):
        seq,tick,drops,event,actor,peak,meter,deci = v[:8]
        require(0<seq<=LIMIT and self.tick<tick<780000 and self.time<at and 0<=drops<seq
                and drops-self.drop==seq-self.seq-1 and seq>self.seq and 0<=event<=3,
                'observer order')
        require(0<=actor<=tick and (peak==-1 or 10<=peak<=1250) and
                ((meter==0 and deci==-1) or (0<meter<=actor and 0<deci<380)) and
                v[8] in (-1,0,1) and min(v[9:16])>=-1 and
                v[25]==int(0<actor<=tick and tick-actor<=2200),'invalid sensor frame')
        require((v[16:25]==(-1,)*9 and v[26:]==(-1,-1)) or
                (v[26:] in ((1,33),(4,33)) and 0<v[16]<=65535 and min(v[17:25])>=0 and
                max(v[17:19]+v[21:25])<=0xffffffff),'invalid TCP fields')
        if event:
            while self.events and tick-self.events[0]>=10000:
                self.events.popleft()
            require(len(self.events)<4,'event rate')
            self.events.append(tick)
        else:
            require(not self.regular or tick-self.regular>=1000,'sample rate')
            self.regular=tick
        if self.time and (at-self.time>=3*NS or tick-self.tick>=3000 or seq!=self.seq+1):
            self.gaps+=1
        while self.ring and at-self.ring[0][0]>30*NS:
            self.ring.popleft()
        self.ring.append((at,v))
        self.seq,self.tick,self.drop,self.time=seq,tick,drops,at


class Channels:
    def __init__(self,credentials,interface,index,local,peer):
        self.keys=contexts(credentials)
        self.interface,self.index,self.local,self.peer=interface,index,local,peer
        self.live=threading.Event()
        self.used=threading.Event()
        self.request=threading.Event()
        self.stop=threading.Event()
        self.stream=Stream()
        self.threads=[]
        self.sockets={}
        self.marker=None

    def start(self,folder,meta,ctx):
        require(not self.threads and meta['variant']=='SESSION' and meta['lan_seconds']==180,
                'wrong observer scope')
        self.folder=folder
        self.meta=meta
        p=read(folder/'consumed.json')
        self.boot=p['boot'].encode()+b'\n'
        self.ctx=ctx.hex()
        require(p['context']==self.ctx and len(self.boot)==37,'observer boot')
        for port,role in enumerate(ROLES,47650):
            t=threading.Thread(target=self.worker,args=(role,port),daemon=True)
            self.threads.append(t)
            t.start()

    def active(self):
        return (not self.stop.is_set() and self.meta['host_boot']==host_boot() and
                clock()<self.meta['end_ns'] and not (self.folder/'stop.json').exists())

    def worker(self,role,port):
        try:
            context,pinned=self.keys[role]
            require(self.active() and socket.if_nametoindex(self.interface)==self.index,'endpoint changed')
            with socket.socket() as raw:
                raw.settimeout(4)
                raw.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,self.interface.encode()+b'\0')
                raw.bind((self.local,0))
                raw.connect((self.peer,port))
                with context.wrap_socket(raw) as conn:
                    self.sockets[role]=conn
                    require(not conn.session_reused and conn.version()=='TLSv1.3' and
                            conn.selected_alpn_protocol()=='svc1-'+role and
                            hashlib.sha256(conn.getpeercert(True)).hexdigest()==pinned and
                            exact(conn,41)==b'SVO1'+self.boot and self.active() and
                            socket.if_nametoindex(self.interface)==self.index,'wrong session')
                    publish(self.folder/('observed-'+role+'.json'),
                            dict(context=self.ctx,role=role,pin=pinned,at=clock()))
                    if role=='observe':
                        self.collect(conn)
                    else:
                        self.live.set()
                        while self.active() and not self.request.wait(.2):
                            pass
                        if self.request.is_set() and self.active() and clock()-self.marker['at']<NS:
                            conn.settimeout(.25)
                            conn.sendall(b'END1'+self.boot)
                            publish(self.folder/'cancel-sent.json',dict(self.marker,sent=clock()))
        except (OSError,ValueError,EOFError) as e:
            if not self.stop.is_set():
                publish(self.folder/('observed-'+role+'-end.json'),dict(at=clock(),error=type(e).__name__))
        finally:
            if role=='cancel':
                self.live.clear()

    def collect(self,conn):
        import os
        conn.settimeout(3)
        with (self.folder/'observer.bin').open('xb',buffering=0) as out:
            last=0
            while self.active() and self.stream.seq<LIMIT:
                raw=exact(conn,FRAME.size)
                at=clock()
                v=FRAME.unpack(raw)
                self.stream.accept(at,v)
                require(out.write(ROW.pack(at,*v))==ROW.size,'partial log')
                if at-last>=NS:
                    os.fsync(out.fileno())
                    last=at

    def timeout(self,trace):
        # Exactly one HTTP producer. Telemetry and disk never gate cancellation.
        if self.used.is_set() or not self.live.is_set() or not self.active():
            return
        if trace.get('phase') not in ('first-byte','headers','body','eof') or 'sent' not in trace:
            return
        self.used.set()
        self.marker=dict(context=self.ctx,at=clock(),request=trace['sequence'],phase=trace['phase'],
                         body_bytes=trace['body_bytes'],port=trace['port'],last_seq=self.stream.seq)
        self.request.set()

    def close(self):
        self.stop.set()
        for conn in tuple(self.sockets.values()):
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        for t in self.threads:
            t.join(.25)


def terminal(raw):
    return re.fullmatch(rb'I1 1 E1 109 [1-4] (?:0|[1-9][0-9]?|1[0-7][0-9]|180) (?:0|[1-9][0-9]{0,2})\n',raw) is not None


def receipt(folder, permit, facts):
    """Bind independent progress and optional diagnostics. No measurement inference from DONE."""
    refs={}
    for name in ('observed-observe.json','observed-cancel.json','observed-observe-end.json',
                 'observed-cancel-end.json','cancel-sent.json','early-report.json','observer.bin'):
        path=folder/name
        if path.is_file() and path.stat().st_size:
            refs[name]=pin(path)
    if facts['session_end']!='DISARMED':
        return dict(kind='UNCONFIRMED',records=refs)
    frame=read(verify(facts['idle_report']))
    raw=bytes.fromhex(frame['raw'])
    if raw.startswith(b'I1 1 L1 '):
        require('early-report.json' not in refs,'conflicting observed terminal')
        return dict(kind='L1',records=refs)
    require(terminal(raw) and 'early-report.json' in refs and 'cancel-sent.json' in refs,
            'partial terminal not bound')
    partial=read(verify(refs['early-report.json']))
    cancel=read(verify(refs['cancel-sent.json']))
    result=read(verify(facts['lan_observations']['lan-result.json']))
    intent=read(verify(facts['lan_observations']['lan-intent.json']))
    failure=result['failure']
    applied=read(verify(refs['observed-cancel.json']))
    require(partial=={k:frame[k] for k in ('context','steps','raw')} and
            frame['context']==permit['context']==cancel['context']==applied['context']==intent['context']==result['context']
            and applied['role']=='cancel' and result['step']==intent['step'] and intent['image']==permit['image']
            and result['status']=='INCOMPLETE' and result['error']=='TimeoutError'
            and failure['sequence']==cancel['request']==result['count']+1
            and failure['phase']==cancel['phase'] and failure['phase'] in ('first-byte','headers','body','eof')
            and failure['port']==cancel['port'] and failure['body_bytes']==cancel['body_bytes']
            and permit['at']<=applied['at']<=failure['start']<=failure['sent']<=cancel['at']<=cancel['sent']
            and cancel['sent']-cancel['at']<2*NS and cancel['sent']<=frame['at']<=facts['disarm_verified_at'],
            'inconsistent early return')
    return dict(kind='EARLY_DISARMED',records=refs)


def reduce_stream(folder,permit,proof):
    """Read numeric evidence. Never infer program writes, RSSI, association or the physical cause."""
    records=proof['service_observer']['records']
    control=read(verify(records['observed-observe.json']))
    require(control['context']==permit['context'] and control['role']=='observe','wrong observer binding')
    blob=verify(records['observer.bin'],maximum=LIMIT*ROW.size).read_bytes()
    require(0<len(blob)<=LIMIT*ROW.size and len(blob)%ROW.size==0,'partial observer evidence')
    stream=Stream()
    rows=[]
    for row in ROW.iter_unpack(blob):
        require(row[0]>=control['at'],'sample before authentication')
        stream.accept(row[0],row[1:])
        rows.append((row[0],row[1:]))
    def present(index):
        return [x[index] for _,x in rows if x[index]>=0]
    result=dict(samples=len(rows),ring=len(stream.ring),gaps=stream.gaps,drops=stream.drop,
                actor_samples=sum(v[25] for _,v in rows),tcp_samples=len(present(16)),
                wlan_samples=len(present(8)),temperature_samples=len(present(5)),
                battery_samples=len({v[6] for _,v in rows if v[6]>0}),
                kernel_errors=max(present(14),default=None),overruns=max(present(15),default=None),
                fault_flow='UNAVAILABLE')
    if 'cancel-sent.json' not in records:
        return result
    cancel=read(verify(records['cancel-sent.json']))
    failure=read(verify(proof['lan_observations']['lan-result.json']))['failure']
    flow=[v for at,v in rows if failure['start']<=at<cancel['at'] and v[0]<=cancel['last_seq']
          and v[16]==failure['port'] and v[25]]
    if not flow or len({v[17:19] for v in flow})!=1 or stream.gaps or stream.drop:
        return result
    result.update(fault_flow='DRAINING' if flow[-1][26]==4 else 'ESTABLISHED',
                  observations=[dict(sent=v[19],acked=v[20],unacked=v[21],pending=v[22],retrans=v[23],
                                     state=v[26]) for v in flow])
    return result
