"""Isolated FYG8 soak wire, evidence and clock tests. No endpoint access."""
import base64
import hmac
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/soak12h"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import probe as p
    import classify as c
    import timeline


KEY = bytes(range(32))
BOOT = bytes(range(16))


def row(n, **changes):
    t = (n-1)*30
    values = dict.fromkeys(p.FIELDS, 0)
    values.update(seq=n, elapsed=t*1000, boot=t*1000+2000, uptime=t+2,
                  battery=31000, skin=30000, cpu=39000, soc=100, charging=2, available=400000,
                  slab=12000, link=1, rssi=-53, bitrate=72000, lease=7200-t % 3600,
                  renew=t//3600, gtk=t//3600, kicks=t//5, kick_ok=1, processes=1)
    values.update(changes)
    return p.ROW.pack(*(values[k] for k in p.FIELDS), 1, 5000, *([0]*30), *([39000]*17))


def wire(token, n, age, samples=b"", boot=BOOT, stop=0):
    data = p.HEADER.pack(b"SK02", boot, n, age, stop)+samples
    body = data+hmac.digest(KEY, token+data, "sha256")
    return f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body


def fixture():
    events = []
    epoch = 10**9
    cursor = 0

    def transaction(op, due, raw):
        stamp = epoch//2 if op == "A" else epoch+(due+5)*10**9
        stamp += len(events)*1000
        token = f"{op}/{cursor:08x}/{len(events):032x}"
        events.append(dict(ns=stamp, start=op, due=due, token=token))
        body = raw(token.encode())
        events.append(dict(ns=stamp+1, end=op, error=None, raw=base64.b64encode(body).decode()))

    transaction("A", 0, lambda token: wire(token, 0, 0))
    events.append(dict(ns=epoch+1, epoch=epoch))
    for due in range(0, 301, 60):
        n = due//30+1
        age = due*1000+5000
        transaction("H", due, lambda token: wire(token, n, age))
        transaction("S", due, lambda token: b"SSH-2.0-OpenSSH_VM\r\n")
        if due % 300 == 0:
            samples = b"".join(row(i) for i in range(cursor+1, n+1))
            transaction("U", due, lambda token: wire(token, n, age, samples))
            cursor = n
    events.append(dict(ns=events[-1]["ns"]+1, finished=300))
    return events


class Wire(unittest.TestCase):
    def test_station_pull_after_ssh_failure_is_signed_as_diagnostic(self):
        for ok in (True, False):
            with self.subTest(ssh=ok), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(p.socket, "socket") as sock:
                station = p.Probe(Path(tmp), KEY, [0]*3, lambda: None, 0, 1)
                station.station_slots = True
                station.wait_until = lambda *args: None
                stream = sock.return_value.__enter__.return_value
                stream.recv.return_value = b""
                send = station.exchange

                def exchange(op, due):
                    if op == "U":
                        send(op, due)
                        return True
                    return {"A": True, "H": (BOOT, 1, 5000, 0), "S": ok}[op]

                station.exchange = exchange
                station.observe()
                msg, = stream.sendall.call_args.args
                token = msg[5:48]
                self.assertEqual(msg[48:49], b"/" if ok else b"!")
                flag = 0 if ok else 1 << 31
                expected = hmac.digest(KEY, token+flag.to_bytes(4, "big"), "sha256")
                self.assertEqual(msg[49:113], expected.hex().encode())

    def test_size_and_layout(self):
        self.assertEqual((p.ROW.size, p.HEADER.size), (324, 32))
        reply = p.decode(wire(b"U", 1, 1, row(1, current=-125)), b"U", KEY)
        sample, = reply[-1]
        self.assertEqual((sample["current"], sample["rss"][0]), (-125, (1, 5000)))
        self.assertEqual(len(sample["zones"]), 17)

    def test_replay_and_partial_reads(self):
        good = wire(b"U/first", 1, 1, row(1))
        for token, raw in [(b"U/next", good), (b"W/first", good), (b"U/first", good[:-1]),
                           (b"U/first", good+b"x"), (b"U/first", good[:-1]+bytes([good[-1] ^ 1]))]:
            with self.assertRaises(p.Invalid):
                p.decode(raw, token, KEY)

    def test_stale_or_missing_sequence(self):
        for n, age, samples in ((1, 40000, row(1)), (1, 1, b""), (2, 30000, row(2)),
                                (2, 30000, row(1)+row(1)), (1, 1, row(1, elapsed=9000))):
            ring = p.Ring(1)
            ring.accept("A", (BOOT, 0, 0, 0, []))
            with self.assertRaises(p.Invalid):
                ring.accept("U", p.decode(wire(b"U", n, age, samples), b"U", KEY))
            self.assertFalse(ring.rows)

    def test_wrap_and_repeated_cursor(self):
        ring = p.Ring(1)
        ring.accept("A", (BOOT, 0, 0, 0, []))
        for first in range(1, 41, 10):
            body = b"".join(row(i) for i in range(first, first+10))
            raw = wire(b"U", first+9, (first+8)*30000, body)
            ring.accept("U", p.decode(raw, b"U", KEY))
        c.validate_rows(ring.rows)
        self.assertEqual(len(ring.rows), 40)
        with self.assertRaises(p.Invalid):
            ring.accept("U", p.decode(raw, b"U", KEY))

    def test_wrong_boot_is_not_a_reset(self):
        ring = p.Ring(1)
        ring.accept("A", (BOOT, 0, 0, 0, []))
        with self.assertRaises(p.Invalid):
            ring.accept("H", (BOOT[::-1], 1, 100, 0, []))
        ring.accept("U", (BOOT[::-1], 0, 0, 0, []))
        self.assertTrue(ring.reset)


class Evidence(unittest.TestCase):
    def test_short_control_never_healthy_12h(self):
        events = fixture()
        report = c.Replay(events, 1).assess(300)
        self.assertIsNone(report["verdict"])
        self.assertEqual(report["samples"], 11)
        with self.assertRaises(p.Invalid):
            c.Replay(events, 1).assess(43200)

    def test_live_mac_rechecked_on_replay(self):
        events = fixture()
        self.assertEqual(c.Replay(events, 1, key=KEY).assess(300)["samples"], 11)
        with self.assertRaises(p.Invalid):
            c.Replay(events, 1, key=KEY[::-1]).assess(300)
        altered = bytearray(base64.b64decode(events[-2]["raw"]))
        altered[-1] ^= 1
        events[-2]["raw"] = base64.b64encode(altered).decode()
        with self.assertRaises(p.Invalid):
            c.Replay(events, 1, key=KEY).assess(300)

    def test_missing_mistimed_and_duplicate(self):
        for i in range(5):
            events = fixture()
            if i == 0:
                del events[3:5]
            elif i == 1:
                events[3]["ns"] += 11*10**9
            elif i == 2:
                events[9]["token"] = events[3]["token"]
            elif i == 3:
                events.pop()
            else:
                events[8]["raw"] = events[4]["raw"]
            with self.assertRaises(p.Invalid):
                c.Replay(events, 1).assess(300)

    def test_no_false_reset_or_network_blame(self):
        ring = p.Ring(1)
        self.assertEqual(c.verdict(ring, None, None, None, None, 0, 300)[0], "BOTH_LOST")
        with self.assertRaises(p.Invalid):
            c.verdict(ring, True, None, None, None, 0, 300)

    def test_clocks_and_counters(self):
        for changes in (dict(kicks=0), dict(lease=7200), dict(battery=45000),
                        dict(processes=2), dict(uptime=99)):
            with self.assertRaises(p.Invalid):
                c.validate_rows(p.decode(wire(b"U", 2, 30000, row(1)+row(2, **changes)), b"U", KEY)[4])


class Callbacks(unittest.TestCase):
    @unittest.skipUnless(shutil.which("qemu-aarch64") and shutil.which("aarch64-linux-gnu-gcc"),
                         "requires ARM64 cross tools")
    def test_arm64_inputs(self):
        # Exercise event adapters separately from the timed full-system VM.
        source = r'''
#include <assert.h>
#include "meter.h"
int main(void)
{
    struct meter m = {0};
    uint32_t zones[ZONES], first[] = {1,2,3,4}, changed[] = {1,2,3,5};
    for (int i=0; i<ZONES; i++) zones[i] = 35000;
    zones[16] = 69999;
    power(&m, 44999, 35000, 100, -4500, 2, zones);
    assert(!m.current.reason && m.current.cpu_mc == 69999 && m.current.current_ua == -4500);
    zones[16]++;
    power(&m, 44999, 35000, 100, -4500, 2, zones);
    assert(m.current.reason == HOT);
    m = (struct meter){0};
    zones[16] = 0;
    power(&m, 30000, 32000, 100, 0, 2, zones);
    assert(m.current.reason == SENSOR);
    m = (struct meter){0};
    lease(&m, 0, 120, first, 0);
    lease(&m, 60, 120, first, 1);
    assert(m.current.renew == 1 && m.expiry == 180);
    lease(&m, 120, 120, changed, 1);
    assert(m.current.reason == LEASE && m.expiry == 180);
    m = (struct meter){0};
    lease(&m, 0, 120, first, 0);
    lease(&m, 120, 120, first, 1);
    assert(m.current.dhcp_fail && m.expiry == 120);
    m = (struct meter){0};
    message(&m, "6,1,0,-;start");
    message(&m, "3,4,0,-;brcmfmac: error");
    message(&m, "3,4,0,-;brcmfmac: error");
    assert(m.current.brcm_errors == 1 && m.current.kernel_errors == 1);
    assert(m.current.overruns == 2 && m.current.dmesg_delta == 2);
    radio(&m, "Connected to fixture\nsignal: -61 dBm\ntx bitrate: 86.7 MBit/s");
    assert(m.current.rssi_dbm == -61 && m.current.rate_kbps == 86700);
    watchdog(&m, 5, 1, 1);
    watchdog(&m, 10, 1, 0);
    assert(m.current.reason == KEEPALIVE && m.last_kick == 5 && m.current.kicks == 1);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp)/"inputs"
            subprocess.run(["aarch64-linux-gnu-gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                            "-O2", "-static", "-I", HERE, HERE/"meter.c", "-x", "c", "-", "-o", binary],
                           input=source, text=True, check=True, timeout=30)
            self.assertIn(b"ARM aarch64", subprocess.check_output(["file", binary]))
            subprocess.run(["qemu-aarch64", binary], check=True, timeout=10, cwd=tmp)


class ReturnBudget(unittest.TestCase):
    def test_one_late_reset(self):
        r = timeline.estimate(45900, 0, 104)
        self.assertEqual((r["normal"], r["late_reset"], r["spare"]), (44570, 45547, 353))
        self.assertLess(r["last_exchange"], timeline.WINDOW["service"])
        self.assertFalse(r["device_authority"])
        self.assertTrue(timeline.estimate(45607, 293, 104)["fits"])

    def test_deadline_edges(self):
        for args in [(2100, 0, 90), (45900, 294, 90), (45606, 0, 90),
                     (45900, 0, 105), (45900, 0, 59)]:
            self.assertFalse(timeline.estimate(*args)["fits"])
        for bad in [-1, 1.2, False]:
            with self.assertRaises(ValueError):
                timeline.estimate(45900, bad, 90)


if __name__ == "__main__":
    unittest.main()
