"""Bound PC end of the auxiliary study. No permit, route reply or watchdog control."""
import hmac
import ipaddress
import os
import socket
import struct
import time

from load72 import check, frames, slab_series, MAX_SLAB

MIB = 1 << 20


def listener(plan):
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, plan["interface"].encode()+b"\0")
    server.setsockopt(socket.SOL_SOCKET, socket.SO_DONTROUTE, 1)
    server.bind((str(ipaddress.IPv4Interface(plan["host"]).ip), 18080))
    server.listen(1)
    return server


def session(wifi, binding, route):
    check(len(wifi) == len(binding) == 32 and len(route) == 96 and route[:8] == b"BV2ROUTE"
          and hmac.compare_digest(hmac.digest(wifi, route[:64], "sha256"), route[64:]), "station route")
    return route[8:44], hmac.digest(wifi, b"BV2AUX01BV2ALLOW"+route[8:64]+binding, "sha256")


def exact(s, n):
    # Python timeout sockets are nonblocking internally. MSG_WAITALL can
    # therefore complete with just the first TCP segment.
    data = bytearray(n)
    view = memoryview(data)
    until = time.monotonic()+s.gettimeout()
    while view:
        got = s.recv_into(view)
        check(got and time.monotonic()<until, "short or late PC record")
        view = view[got:]
    return bytes(data) if n < MIB else data


def save(f, data):
    f.write(data)
    f.flush()
    os.fsync(f.fileno())


def load(s, f, boot, key, seconds, live):
    until = time.monotonic()+seconds+20
    checked = 0
    check(hmac.compare_digest(exact(s, 32), hmac.digest(key,b"phone","sha256")), "phone binding")
    s.sendall(hmac.digest(key,b"lab-pc","sha256"))
    body = (boot*(MIB//36+1))[:MIB]
    rows = []
    for i, (op, cpus) in enumerate(((b"T",0), (b"R",0), (None,1), (None,2), (b"T",2), (b"R",2))):
        count = 0
        while True:
            token = exact(s, 1)
            now = time.monotonic()
            check(now < until, "PC deadline")
            if now >= checked+1:
                live()
                checked = now
            if token == b"L":
                break
            check(token == op and count < 100000, "wrong direction or cap")
            s.settimeout(5)
            if token == b"T":
                check(exact(s, MIB) == body, "bad TX")
                s.sendall(b"K")
            else:
                s.sendall(body)
            count += 1
        s.settimeout(seconds//6+12)
        save(f, token+exact(s,159))
        f.seek(0)
        seq, stamp, elapsed, slab, cost, packet = list(frames(f.read(),key,boot,b"LD72"))[-1]
        (direction, workers, ms, reason, peak, battery, attempts, whole, gap, b0, b1,
         cpu0, cpu1, tail, longest, gauge) = struct.unpack("<16I",packet)
        check((seq,direction,workers,ms,reason,slab,cost) ==
              (i+1,{None:0,b"T":1,b"R":2}[op],cpus,seconds*1000//6-5000,0,0,0)
              and ms <= elapsed < ms+5500 and 1000 <= peak < 65000 and battery < 42000
              and 0 < gauge <= stamp < gauge+35000 and longest < 1000, "phase or sensors")
        check(all(bool(a) == bool(b) == (j < cpus) and b <= elapsed
                  for j,(a,b) in enumerate(((b0,cpu0),(b1,cpu1)))), "worker progress")
        rate = whole*MIB*8/(ms*1000)
        check(attempts == count and whole <= attempts <= whole+1 and gap < 5000 and
              (rate >= 5 if op else not (count or gap or tail)), "PC/phone body counts")
        rows.append(dict(seq=seq, whole=whole, mbps=rate, gap_ms=gap, cpu_ms=[cpu0,cpu1],
                         max_cpu_gap_ms=longest, peak_mc=peak, battery_mc=battery))
    check(s.recv(1) == b"", "extra phase")
    return rows


def collect(server, peer, folder, boot, key, seconds, live=lambda: None, opened=lambda conn: None):
    deadline = time.monotonic()+seconds+165
    with (folder/"study.raw").open("x+b") as out:
        for i in range(73 if seconds == 259200 else 1):
            server.settimeout(min(3700 if i else 140, deadline-time.monotonic()))
            conn, addr = server.accept()
            with conn:
                check(addr[0] == peer, "foreign LAN peer")
                opened(conn)
                live()
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.settimeout(6)
                if seconds != 259200:
                    # The two CPU-only steps can remain silent for a whole slot.
                    conn.settimeout(seconds//6+12)
                    return load(conn, out, boot, key, seconds, live)
                with conn.makefile("rb") as stream:
                    data = stream.read(MAX_SLAB+97)
                save(out, data)
                check(96 < len(data) <= MAX_SLAB+96, "slab length")
        out.seek(0)
        return slab_series(out.read(), key, boot)


def observe(prober, value, folder, peer, station, live):
    """Inactive lean hook, called only after the owner's signed station checks."""
    from threading import Thread
    from s22plus_native_records_v3 import publish, read, verify

    seconds = value["duration"]
    check((value["study"],seconds) in (("BV2-LOAD-30M",1800),("BV2-SLAB-72H",259200)),
          "wrong auxiliary profile")
    route = read(folder/"route-consumed.json")
    boot, key = session(verify(value["wifi_key"]).read_bytes(),verify(value["binding"]).read_bytes(),
                        bytes.fromhex(route["raw"]))
    check(boot.decode() == station["boot"] and route["source"] == peer, "unbound study")
    live()
    with listener(value["lan_plan"]) as server:
        current = None
        closing = False
        def opened(conn):
            nonlocal current
            current = conn
            check(not closing, "station already ended")

        def receive():
            try:
                rows = collect(server, peer, folder, boot, key, seconds, live, opened)
            except (OSError, ValueError):
                return  # Preserve the private prefix. No retry or health credit.
            publish(folder/"study.json",rows)
        Thread(target=receive,daemon=True).start()
        try:
            return prober.observe()
        finally:
            # Closing the listener alone would leave an accepted stream
            # running after a station stop. Never join on the return path.
            closing = True
            for sock in (current, server):
                if sock is not None:
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
