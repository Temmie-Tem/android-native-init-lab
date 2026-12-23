"""Read-only V2 virtual network observer. No physical endpoint selection."""
import base64
import hmac
import json
import os
import secrets
import socket
import struct
import time

HEADER = struct.Struct("<4s16sIII")
ROW = struct.Struct("<4I6i3I4i15I32I17I")
FIELDS = ("seq elapsed boot uptime battery skin cpu soc current charging available slab load "
          "link rssi bitrate lease renew dhcp_fail supplicant disconnect gtk rekey_fail brcm "
          "errors delta overruns kicks kick_ok stop processes omitted").split()
LIMIT = 32
MAX_REPLY = 128 + 2*32 + LIMIT*ROW.size


def clock():
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


class Invalid(ValueError):
    """Unusable evidence, never a loss or successful classification."""


def check(ok, reason):
    if not ok:
        raise Invalid(reason)


def decode(raw, token, key):
    line, sep, body = raw.partition(b"\r\n\r\n")
    check(sep and line == f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}".encode()
          and 64 <= len(body) <= MAX_REPLY-128 and (len(body)-64) % ROW.size == 0, "framing")
    if key is not None:
        check(hmac.compare_digest(body[-32:], hmac.digest(key, token+body[:-32], "sha256")),
              "bad authentication or replay")
    version, boot, seq, age, stop = HEADER.unpack_from(body)
    check(version == b"SK02" and boot != bytes(16) and stop <= 5, "wire version or identity")
    rows = []
    for values in ROW.iter_unpack(body[32:-32]):
        sample = dict(zip(FIELDS, values))
        sample["rss"] = list(zip(values[32:64:2], values[33:64:2]))
        sample["zones"] = values[64:]
        rows.append(sample)
    return boot, seq, age, stop, rows


class Ring:
    def __init__(self, scale):
        self.scale = scale
        self.boot = None
        self.rows = []
        self.last_age = 0
        self.seen = 0
        self.reset = False

    def accept(self, op, reply):
        boot, seq, age, stop, rows = reply
        if op == "A":
            check(self.boot is None and (seq, age, stop, rows) == (0, 0, 0, []), "initial state")
            self.boot = boot
            return
        check(self.boot is not None, "no authenticated startup")
        if boot != self.boot:
            check(op == "U" and (seq, age, stop, rows) == (0, 0, 0, []), "foreign response")
            self.reset = True
            return
        check(age >= self.last_age and seq >= self.seen, "time or sequence reversal")
        self.last_age, self.seen = age, seq
        if op == "H":
            check(not rows and seq > 0, "health shape")
            return
        check(0 < seq-len(self.rows) == len(rows) <= LIMIT, "stale cursor or gap")
        prev = self.rows[-1] if self.rows else None
        for index, row in enumerate(rows, len(self.rows) + 1):
            check(row["seq"] == index and 0 <= row["elapsed"]-(index-1)*30000 <= 5000,
                  "sample schedule")
            check(row["available"] and row["slab"] and 1 <= row["processes"] <= 16 and
                  row["cpu"] == max(row["zones"]) and min(row["zones"]) >= 1000 and
                  max(row["zones"]) <= 125000 and
                  row["stop"] <= 5 and row["kick_ok"] <= 1 and row["link"] <= 1, "sample shape")
            if prev:
                check(row["boot"] > prev["boot"] and row["uptime"] >= prev["uptime"] and
                      abs((row["boot"]-prev["boot"])*self.scale -
                          (row["elapsed"]-prev["elapsed"])) <= 2000, "boot time")
            prev = row
        check(rows[-1]["stop"] == stop and 0 <= age-rows[-1]["elapsed"] < 35000, "stale head")
        self.rows.extend(rows)


SECOND = 10**9
WLAN_RECHECK = 4*SECOND
USB_RECHECK = 2500*10**6


def observe_slot(io, due):
    """One policy for live checks and trace replay. Only reads repeat."""
    io.diagnostic = io.banner = False
    misses = dict(H=0, S=0, U=0)

    def read(op):
        reply = io.exchange(op, due)
        if not reply and op in misses:
            misses[op] += 1
        return reply

    http = read("H")
    ssh = read("S")
    if not http:
        io.recheck("H")
        http = read("H")
        if not http and not ssh:
            ssh = read("S")
    if getattr(io, 'server5', False):
        # This guest accepts plain U without H. Neither ! nor W is a
        # read-only fallback on this wire. Both request immediate return.
        usb = None
        fault = bool(http and http[3])
        pull = not http or not ssh or fault or due % 300 == 0
        if pull:
            usb = read("U")
            if not usb:
                io.recheck("U")
                usb = read("U")
            if usb and not io.ring.reset:
                check(usb[1] == due//30+1 and due*1000 <= usb[2] < (due+30)*1000,
                      "wrong server5 USB slot")
        return http, ssh, usb, None, misses, fault or io.ring.reset or (pull and not usb)
    lost = not (http or ssh)
    # The station accepts a signed witness of this slot's SSH banner
    # when both H reads missed. Never credit ordinary USB as WLAN.
    io.banner = bool(not http and ssh and io.station_slots)
    io.diagnostic = lost or bool(http and http[3])
    pull = io.diagnostic or io.banner or due % 300 == 0
    usb = wlan = None
    if pull:
        usb = read("U")
        if not usb:
            io.recheck("U")
            usb = read("U")
            if not usb:
                wlan = read("W")
    if lost:
        misses["H"] = misses["S"] = 0
    if not usb:
        misses["U"] = 0
    stop = io.diagnostic or io.ring.reset or (pull and not usb)
    return http, ssh, usb, wlan, misses, stop


