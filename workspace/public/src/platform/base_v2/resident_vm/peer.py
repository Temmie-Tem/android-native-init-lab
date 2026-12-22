"""VM-only LAN clock, isolated with the test client on the second NIC."""
import socket
import struct
import time

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("", 123))
    open("/run/peer-ready", "x").close()
    for _ in range(5):
        query, addr = sock.recvfrom(48)
        stamp = struct.pack("!Q", int((time.time() + 2208988800) * (1 << 32)))
        sock.sendto(b"\x24\x02" + bytes(22) + query[40:] + stamp * 2, addr)
