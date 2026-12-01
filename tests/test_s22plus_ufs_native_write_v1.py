"""Roadmap step 4d: the V20 report (range-gated read-write native_data mount), the gate window and the decoder."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = ROOT / "workspace/public/src/mainline/s22plus_ufs_link_h0"
UP = ROOT / "workspace/public/src/mainline/s22plus_ufs_upstream_h0"
sys.path[:0] = [str(LINK), str(UP), str(Path(__file__).resolve().parent)]
import handover_build  # noqa: E402
import link_wire as w  # noqa: E402
import report_modes  # noqa: E402
from test_s22plus_ufs_native_mount_v1 import BASE, MOUNT, KEY, ID, WIT, words, without_symbol  # noqa: E402

P = -115
FIRST, LAST = 12115456, 62305023
PREV = words("11" * 32)
NEW = words("22" * 32)
SB2 = words("33" * 32)
PENDING_W = [P, 0] + [0] * 8 + [P, P, 0] + [0] * 8 + [P, P, 0, 0] + [0] * 8 + [P, P, 0, 0]


def write_part(prev_rc=-2, prev_seq=0, writes=40, blocks=300):
    prev = PREV if prev_rc == 0 else [0] * 8
    seq = prev_seq + 1 if prev_rc == 0 else 1
    return [prev_rc, prev_seq, *prev, 0, 0, seq, *NEW, 0, 0, w.NATIVE_CLEAN_INCOMPAT, 1, *SB2, 0, 0, writes, blocks]


def values(step=16, rc=0, mount=None, wp=None, sb=None):
    v = [rc, step, report_modes.tag(20)] + BASE[3:] + (mount or MOUNT) + (wp or write_part())
    if sb is not None:
        v[73:81] = sb
    return v


def decode(v):
    line = (" ".join(map(str, v)) + "\n").encode()
    raw = b"G030RES1" + WIT[8:w.HEADER.size] + struct.pack("<III", 0, 0, len(line)) + \
        line.ljust(report_modes.ENVELOPE[20], b"\0")
    return w.result(raw + w.tag(KEY, ID, 20, raw), WIT, KEY, ID, report_version=20)


GATE_FIXTURE = r"""
#include <stdio.h>
#include "g0q_ufs_gate.h"
static int w10(unsigned long long lba, unsigned len, unsigned char lun, unsigned clen)
{
	unsigned char c[16] = {0x2a, 0, lba >> 24, lba >> 16, lba >> 8, lba, 0, len >> 8, len};
	return g0q_gate_native_write(c, clen, lun);
}
static int w16(unsigned long long lba, unsigned long long len, unsigned char lun)
{
	unsigned char c[16] = {0x8a};
	for (int i = 0; i < 8; i++) c[2 + i] = lba >> (56 - 8 * i);
	for (int i = 0; i < 4; i++) c[10 + i] = len >> (24 - 8 * i);
	return g0q_gate_native_write(c, 16, lun);
}
int main(void)
{
	unsigned long long F = 12115456ULL, L = 62305023ULL;
	printf("%d %d %d %d %d %d %d %d %d %d %d %d %d %d\n",
	       w10(F, 1, 0, 10), w10(F - 1, 1, 0, 10), w10(F - 1, 2, 0, 10), w10(L, 1, 0, 10), w10(L, 2, 0, 10),
	       w10(F, 0, 0, 10), w10(F, 1, 1, 10), w10(F, 1, 0xd0, 10), w10(F, 1, 0, 9),
	       w16(L, 1, 0), w16(L + 1, 1, 0), w16(F, 0xffffffffULL, 0), w16(0xffffffffffffff00ULL, 0x200, 0),
	       w16(1ULL << 32 | F, 1, 0));
	unsigned char other[16] = {0x2e, 0, F >> 24, F >> 16, F >> 8, F, 0, 0, 1};	/* WRITE AND VERIFY */
	unsigned char same[16] = {0x41, 0, F >> 24, F >> 16, F >> 8, F, 0, 0, 1};	/* WRITE SAME(10) */
	printf("%d %d %d\n", g0q_gate_native_write(other, 10, 0), g0q_gate_native_write(same, 10, 0),
	       g0q_gate_scsi_allowed((const unsigned char *)"\x2a", 10, 0));
	return 0;
}
"""


@unittest.skipUnless(shutil.which("cc"), "host C compiler required")
class GateWindow(unittest.TestCase):
    def test_native_write_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "f.c", Path(tmp) / "f"
            src.write_text(GATE_FIXTURE)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Werror", "-I", str(UP), str(src), "-o", str(exe)], check=True)
            out = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout.split("\n")
        # first block in, one before out, straddling start out, last in, past end out, zero length out,
        # other LUN / W-LU out, short CDB out; WRITE(16) last in, past end out, huge length out,
        # wrapping LBA out, high 32 bits set out
        self.assertEqual(out[0].split(), "1 0 0 1 0 0 0 0 0 1 0 0 0 0".split())
        # WRITE AND VERIFY / WRITE SAME are never window writes; the base policy still refuses WRITE(10)
        self.assertEqual(out[1].split(), ["0", "0", "0"])

    def test_window_exists_only_in_the_v20_build(self):
        gate = (UP / "g0q_ufs_gate.h").read_text()
        plain = without_symbol(gate, "G0Q_NATIVE_WRITE")
        self.assertNotIn("write_until", plain)
        self.assertNotIn("g0q_gate_native_write(cmd", plain)
        # The window has its own expiry: the gate refuses window writes once the budget ends.
        self.assertIn("if (until && ktime_get_boottime_ns() < until &&\n\t\t    "
                      "g0q_gate_native_write(cmd->cmnd, cmd->cmd_len, lun))", gate)


class ReportFormat(unittest.TestCase):
    def test_field_count_tag_and_envelope(self):
        text = (UP / "g0q_handover.c").read_text()
        block = text[text.index("#ifdef G0Q_NATIVE_WRITE\n\t{\n\t\tu32 writes[2];"):]
        block = block[:block.index("#endif")]
        extra = sum(f.count("%") for f in re.findall(r'"([^"]*%[^"]*)"', block)) + 7 * block.count("for (i = 0; i < 8; i++)")
        self.assertEqual(report_modes.FIELDS[19] + extra, report_modes.FIELDS[20])
        self.assertIn(f"#define G0Q_HANDOVER_TAG\t0x{report_modes.tag(20):08x}U", text)
        header = (LINK / "link-report.h").read_text()
        h = header[header.index("#elif defined(G0Q_NATIVE_WRITE)"):header.index("#elif defined(G0Q_NATIVE_MOUNT)")]
        self.assertIn(f"#define G0Q_REPORT_FIELDS {report_modes.FIELDS[20]}", h)
        self.assertIn(f"#define G0Q_REPORT_BYTES {report_modes.ENVELOPE[20]}U", h)
        signed = (0, 5, 6, 7, 8, 26, 35, 69, 72, 82, 83, 94, 95, 96, 106, 107, 117, 118, 129, 130)
        widest = [-4095 if i in signed else 2**32 - 1 for i in range(133)]
        self.assertLess(len(" ".join(map(str, widest))) + 1, report_modes.ENVELOPE[20])

    def test_build_defines_and_sources(self):
        self.assertEqual(handover_build.sources(20), handover_build.sources(19))
        self.assertEqual(report_modes.defines(20)[-3:], ["G0Q_UPSTREAM_HANDOVER", "G0Q_NATIVE_MOUNT", "G0Q_NATIVE_WRITE"])
        text = (UP / "handover_build.py").read_text()
        self.assertIn('"CFLAGS_ufshcd.o += -DG0Q_NATIVE_WRITE\\n" if version == 20', text)

    def test_stage_write_order(self):
        text = (UP / "g0q_native_mount.h").read_text()
        body = text[text.index("static int g0q_native_write("):]
        body = body[:body.index("\n}\n")]
        self.assertLess(body.index("g0q_gate_write_window(until - G0Q_WINDOW_MARGIN_NS)"), body.index("g0q_native_remount(path, dev, true"))
        claim = body.index("claim = g0q_native_claim(mounted, until);")
        self.assertLess(claim, body.index("g0q_gate_write_window(0);\n\tset_disk_ro(disk, true);\n\tif (IS_ERR(claim))"))
        self.assertEqual(body.count("g0q_gate_write_window(until - G0Q_WINDOW_MARGIN_NS)"), 1)
        self.assertNotIn("fput(claim)", body.replace("g0q_claim_put(claim)", ""))   # claims are yielded synchronously
        self.assertNotIn("O_TRUNC", text)
        for needle in ('"nodiscard"', '"noinit_itable"', "O_NOFOLLOW", "vfs_fsync(f, 0)", "MNT_NODEV | MNT_NOSUID | MNT_NOEXEC"):
            self.assertIn(needle, text)
        self.assertEqual(text.count("kernel_write("), 1)
        self.assertEqual(text.count("file_open_root("), 1)


class Decoder(unittest.TestCase):
    def test_first_run_without_a_marker(self):
        f = decode(values())
        self.assertEqual((f["status"], f["report"], f["step"]), ("UFS_LINK_COMPLETED", "V20_NATIVE_WRITE", "DONE"))
        self.assertEqual((f["write"]["previous_errno"], f["write"]["sequence"]), (2, 1))

    def test_later_run_chains_the_marker(self):
        f = decode(values(wp=write_part(prev_rc=0, prev_seq=4), sb=words("44" * 32)))
        self.assertEqual((f["status"], f["write"]["sequence"], f["write"]["previous_sequence"]), ("UFS_LINK_COMPLETED", 5, 4))

    def test_wrong_sequence_or_no_window_write_is_rejected_or_incomplete(self):
        wp = write_part()
        wp[12] = 2
        with self.assertRaises(ValueError):
            decode(values(wp=wp))
        with self.assertRaises(ValueError):     # a read-write mount always writes its superblock
            decode(values(wp=write_part(writes=0, blocks=0)))

    def test_empty_marker_from_an_interrupted_create(self):
        f = decode(values(wp=write_part(prev_rc=-w.ENODATA)))
        self.assertEqual((f["status"], f["write"]["sequence"]), ("UFS_LINK_COMPLETED", 1))

    def test_unpinned_files_stop_before_any_write(self):
        mount = MOUNT[:12] + [1, 0, -w.ESTALE, 6, 3594690] + words("55" * 32) + [0, 0]
        f = decode(values(step=10, rc=-w.ESTALE, mount=mount, wp=PENDING_W))
        self.assertEqual((f["step"], f["native"]["files_errno"], f["write"]["rw_mount_errno"]), ("MOUNTED", w.ESTALE, 115))

    def test_unclean_superblock_after_release(self):
        wp = write_part()
        wp[22], wp[23] = -w.EUCLEAN, 0x2c6
        f = decode(values(step=14, rc=-w.EUCLEAN, wp=wp[:33] + [P, P, 40, 300]))
        self.assertEqual((f["step"], f["write"]["clean_errno"]), ("WRITTEN", w.EUCLEAN))

    def test_bad_marker_stops_before_the_write(self):
        mount = MOUNT[:]
        wp = [-w.EBADMSG] + PENDING_W[1:]
        f = decode(values(step=11, rc=-w.EBADMSG, mount=mount, wp=wp))
        self.assertEqual((f["step"], f["write"]["previous_errno"], f["status"]), ("FILES", w.EBADMSG, "NO_PROOF"))

    def test_rw_mount_failure(self):
        wp = [-2, 0] + [0] * 8 + [-22] + PENDING_W[11:]
        f = decode(values(step=12, rc=-22, wp=wp))
        self.assertEqual((f["step"], f["write"]["rw_mount_errno"]), ("RELEASED", 22))

    def test_frozen_snapshots(self):
        released = [-2, 0] + [0] * 8 + PENDING_W[10:]
        rwmount = [-2, 0] + [0] * 8 + [0, P, 0] + [0] * 8 + [P, P, 0, 0] + [0] * 8 + [P, P, 5, 40]
        written = write_part()[:21] + [P, P, 0, 0] + [0] * 8 + [P, P, 9, 60]
        clean = write_part()[:33] + [P, P, 40, 300]
        for step, wp in ((12, released), (13, rwmount), (14, written), (15, clean)):
            f = decode(values(step=step, rc=-110, wp=wp))
            self.assertEqual((f["step"], f["timed_out"]), (w.WRITE_STEPS[step], True))

    def test_inconsistent_reports_are_rejected(self):
        bad = [
            values(step=11, rc=-110, mount=MOUNT[:25] + [P, P], wp=[P, 0] + [0] * 8 + PENDING_W[10:35] + [3, 9]),   # window writes before the phase
            values(wp=write_part()[:22] + [0, 0x2c6] + write_part()[24:]),               # clean with recovery needed
            values(wp=write_part()[:21] + [-16] + write_part()[22:]),                    # -EBUSY release
            values(step=15, rc=0),                                                       # rc 0 below DONE
            values(step=13, rc=-5, wp=[-2, 0] + [0] * 8 + [0, -5, 0] + [0] * 8 + [P, P, 0, 0] + [0] * 8 + [P, P, 3, 9]),
            # finished write failure without the reported release
            values(step=11, rc=-110, mount=MOUNT[:25] + [-110, P], wp=PENDING_W),         # finished FILES, marker pending
            values(step=11, rc=-110, mount=MOUNT[:25] + [-110, P], wp=[-w.EBADMSG] + PENDING_W[1:]),  # masked marker
            values(step=15, rc=-110, wp=write_part()[:33] + [P, 0, 40, 300]),            # read-back release, no read-back
            values(wp=write_part()[:24] + [0x10001] + write_part()[25:]),               # state wider than u16
            values(mount=MOUNT[:12] + [1, 0, 0, 6, 3594690] + MOUNT[17:]),               # unpinned files accepted
            values(wp=write_part()[:24] + [5] + write_part()[25:]),                     # clean state not exactly 1
            values(step=11, rc=-110, mount=MOUNT[:25] + [P, P], wp=[-w.ENODATA] + PENDING_W[1:]),  # marker before release
            values(wp=write_part(prev_rc=0, prev_seq=0xfffffffe)),                      # previous sequence too high
        ]
        for v in bad:
            with self.assertRaises(ValueError):
                decode(v)

    def test_v19_and_v18_reports_still_decode(self):
        f = decode.__globals__["w"].result  # noqa: F841 (import check)
        from test_s22plus_ufs_native_mount_v1 import decode as decode19, good
        self.assertEqual(decode19(good())["report"], "V19_NATIVE_MOUNT")


if __name__ == "__main__":
    unittest.main()
