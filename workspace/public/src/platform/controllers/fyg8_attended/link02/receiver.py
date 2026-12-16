"""Passive LINK_02 observer. No worker, grant, recovery or USB dependencies."""
from dataclasses import dataclass, field
import hashlib
import hmac
import ipaddress
from pathlib import Path
import socket
import struct
import sys
import time
import uuid

SRC = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SRC/"scripts/revalidation"))
import device_action_raw_capture_v1 as raw
from s22plus_native_records_v3 import require, verify

PORT = 48480
SECOND = 10**9
HEADER = struct.Struct("!8sB16s32s32sH")
PURPOSE = hashlib.sha256(b"FYG8-LINK02-DIAG-1").digest()
SNAPSHOT = struct.Struct("!8BIQII")
SIZE = HEADER.size + len(PURPOSE) + SNAPSHOT.size + 32
# At most 64 captures of <=184 bytes each, including one oversize byte.
LIMIT = 64
CAPTURE_BYTES = SIZE+1
SOURCE = struct.Struct("!Q4sH32s")
POLL_MS = 200
DWELL_MS = 3000
USB_DEADLINE_MS = 90000
LAST_TICK_MS = USB_DEADLINE_MS-1000
UDC_NOT_ATTACHED = 1
UDC_UNREADABLE = (254, 255)
UDC = ("unsampled", "not attached", "attached", "powered", "reconnecting",
       "unauthenticated", "default", "addressed", "configured", "suspended")


def clock():
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


@dataclass(frozen=True, repr=False)
class Identity:
    image: str
    task: bytes
    key: bytes

    @classmethod
    def from_delivery(cls, value):
        # As in watchdog_owner.keys/open_owner the two one-use members
        # identify the sealed initramfs. Also check their actual inclusion.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"lan"))
        from baseline import unpack
        image = value["runtime_sources"]["initramfs"]
        ram = unpack(verify(image, maximum=128 << 20).read_bytes())
        task = verify(value["binding"]).read_bytes()
        key = verify(value["wifi_key"]).read_bytes()
        require(len(task) == len(key) == 32 and any(task) and any(key) and task != key
                and ram["identity/binding"][0] == task and ram["wifi.key"][0] == key,
                "image binding mismatch")
        return cls(image["sha256"], task, key)


