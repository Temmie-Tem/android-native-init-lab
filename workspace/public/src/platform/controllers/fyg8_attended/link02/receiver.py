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
SNAPSHOT = struct.Struct("!8BIQQ")
SIZE = HEADER.size + len(PURPOSE) + SNAPSHOT.size + 32
LIMIT = 64
SOURCE = struct.Struct("!Q4sH32s")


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

    def check(self):
        require(32000 <= self.start <= self.when < 115000 and self.adapter <= 3
                and self.have_last <= 1 and self.gate <= 11 and self.writes <= 1
                and (self.udc <= 9 or self.udc in (254, 255)), "range")
        require((self.rc == 11 and 0 < self.usb_errno <= 4095 and not self.udc)
                or (self.rc == 12 and self.usb_errno == 0), "failure edge")
        require(not self.adapter or not self.have_last, "adapter")
        require(self.have_last or not self.udc, "no tick")
        require(self.udc or self.gate == 0, "no gate evaluation")
        if self.writes:
            require((self.gate == 1 and (self.status, self.echo) in ((0, 6), (1, 0), (2, 0), (3, 0)))
                    or (self.gate == 11 and self.status == self.echo == 0), "write result")
        else:
            require(self.gate != 1 and self.status == self.echo == 0, "unexpected write")

    def classify(self):
        if self.writes:
            return "DIAG_WRITE_NO_ATTACH"
        if self.adapter or not self.have_last:
            return "DIAG_NO_WRITE_OBS_FAIL"
        if self.udc in (0, 254, 255) or self.gate == 9:
            return "DIAG_NO_UDC"
        return "DIAG_NO_WRITE_GATE"


def preserve(directory, index, at, source, packet, image):
    """Keep one overflow byte to distinguish truncation from a valid frame."""
    require(0 <= index < LIMIT and len(packet) <= SIZE+1, "capture limit")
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


def collect(directory, plan, window, identity):
    """Run separately at launch. Close even without a boot witness or a single packet."""
    name = plan["interface"]
    local = str(ipaddress.IPv4Interface(plan["host"]).ip)
    handles = []
    if not window.live(clock()):
        return handles
    require(socket.if_nametoindex(name) == plan["ifindex"], "different LAN")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, name.encode()+b"\0")
        sock.bind((local, PORT))
        while window.live(now := clock()):
            if len(handles) == LIMIT:
                time.sleep(min(.1, (window.end-now)/SECOND))
                continue
            sock.settimeout(min(.1, (window.end-now)/SECOND))
            try:
                packet, peer = sock.recvfrom(SIZE+1)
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

    def accept(self, handle):
        """Return True only for the first record. Check later captures for conflicting boots."""
        if handle.returncode != 0 or handle.timed_out or handle.output_exceeded or handle.producer_error_type:
            return False
        packet = raw.read_stdout(handle, maximum=SIZE+1)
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
