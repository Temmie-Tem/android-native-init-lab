"""ARM64 reachability table for the generated LINK_02 owner and its receiver."""
from pathlib import Path
import hashlib
import itertools
import subprocess
import sys
import tempfile
import unittest

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
SRC = ROOT/"workspace/public/src"
OUT = ROOT/"workspace/private/outputs"
BOARD = OUT/"s22plus-v2-link02-h0-j53hb0rx/link02"
sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended/link02"))
import receiver as rx


def section(text, start, end):
    offset = text.index(start)
    return text[offset:text.index(end, offset)]


def compile_table(folder):
    # Same MX_FAKE transport boundary and user-mode ARM64 harness as
    # s22plus_v2_usb_boot_analysis.py:200–226. Use the sealed owner's bytes.
    source = (BOARD/"owner.c").read_bytes()
    if hashlib.sha256(source).hexdigest() != "a9c90ccb998d5eabd02295906d19be070c79bfadfa9cc8d07e93383a016c4c24":
        raise ValueError("wrong LINK_02 owner")
    owner = source.decode()
    board = (BOARD/"board.inc").read_text()
    if board != (SRC/"mainline/s22plus_wdt_h0/handset/board.inc").read_text():
        raise ValueError("wrong route policy")
    route = [board.splitlines()[0], "static uint64_t deadline;",
             section(board, "static void g_put32(", "\n"),
             board[board.index("/* ---- rendered max77705-usb-route.h"):]]
    (folder/"route.inc").write_text("\n".join(route))
    # Run the real timeout loop, stopping at the first poll error. No
    # sockets are opened and no successful accept is possible in this fixture.
    header = (BOARD/"phase_peer.h").read_text()
    parts = [section(owner, "static void usb_tick(void){", "\n"),
             "static void begin_and_poll(void) { int s = -1;",
             section(owner, "    deadline=90000;", "\n"),
             section(owner, "    w12_route_authorized=1;", "    int usb_errno=usb();"),
             section(owner, "    while(now_ms()<90000)", "        struct sockaddr_in peer;"),
             "        assert(0); } }",
             section(header, "static void apt_w32(", "\n"),
             section(header, "static void apt_w64(", "\n"),
             section(owner, "struct diag_snapshot {", "static void diag_send"),
             "static void snapshot(int rc, int usb_errno) {",
             section(owner, "    const uint64_t when=now_ms();", "    int local[2];"),
             section(owner, "    if(when>=115000", " || socketpair") + ") goto done;",
             "    assert(fwrite(&snap, sizeof(snap), 1, stdout) == 1); done: return; }"]
    (folder/"owner.inc").write_text("\n".join(parts))
    exe = folder/"table"
    subprocess.run(["aarch64-linux-gnu-gcc", "-static", "-O2", "-std=gnu11", "-Wall", "-Werror",
                    "-Wno-unused-function", "-I", folder, TESTS/"s22plus_v2_link02_gate_table.c",
                    "-o", exe], check=True, timeout=45)
    if b"ARM aarch64" not in subprocess.check_output(["file", exe]):
        raise ValueError("wrong fixture architecture")
    return exe


def boundaries(*points):
    return {p+d for p in points for d in (-1, 0, 1)}


def dispatches(start):
    return sorted(boundaries(start+3200, 88800, 89000, 90000) | {start+3333, 65000})


def witnesses(exe, starts):
    script = "".join(f"{s} {d}\n" for s in starts for d in dispatches(s))
    raw = subprocess.check_output(["qemu-aarch64", exe], input=script.encode(), timeout=45)
    earliest = {}
    for row in rx.SNAPSHOT.iter_unpack(raw):
        snap = rx.Snapshot(*row)
        if (snap.rc, snap.adapter, snap.have_last, snap.usb_errno) != (12, 0, 1, 0):
            raise ValueError("fixture did not enter the peer failure path")
        key = (snap.start, snap.gate, snap.udc, snap.writes, snap.status, snap.echo, snap.dispatch)
        earliest[key] = min(earliest.get(key, snap.when), snap.when)
    return earliest


@unittest.skipUnless((BOARD/"owner.c").is_file(), "requires retained LINK_02 build")
class GateTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.starts = sorted({32000, 32713, 89000, 90000} | boundaries(85600, 85800, 88600, 88800))
        with tempfile.TemporaryDirectory(dir=OUT) as temp:
            cls.first = witnesses(compile_table(Path(temp)), cls.starts)

    def test_producer_reachability(self):
        first = self.first
        self.assertEqual({key[1] for key in first}, set(range(12)) - {8})
        self.assertEqual({key[2] for key in first}, {*range(10), 254, 255})
        self.assertEqual({key[4:6] for key in first if key[3]}, {(0, 6), (1, 0), (2, 0), (3, 0), (0, 0)})
        # First occurrence from the C traces, independent of Snapshot.check.
        for gate, udc, when in ((9, 255, 32200), (9, 8, 32400), (2, 8, 32200), (2, 1, 32400),
                                (0, 8, 32200), (10, 8, 32200), (3, 8, 35200), (4, 8, 35400)):
            self.assertEqual(first[32000, gate, udc, 0, 0, 0, 0], when)
        self.assertNotIn((88601, 9, 8, 0, 0, 0, 0), first)
        self.assertIn((88600, 9, 8, 0, 0, 0, 0), first)

    def test_receiver_matches_producer(self):
        first, starts = self.first, self.starts
        for (start, gate, udc, writes, status, echo, dispatch), when in first.items():
            rx.Snapshot(12, 0, 1, gate, writes, status, echo, udc, 0, when, start, dispatch).check()
        # Snapshot can follow the last observed state immediately or after
        # descheduling, without any additional tick. Compare both sides of
        # every transition, including the last admitted poll and late exits.
        count = 0
        for start in starts:
            table = [(0, 0, 0, 0)]
            table.extend((1, status, echo, d) for d in dispatches(start)
                         for status, echo in ((0, 6), (1, 0), (2, 0), (3, 0), (0, 0)))
            for writes, status, echo, dispatch in table:
                times = (boundaries(dispatch, dispatch+200) if writes else
                         boundaries(start, start+200, start+400, start+3200, start+3400))
                times |= {32300, 88999, 89000, 89001, 90000, 92000, 114999, 115000}
                for gate, udc in itertools.product(range(12), (*range(10), 254, 255)):
                    key = start, gate, udc, writes, status, echo, dispatch
                    minimum = first.get(key, 115000)
                    for when in times:
                        sample = rx.Snapshot(12, 0, 1, gate, writes, status, echo, udc, 0, when, start, dispatch)
                        try:
                            sample.check()
                            accepted = True
                        except ValueError:
                            accepted = False
                        if accepted != (minimum <= when < 115000):
                            self.fail(f"{sample} accepted={accepted}, first producer witness={first.get(key)}")
                        count += 1
        print(f"ARM64 gate table: {len(first)} distinct witnesses, {count} comparisons")


if __name__ == "__main__":
    unittest.main()