@dataclass(frozen=True)
class Snapshot:
    rc: int
    adapter: int
    have_last: int
    gate: int
    writes: int
    status: int
    echo: int
    udc: int
    usb_errno: int
    when: int
    start: int
    dispatch: int

    def check(self):
        require(32000 <= self.start <= self.when < 135000 and self.adapter <= 3
                and self.have_last <= 1 and self.gate <= 11 and self.writes <= 1
                and (self.udc <= 9 or self.udc in UDC_UNREADABLE), "range")
        require(self.when < 115000, "station would be skipped")
        require((self.rc == 11 and 0 < self.usb_errno <= 4095 and not self.udc)
                or (self.rc == 12 and self.usb_errno == 0), "failure edge")
        require(not self.adapter or not self.have_last, "adapter")
        require(self.have_last or not self.udc, "no tick")
        require(self.udc or self.gate == 0, "no gate evaluation")
        # owner.c:62–72 enters mx_tick only on poll timeout. mx_now and
        # now_ms use the same floored BOOTTIME milliseconds (board.inc:10–14,295).
        first_tick = self.start + POLL_MS
        last_tick = min(self.when, LAST_TICK_MS)
        require(not self.udc or first_tick <= last_tick, "no eligible sample tick")
        # board.inc:602–645 samples before any early return. A changed IC
        # can leave gate 0 with any sample, and mx_begin can latch a change
        # for gate 10 (448–449,491–493). Gates 2 and 9 constrain only the
        # deciding sample. Later polls update UDC without reopening the gate.
        second_tick = first_tick + POLL_MS <= last_tick
        if not second_tick:
            if self.gate == 2:
                require(2 <= self.udc <= 9, "no departure or later sample")
            elif self.gate == 9:
                require(self.udc in UDC_UNREADABLE, "no unreadable or later sample")
        # Before mx_route a change or gap latches ic_changed, precluding
        # routing. Begin and 10 s periodic reads alone cannot exhaust 32.
        require(self.gate != 8, "unreachable route budget exhaustion")
        # board.inc:623,639–650 starts dwell on one tick and evaluates it
        # on a later tick. The guard bounds tick entry, not work inside it.
        earliest_route = first_tick + DWELL_MS
        if self.gate in (1, 3, 4, 5, 6, 7, 11):
            require(second_tick and earliest_route <= self.when,
                    "route without two eligible ticks and dwell")
        # Gate 3 may store any trailing sample during the failed final
        # comparison itself (board.inc:522–535). Gates 4–7 and 11 without
        # a write retain NOT_ATTACHED (513–516,545–568) until another poll.
        if self.udc != UDC_NOT_ATTACHED and self.gate in (4, 5, 6, 7, 11) and not self.writes:
            require(earliest_route + POLL_MS <= last_tick, "no post-route tick possible")
        if self.writes:
            require(earliest_route <= self.dispatch <= self.when and self.dispatch < USB_DEADLINE_MS,
                    "impossible dispatch")
            # board.inc:545–548,594–603 requires another timeout to change
            # the NOT_ATTACHED sample. Dispatch itself may be past the guard.
            require(self.udc == UDC_NOT_ATTACHED or self.dispatch + POLL_MS <= last_tick,
                    "no post-dispatch tick possible")
            require((self.gate == 1 and (self.status, self.echo) in ((0, 6), (1, 0), (2, 0), (3, 0)))
                    or (self.gate == 11 and self.status == self.echo == 0), "write result")
        else:
            require(self.gate != 1 and self.dispatch == self.status == self.echo == 0, "unexpected write")

    @property
    def last_udc(self):
        if self.udc in (254, 255):
            return "unknown" if self.udc == 254 else "read_error"
        return UDC[self.udc]

    @property
    def write_disposition(self):
        if not self.writes:
            return "not_attempted"
        if self.gate == 11:
            return "strobe_suppressed"
        return ("command_echo", "timeout", "protocol_error", "io_error")[self.status]

    def classify(self):
        if self.writes:
            return "DIAG_WRITE_NO_ACCEPT"
        if self.adapter or not self.have_last:
            return "DIAG_NO_WRITE_OBS_FAIL"
        if not self.udc or self.udc in UDC_UNREADABLE or self.gate == 9:
            return "DIAG_NO_UDC"
        return "DIAG_NO_WRITE_GATE"


def preserve(directory, index, at, source, packet, image):
    """Keep one overflow byte to distinguish truncation from a valid frame."""
    require(0 <= index < LIMIT and len(packet) <= CAPTURE_BYTES, "capture limit")
    return raw.publish_captured_bytes(directory, f"link02-{index:02d}", stdout=packet,
                                      stderr=SOURCE.pack(at, socket.inet_aton(source[0]), source[1],
                                                         bytes.fromhex(image)),
                                      argv0_name="link02-udp")


@dataclass
class Window:
    launch: int
    grant_deadline: int
    closed: Path

    @property
    def end(self):
        return min(self.launch+240*SECOND, self.grant_deadline-680*SECOND)

    def live(self, at):
        return self.launch <= at < self.end and not self.closed.exists()


class Captures(list):
    """Saturation means the retention limit was reached, not proof of a dropped frame."""

    @property
    def saturated(self):
        return len(self) >= LIMIT


