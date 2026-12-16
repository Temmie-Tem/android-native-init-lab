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


class Probe:
    def __init__(self, folder, key, ports, watch, duration, scale):
        self.folder, self.key, self.ports, self.watch = folder, key, ports, watch
        self.duration, self.scale = duration, scale
        self.ring = Ring(scale)
        self.trace = folder / "trace.jsonl"
        self.trace.touch(mode=0o600, exist_ok=False)
        self.counts = {k: 0 for k in "AHUSW"}

    def log(self, **event):
        with self.trace.open("a") as f:
            f.write(json.dumps(dict(ns=clock(), **event), separators=(",", ":"))+"\n")
            f.flush()
            os.fsync(f.fileno())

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

    def connect(self, s, slot):
        s.connect(("localhost", self.ports[slot]))

    def exchange(self, op, due):
        slot = {"A": 0, "U": 0, "H": 1, "W": 1, "S": 2}[op]
        token = f"{op}/{len(self.ring.rows):08x}/{secrets.token_hex(16)}".encode()
        # The station authenticates the scheduled second as well as the
        # challenge. A delayed request cannot move to a later slot.
        diagnostic = self.station_slots and op == "U" and self.diagnostic
        slot_time = due | (1 << 31 if diagnostic else 0)
        signed = token + struct.pack(">I", slot_time) if self.station_slots and op != "A" else token
        tag = hmac.digest(self.key, signed, "sha256").hex().encode()
        msg = b"GET /"+token+(b"!" if diagnostic else b"/")+tag+b" HTTP/1.0\r\n\r\n"
        self.counts[op] += 1
        self.log(start=op, due=due, token=token.decode())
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
                while len(raw) <= MAX_REPLY:
                    left = (deadline-clock())/1e9
                    if left <= 0:
                        raise TimeoutError()
                    s.settimeout(left)
                    chunk = s.recv(min(4096, MAX_REPLY+1-len(raw)))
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
        reply = decode(bytes(raw), token, self.key)
        self.ring.accept(op, reply)
        return reply

    def observe(self):
        self.wait_until(clock()+25*10**9, b"VM_USB_READY")
        check(self.exchange("A", 0), "USB authentication")
        self.wait_until(clock()+5*10**9, b"VM_STATION_READY")
        start = clock()
        self.log(epoch=start)
        # The small phase offset avoids racing the sample at each boundary.
        for t in range(0, self.duration+1, 60):
            self.wait_until(start + (t+5)*10**9//self.scale)
            http = self.exchange("H", t)
            ssh = self.exchange("S", t)
            failed = not http or not ssh
            if failed or t % 300 == 0 or (http and http[3]):
                # Even at the final slot, a failure pull is evidence only.
                self.diagnostic = failed or bool(http[3])
                usb = self.exchange("U", t)
                if not usb and not self.ring.reset:
                    self.exchange("W", t)
                    if failed:
                        # One bounded read-only reobservation for boot evidence.
                        self.wait_until(clock()+3*10**9)
                        self.exchange("U", t)
                if failed or self.ring.reset or (http and http[3]):
                    break
        self.log(finished=t)
        return dict(end=t, counts=self.counts, samples=len(self.ring.rows), reset=self.ring.reset,
                    host_elapsed_s=(clock()-start)/1e9)
