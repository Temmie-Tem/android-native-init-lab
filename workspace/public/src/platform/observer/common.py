"""Closed, optional V2 observer. Nothing here opens a device or grants an execution."""
from collections import deque
from pathlib import Path
import json
import re
import sys
from threading import Lock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'v2'))
from lab.files import SCOPE, encode, fingerprint, label, load, mkdir, publish, put, read, require, sha
from lab import machine

SIZE = 1 << 20
HEADER = b'HTTP/1.0 200 OK\r\nContent-Length: 1048576\r\n\r\n'
ROLES = ('control', 'work', 'observe')
FIELDS = ('seq ms drops event sampled request written tcp_valid acked unacked notsent retrans '
          'probes state rto tx rx tx_errors carrier rx_errors wlan battery temp clock kernel_errors').split()
SCHEMA = 'LAB1'
HEX = re.compile('[0-9a-f]{32}')
NS = 10**9
WINDOW = 30 * NS
STALE = 3 * NS


def hello(line, role, run):
    tokens = line.decode('ascii').removesuffix('\n').split(' ')
    require(role in ROLES and line.endswith(b'\n') and len(tokens) == 4 and
            tokens[:3] == [SCHEMA, role, run] and HEX.fullmatch(tokens[3]), 'misbound stream')
    return tokens[3]


def unpack(raw):
    require(type(raw) is bytes and 0 < len(raw) <= 512 and raw.endswith(b'\n'), 'observer envelope')
    values = json.loads(raw)
    require(type(values) is list and len(values) == len(FIELDS) and encode(values) == raw and
            all(type(x) is int and -1 <= x < 2**63 for x in values), 'noncanonical observer frame')
    s = dict(zip(FIELDS, values))
    require(min(values[:15]) >= 0 and s['seq'] > 0 and s['ms'] > 0 and s['event'] <= 3 and
            s['drops'] < s['seq'] and s['request'] <= 8 and s['tcp_valid'] <= 1 and
            s['written'] <= SIZE + len(HEADER) and s['carrier'] in (-1, 0, 1) and
            values[20:] == [-1]*5, 'field outside VM profile')
    if s['sampled']:
        require(0 <= s['ms'] - s['sampled'] <= 500, 'old worker snapshot')
    else:
        require(not any(values[5:15]), 'missing worker sample')
    if s['tcp_valid']:
        require(1 <= s['request'] <= 8 and s['written'] >= len(HEADER) and s['state'] in range(1, 14)
                and s['acked'] <= SIZE+len(HEADER)+1 and max(values[9:15]) <= 0xffffffff,
                'invalid TCP projection')
    else:
        require(not any(values[8:15]), 'unavailable TCP evidence')
    return s


class Observer:
    """One instance per authenticated boot. A gap degrades diagnosis only."""
    def __init__(self):
        self.ring = deque(maxlen=64)
        self.events = deque()
        self.seq = self.drops = self.tick = self.last = self.regular = 0
        self.degraded = False

    def receive(self, raw, at):
        s = unpack(raw)
        seq, tick = s['seq'], s['ms']
        require(type(at) is int and at > self.last and seq > self.seq and tick > self.tick and
                s['drops'] - self.drops == seq - self.seq - 1, 'sequence or clock mismatch')
        if self.last:
            # Bound delayed delivery without subtracting clocks from different machines.
            delay = (at-self.last) - (tick-self.tick)*10**6
            self.degraded |= at-self.last >= STALE or tick-self.tick >= 3000 or abs(delay) > 1500000000
        if s['event']:
            while self.events and tick-self.events[0] >= 10000:
                self.events.popleft()
            require(len(self.events) < 4, 'event rate')
            self.events.append(tick)
        else:
            require(not self.regular or tick-self.regular >= 995, 'frame rate')
            self.regular = tick
        while self.ring and at-self.ring[0][0] > WINDOW:
            self.ring.popleft()
        self.degraded |= bool(s['drops'])
        self.ring.append((at, s))
        self.seq, self.drops, self.tick, self.last = seq, s['drops'], tick, at


class Cancellation:
    def __init__(self, run, boot, nonce, request):
        require(type(request) is int and 1<=request<=8, "bad request")
        require(all(HEX.fullmatch(v) for v in (run, boot, nonce)), 'bad cancellation identity')
        self.request = f'CANCEL {run} {boot} {nonce} {request}\n'.encode()
        self.used = False
        self.lock = Lock()

    def send(self, record, channel):
        with self.lock:
            require(not self.used, 'no replay')
            self.used = True
            record()  # enqueue the bounded pre-abort record, never wait for disk
            channel.sendall(self.request)