def collect(directory, plan, window, identity):
    """Run separately at launch. Close even without a boot witness or a single packet."""
    name = plan["interface"]
    local = str(ipaddress.IPv4Interface(plan["host"]).ip)
    handles = Captures()
    if not window.live(clock()):
        return handles
    require(socket.if_nametoindex(name) == plan["ifindex"], "different LAN")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, name.encode()+b"\0")
        sock.bind((local, PORT))
        while window.live(now := clock()):
            if handles.saturated:
                time.sleep(min(.1, (window.end-now)/SECOND))
                continue
            sock.settimeout(min(.1, (window.end-now)/SECOND))
            try:
                packet, peer = sock.recvfrom(CAPTURE_BYTES)
            except socket.timeout:
                continue
            at = clock()
            if not window.live(at):
                break
            handles.append(preserve(directory, len(handles), at, peer, packet, identity.image))
            require(socket.if_nametoindex(name) == plan["ifindex"], "LAN changed")
    return handles


@dataclass
class Receiver:
    """Offline join for one operation. Only an independent witness sets boot."""
    identity: Identity
    boot: uuid.UUID | None
    local: ipaddress.IPv4Interface
    window: Window
    record: Snapshot | None = field(default=None, init=False)
    record_boot: uuid.UUID | None = field(default=None, init=False, repr=False)
    boot_provenance: str | None = field(default=None, init=False)
    multiboot: bool = field(default=False, init=False)
    _captures: set[Path] = field(default_factory=set, init=False, repr=False)

    @property
    def saturated(self):
        return len(self._captures) >= LIMIT

    def accept(self, handle):
        """Return True only for the first record. Check later captures for conflicting boots."""
        if self.saturated:
            return False
        self._captures.add(handle.receipt_path)
        if handle.returncode != 0 or handle.timed_out or handle.output_exceeded or handle.producer_error_type:
            return False
        packet = raw.read_stdout(handle, maximum=CAPTURE_BYTES)
        meta = raw.read_stderr(handle, maximum=SOURCE.size)
        if len(packet) != SIZE or len(meta) != SOURCE.size:
            return False
        at, addr, port, image = SOURCE.unpack(meta)
        source = ipaddress.IPv4Address(addr)
        net = self.local.network
        if not (image.hex() == self.identity.image and self.window.launch <= at < self.window.end and port and source in net
                and source not in (self.local.ip, net.network_address, net.broadcast_address)):
            return False
        magic, verb, boot, nonce, task, n = HEADER.unpack_from(packet)
        if not (magic == b"S22APTQ1" and verb == 5 and n == SIZE-123 and any(nonce)
                and any(boot) and (self.boot is None or boot == self.boot.bytes)
                and task == self.identity.task
                and packet[91:123] == PURPOSE
                and hmac.compare_digest(hmac.digest(self.identity.key, packet[:-32], "sha256"), packet[-32:])):
            return False
        snap = Snapshot(*SNAPSHOT.unpack_from(packet, 123))
        try:
            snap.check()
        except ValueError:
            return False
        guest = uuid.UUID(bytes=boot)
        if self.record is not None:
            if guest != self.record_boot:
                self.multiboot = True
            return False
        self.record = snap
        self.record_boot = guest
        self.boot_provenance = "guest-asserted" if self.boot is None else "corroborated"
        return True

    def consume(self, handles):
        """Scan the complete bounded capture in arrival order, even after a valid frame."""
        for handle in handles:
            self.accept(handle)
        return self.result()

    def result(self, *, authenticated_usb=False):
        if authenticated_usb:
            require(self.record is None, "conflicting USB and failure evidence")
            return "ATTACHED"
        if self.multiboot:
            return "DIAG_AMBIGUOUS_MULTIBOOT"
        return self.record.classify() if self.record else "DIAG_ABSENT"

    def report(self, *, authenticated_usb=False):
        """Only retained valid frames contribute boots. Fields describe the first record."""
        return dict(result=self.result(authenticated_usb=authenticated_usb),
                    capture_saturated=self.saturated, retained=len(self._captures),
                    boot_provenance=self.boot_provenance,
                    last_udc=self.record.last_udc if self.record else None,
                    write_disposition=self.record.write_disposition if self.record else None,
                    dispatch_ms=self.record.dispatch if self.record and self.record.writes else None)