class Probe:
    protocol = None  # Legacy SK02 unless the bound owner selects BV21.

    def __init__(self, folder, key, ports, watch, duration, scale):
        self.folder, self.key, self.ports, self.watch = folder, key, ports, watch
        self.duration, self.scale = duration, scale
        self.ring = Ring(scale)
        self.trace = folder / "trace.jsonl"
        self.trace.touch(mode=0o600, exist_ok=False)
        self.counts = {k: 0 for k in "AHUSW"}

    def log(self, **event):
        with self.trace.open("a") as f:
            at = clock()
            f.write(json.dumps(dict(ns=at, **event), separators=(",", ":"))+"\n")
            f.flush()
            os.fsync(f.fileno())
            return at

    def wait_until(self, end, marker=None):
        while True:
            data = self.watch()
            if marker and marker in data:
                return
            remaining = (end-clock())/1e9
            if remaining <= 0:
                check(marker is None, "guest startup timeout")
                return
            time.sleep(min(0.1 if marker else 1, remaining))

    permit_seconds = 2
    station_slots = False
    diagnostic = False
    banner = False

    def recheck(self, op):
        first, delay = ((self.http_start, WLAN_RECHECK) if op == "H" else
                        (self.usb_start, USB_RECHECK))
        self.wait_until(first + delay//self.scale)

    def connect(self, s, slot):
        s.connect(("localhost", self.ports[slot]))

    def exchange(self, op, due):
        slot = {"A": 0, "U": 0, "H": 1, "W": 1, "S": 2}[op]
        wire_op = "B" if op == "U" and self.banner else op
        token = f"{wire_op}/{len(self.ring.rows):08x}/{secrets.token_hex(16)}".encode()
        # The station authenticates the scheduled second as well as the
        # challenge. A delayed request cannot move to a later slot.
        diagnostic = self.station_slots and op == "U" and self.diagnostic
        slot_time = due | (1 << 31 if diagnostic else 0)
        signed = token + struct.pack(">I", slot_time) if self.station_slots and op != "A" else token
        tag = hmac.digest(self.key, signed, "sha256").hex().encode()
        msg = b"GET /"+token+(b"!" if diagnostic else b"/")+tag+b" HTTP/1.0\r\n\r\n"
        self.counts[op] += 1
        at = self.log(start=op, due=due, token=token.decode())
        if op == "H":
            self.http_start = at
        elif op == "U":
            self.usb_start = at
        maximum = self.protocol.MAX_REPLY if self.protocol else MAX_REPLY
        raw = bytearray()
        error = None
        timeout = self.permit_seconds if op == "A" else 2
        deadline = clock()+timeout*10**9
        try:
            with socket.socket() as s:
                s.settimeout(timeout)
                self.connect(s, slot)
                if op != "S":
                    s.sendall(msg)
                while len(raw) <= maximum:
                    left = (deadline-clock())/1e9
                    if left <= 0:
                        raise TimeoutError()
                    s.settimeout(left)
                    chunk = s.recv(min(4096, maximum+1-len(raw)))
                    if not chunk:
                        break
                    raw.extend(chunk)
                    if op == "S" and b"\n" in raw:
                        break
        except OSError as exc:
            error = type(exc).__name__
        self.log(end=op, raw=base64.b64encode(raw).decode(), error=error)
        if error or not raw:
            return None
        if op == "S":
            return True if raw.startswith(b"SSH-2.0-OpenSSH_") and raw.endswith(b"\r\n") else None
        decoder = self.protocol.decode if self.protocol else decode
        reply = decoder(bytes(raw), token, self.key)
        self.ring.accept(op, reply)
        return reply

    def observe(self):
        self.wait_until(clock()+25*10**9, b"VM_USB_READY")
        check(self.exchange("A", 0), "USB authentication")
        self.wait_until(clock()+5*10**9, b"VM_STATION_READY")
        start = clock()
        self.log(epoch=start)
        transient = dict(H=0, S=0, U=0)
        # The small phase offset avoids racing the sample at each boundary.
        for t in range(0, self.duration+1, 60):
            self.wait_until(start + (t+5)*10**9//self.scale)
            *_, misses, stop = observe_slot(self, t)
            if any(misses.values()):
                for op, count in misses.items():
                    transient[op] += count
                self.log(due=t, transient=misses)
            if stop:
                break
        self.log(finished=t, transient=transient)
        return dict(end=t, counts=self.counts, samples=len(self.ring.rows), reset=self.ring.reset,
                    transient=transient, host_elapsed_s=(clock()-start)/1e9)
