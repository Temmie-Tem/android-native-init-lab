"""Fixed commands for the y2q RAM USB control trial. No physical transport."""
import re
import secrets
from dataclasses import dataclass

HEX = rb"[0-9a-f]{32}"
ROUTES = {b"no-id", b"unknown-id", b"skip", b"no-cc", b"changed", b"no-mailbox",
          b"already-usb", b"not-open", b"write-uncertain", b"usb-readback",
          b"readback-unproved", b"no-adapter"}


@dataclass(frozen=True)
class Probe:
    build: bytes
    nonce: bytes

    @classmethod
    def fresh(cls, build):
        if not re.fullmatch(HEX, build):
            raise ValueError("invalid build")
        return cls(build,secrets.token_hex(16).encode("ascii"))

    def query(self):
        return b"\nY2QD Q " + self.build + b" " + self.nonce + b"\n"

    def reply(self, frame):
        match = re.fullmatch(rb"\nY2QD R ("+HEX+rb") ("+HEX+rb") ("+HEX+rb") ([a-z-]+)\n", frame)
        if not match or (match[1],match[2]) != (self.build,self.nonce) or match[4] not in ROUTES:
            raise ValueError("foreign or incomplete USB proof")
        return match[3], match[4]

    def download(self, frame, key):
        challenge, _ = self.reply(frame)
        if not re.fullmatch(HEX,key):
            raise ValueError("invalid return capability")
        return b" ".join((b"\nY2QD D",self.build,self.nonce,challenge,key))+b"\n"


def request(serial):
    if not isinstance(serial,str) or not re.fullmatch(r"y2q-[0-9a-f]{32}",serial):
        raise ValueError("unexpected ACM identity")
    probe = Probe.fresh(serial[4:].encode("ascii"))
    return probe.nonce, probe.query()


def response(frame,serial,nonce):
    if not re.fullmatch(r"y2q-[0-9a-f]{32}",serial) or not re.fullmatch(HEX,nonce):
        raise ValueError("invalid USB control session")
    challenge,route = Probe(serial[4:].encode("ascii"),nonce).reply(frame)
    return dict(boot_challenge=challenge.decode("ascii"),route=route.decode("ascii"))
