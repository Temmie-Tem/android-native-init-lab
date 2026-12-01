"""Roadmap step 4c: the V19 report (read-only native_data mount on the upstream stack) and its decoder."""
import hashlib
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = ROOT / "workspace/public/src/mainline/s22plus_ufs_link_h0"
UP = ROOT / "workspace/public/src/mainline/s22plus_ufs_upstream_h0"
sys.path[:0] = [str(LINK), str(UP)]
import handover_build  # noqa: E402
import link_wire as w  # noqa: E402
import report_modes  # noqa: E402

KEY, ID, FIRST, SECOND, BOOT = (bytes([i]) * n for i, n in ((1, 32), (2, 32), (3, 32), (4, 32), (5, 16)))
WIT = w.frame(b"G030WIT1", 17, KEY, ID, FIRST, SECOND, BOOT, 2000, 63000, floor_ms=w.FLOOR_MS)
P = -115  # -EINPROGRESS


def words(hexdigest):
    raw = bytes.fromhex(hexdigest)
    return [int.from_bytes(raw[i:i + 4], "big") for i in range(0, 32, 4)]


# ML066's gate: six refused probe attribute writes, no refused SCSI command.
GATE = [289, 0, 18, 6, 6, 0x12cf, 0, 1, 1] + [0] * 8 + [(4 << 8) | 0x0d] * 3 + [(4 << 8) | 0x03] * 3 + [0, 0]
BASE = [0, 12, report_modes.tag(19), 68349, 55, 0, 0, 0, 0, 1, 0, 0, 0, 0,
        4, 4, 2, 2, 1, 1, 2, 0x310, 408, 9, 4096, 62305280, 0, *words(w.HANDOVER_GPT_SHA256),
        0, *words(w.STORAGE_PATTERN_SHA256), *GATE]
MOUNT = [0, w.NATIVE_START, w.NATIVE_BLOCKS, 0, *words(w.NATIVE_SUPER_SHA256), 1, 0, 0, 6, w.NATIVE_FILES_BYTES,
         *words(w.NATIVE_FILES_SHA256), 0, 0]
PENDING = [P, 0, 0, P] + [0] * 8 + [0, P, P, 0, 0] + [0] * 8 + [P, P]


def without_symbol(text, symbol):
    """The source as compiled with `symbol` undefined (only its own #ifdef/#ifndef blocks are resolved)."""
    out, stack = [], []
    for line in text.splitlines(keepends=True):
        word = line.split()
        if word[:2] in (["#ifdef", symbol], ["#ifndef", symbol]):
            stack.append(["mine", word[0] == "#ifndef"])
            continue
        if word and word[0] in ("#if", "#ifdef", "#ifndef"):
            stack.append(["other", True])
        elif word and word[0] in ("#else", "#elif") and stack and stack[-1][0] == "mine":
            stack[-1][1] = not stack[-1][1]
            continue
        elif word and word[0] == "#endif" and stack:
            if stack.pop()[0] == "mine":
                continue
        if all(keep for _, keep in stack):
            out.append(line)
    return "".join(out)


def good(**overrides):
    v = BASE + MOUNT
    for index, value in overrides.items():
        v[int(index[1:])] = value
    return v


def at(step, rc, mount):
    """A report whose 4c part is `mount` (27 values) at `step` with overall rc."""
    return [rc, step] + BASE[2:] + mount


def record(values):
    line = (" ".join(map(str, values)) + "\n").encode()
    raw = b"G030RES1" + WIT[8:w.HEADER.size] + struct.pack("<III", 0, 0, len(line)) + \
        line.ljust(report_modes.ENVELOPE[19], b"\0")
    return raw + w.tag(KEY, ID, 20, raw)


def decode(values):
    return w.result(record(values), WIT, KEY, ID, report_version=19)


class ReportFormat(unittest.TestCase):
    def test_producer_field_count_equals_the_declaration(self):
        text = (UP / "g0q_handover.c").read_text()
        head = re.search(r'n = scnprintf\(buf, PAGE_SIZE, "([^"]*)"', text).group(1)
        native = text[text.index("#ifdef G0Q_NATIVE_MOUNT\n\tn += scnprintf"):]
        native = native[:native.index("#endif")]
        extra = sum(f.count("%") for f in re.findall(r'"([^"]*%[^"]*)"', native))
        extra += 7 * native.count("for (i = 0; i < 8; i++)")    # each loop prints 8 words for one "%u"
        self.assertEqual(head.count("%") + 8 + 1 + 8 + 25, report_modes.FIELDS[18])
        self.assertEqual(report_modes.FIELDS[18] + extra, report_modes.FIELDS[19])
        self.assertIn(f"#define G0Q_HANDOVER_TAG\t0x{report_modes.tag(19):08x}U", text)

    def test_observer_header_declares_the_v19_envelope(self):
        header = (LINK / "link-report.h").read_text()
        block = header[header.index("#elif defined(G0Q_NATIVE_MOUNT)"):header.index("#elif defined(G0Q_UPSTREAM_HANDOVER)")]
        self.assertIn(f"#define G0Q_REPORT_TAG 0x{report_modes.tag(19):08x}U", block)
        self.assertIn(f"#define G0Q_REPORT_FIELDS {report_modes.FIELDS[19]}", block)
        self.assertIn(f"#define G0Q_REPORT_BYTES {report_modes.ENVELOPE[19]}U", block)

    def test_worst_case_line_fits_the_envelope(self):
        signed = (0, 5, 6, 7, 8, 26, 35, 69, 72, 82, 83, 94, 95)
        widest = [-4095 if i in signed else 2**32 - 1 for i in range(96)]
        self.assertLess(len(" ".join(map(str, widest))) + 1, report_modes.ENVELOPE[19])

    def test_v18_schema_and_sources_are_unchanged(self):
        self.assertEqual((report_modes.FIELDS[18], report_modes.ENVELOPE[18], report_modes.tag(18)),
                         (69, 1024, 0xf0300000))
        self.assertEqual(report_modes.defines(19)[-2:], ["G0Q_UPSTREAM_HANDOVER", "G0Q_NATIVE_MOUNT"])
        self.assertEqual(handover_build.sources(18), handover_build.SOURCES)
        self.assertEqual(handover_build.sources(19), handover_build.SOURCES + ("g0q_native_mount.h",))

    def test_stage_pins_match_the_decoder(self):
        text = without_symbol((UP / "g0q_native_mount.h").read_text(), "G0Q_NATIVE_CENSUS")

        def array(name):
            body = re.search(name + r"\[SHA256_DIGEST_SIZE\] = \{([^}]*)\}", text).group(1)
            return bytes(int(x, 16) for x in re.findall(r"0x([0-9a-f]{2})", body)).hex()
        self.assertEqual(array("g0q_gpt_pinned"), w.HANDOVER_GPT_SHA256)
        self.assertEqual(array("g0q_super_pinned"), w.NATIVE_SUPER_SHA256)
        self.assertIn(f"#define G0Q_NATIVE_START\t{w.NATIVE_START}ULL", text)
        self.assertIn(f"#define G0Q_NATIVE_BLOCKS\t{w.NATIVE_BLOCKS}ULL", text)
        files = re.search(r"g0q_native_files\[\] = \{([^}]*)\}", text).group(1)
        self.assertEqual(len(re.findall(r'"[^"]+"', files)), w.NATIVE_FILES)

    def test_stage_has_no_write_path(self):
        text = without_symbol((UP / "g0q_native_mount.h").read_text(), "G0Q_NATIVE_WRITE")
        for banned in ("kernel_write", "vfs_write", "submit_bio", "BLK_OPEN_WRITE", "O_RDWR", "O_WRONLY",
                       "set_disk_ro(disk, false)", "\"rw\""):
            self.assertNotIn(banned, text)
        self.assertIn('vfs_parse_fs_string(fc, "noload", NULL)', text)
        self.assertIn("fs_context_for_mount(type, rw ? 0 : SB_RDONLY)", text)
        self.assertIn("g0q_native_mount(path, false)", text)    # V19 never asks for a read-write mount
        self.assertNotIn("g0q_native_mount(path, true)", text)
        self.assertNotIn("g0q_native_remount(", text)

    def test_files_digest_from_the_original_root(self):
        tar = ROOT / "workspace/private/outputs/s22plus-debian-bootstrap-h0-20260921-1/rootfs.tar"
        if not tar.exists():
            self.skipTest("private rootfs archive absent")
        import tarfile
        text = (UP / "g0q_native_mount.h").read_text()
        names = re.findall(r'"([^"]+)"', re.search(r"g0q_native_files\[\] = \{([^}]*)\}", text).group(1))
        with tarfile.open(tar) as tf:
            members = {m.name.lstrip("./"): m for m in tf.getmembers()}
            data = [tf.extractfile(members[n]).read() for n in names]
        self.assertEqual(sum(map(len, data)), w.NATIVE_FILES_BYTES)
        self.assertEqual(hashlib.sha256(b"".join(hashlib.sha256(d).digest() for d in data)).hexdigest(),
                         w.NATIVE_FILES_SHA256)


class Decoder(unittest.TestCase):
    def test_complete_mount(self):
        facts = decode(good())
        self.assertEqual((facts["status"], facts["report"], facts["step"]), ("UFS_LINK_COMPLETED", "V19_NATIVE_MOUNT", "DONE"))
        n = facts["native"]
        self.assertEqual(n["files_sha256"], w.NATIVE_FILES_SHA256)
        self.assertTrue(n["disk_read_only"] and facts["recovery_return"])

    def test_refused_scsi_command_blocks_completion(self):
        values = good(v45=1)
        values[44 + 9 + 0x2a // 32] |= 1 << (0x2a % 32)
        facts = decode(values)
        self.assertEqual(facts["status"], "NO_PROOF")
        self.assertEqual(facts["gate"]["refused_opcodes"], ["0x2a"])

    def test_other_file_digest_is_not_completed(self):
        self.assertEqual(decode(good(v86=1))["status"], "NO_PROOF")

    def test_changed_superblock_is_not_mounted(self):
        other = words(hashlib.sha256(b"x").hexdigest())
        values = at(8, -w.ESTALE, [0, w.NATIVE_START, w.NATIVE_BLOCKS, -w.ESTALE, *other] + PENDING[12:])
        facts = decode(values)
        self.assertEqual((facts["step"], facts["native"]["superblock_errno"], facts["native"]["mount_errno"]),
                         ("PART", w.ESTALE, 115))
        self.assertTrue(facts["recovery_return"])

    def test_gpt_mismatch_refuses_the_partition(self):
        values = at(7, -w.ESTALE, [-w.ESTALE] + PENDING[1:])
        values[27] = 1
        self.assertEqual(decode(values)["native"]["partition_errno"], w.ESTALE)
        values[27] = BASE[27]
        with self.assertRaises(ValueError):
            decode(values)  # a pinned GPT never yields -ESTALE

    def test_wrong_geometry(self):
        values = at(7, -w.ENXIO, [-w.ENXIO, 1, 2] + PENDING[3:])
        self.assertEqual(decode(values)["native"]["partition"], dict(start=1, blocks=2))

    def test_frozen_snapshots(self):
        sup = MOUNT[:12] + [1]
        cases = {
            "BLOCK": (7, PENDING),
            "PART": (8, MOUNT[:4] + [0] * 8 + PENDING[12:]),
            "SUPER": (9, MOUNT[:12] + [1, P, P, 0, 0] + [0] * 8 + [P, P]),
            "MOUNTED": (10, sup + [0, P, 0, 0] + [0] * 8 + [P, P]),
            "FILES": (11, MOUNT[:25] + [P, P]),
        }
        for name, (step, mount) in cases.items():
            if name == "PART":
                mount = MOUNT[:4] + PENDING[4:]
                mount[3] = P
            facts = decode(at(step, -110, mount))
            self.assertEqual((facts["step"], facts["timed_out"], facts["status"]), (name, True, "NO_PROOF"), name)

    def test_mount_failure_then_nothing_else(self):
        values = at(9, -22, MOUNT[:12] + [1, -22, P, 0, 0] + [0] * 8 + [P, P])
        self.assertEqual(decode(values)["native"]["mount_errno"], 22)

    def test_renamed_device_before_the_mount(self):
        values = at(9, -w.ESTALE, MOUNT[:12] + [1, -w.ESTALE, P, 0, 0] + [0] * 8 + [P, P])
        self.assertEqual(decode(values)["native"]["mount_errno"], w.ESTALE)

    def test_mismatched_mount_still_releases(self):
        values = at(9, -w.EXDEV, MOUNT[:12] + [1, -w.EXDEV, P, 0, 0] + [0] * 8 + [0, P])
        facts = decode(values)
        self.assertEqual((facts["native"]["release_errno"], facts["native"]["superblock_after_errno"]), (0, 115))

    def test_gpt_failure_with_successful_block_read_stops_at_lu0(self):
        values = [-5, 5] + BASE[2:] + PENDING
        values[26] = -5
        values[27:35] = [0] * 8
        facts = decode(values)
        self.assertEqual((facts["step"], facts["block"], facts["status"]), ("LU0", "PATTERN", "NO_PROOF"))

    def test_superblock_read_returning_after_the_budget(self):
        values = at(8, -110, MOUNT[:12] + [0] + PENDING[13:])
        self.assertEqual(decode(values)["native"]["disk_read_only"], False)

    def test_file_failure_releases(self):
        values = at(10, -2, MOUNT[:12] + [1, 0, -2, 3, 70000] + [0] * 8 + [0, 0])
        facts = decode(values)
        self.assertEqual((facts["step"], facts["native"]["files"], facts["native"]["release_errno"]), ("MOUNTED", 3, 0))

    def test_superblock_changed_after_release(self):
        values = good(v0=-w.ESTALE, v1=11, v95=-w.ESTALE)
        self.assertEqual(decode(values)["native"]["superblock_after_errno"], w.ESTALE)

    def test_release_not_proved(self):
        values = good(v0=-110, v1=11, v94=-110, v95=P)
        facts = decode(values)
        self.assertEqual((facts["step"], facts["native"]["release_errno"]), ("FILES", 110))

    def test_inconsistent_reports_are_rejected(self):
        bad = [
            good(v81=0),                    # mounted without the read-only disk
            good(v84=5),                    # complete list with a short count
            good(v1=11),                    # step below DONE with rc 0
            at(8, -w.EROFS, MOUNT[:12] + [1] + PENDING[13:]),   # read-only set yet stopped at PART
            at(7, P, PENDING),             # pending rc that is not a freeze
            at(9, -w.EXDEV, MOUNT[:12] + [1, -w.EXDEV, P, 0, 0] + [0] * 8 + [P, P]),   # finished, release missing
            at(10, -2, MOUNT[:12] + [1, 0, -2, 3, 70000] + [0] * 8 + [P, P]),         # finished, release missing
            good(v0=-110, v1=11, v95=P),   # proved release without the re-read
            at(8, -w.ESTALE, MOUNT[:3] + [-w.ESTALE] + MOUNT[4:12] + PENDING[12:]),  # -ESTALE on the pinned block
            at(9, -w.EXDEV, MOUNT[:12] + [1, -w.EXDEV, P, 0, 0] + [0] * 8 + [0, 0]),   # re-read after a mismatch
            at(7, -22, [-22] + PENDING[1:]),                                          # partition error not retried
            good(v0=-16, v1=11, v94=-16, v95=P),                                      # -EBUSY is retried
            at(10, -2, MOUNT[:12] + [1, 0, -2, 0, 5] + [0] * 8 + [0, 0]),             # bytes without a file
            at(10, -110, MOUNT[:12] + [1, 0, P, 2, 70000] + [0] * 8 + [P, P]),         # frozen MOUNTED with progress
        ]
        for values in bad:
            with self.assertRaises(ValueError):
                decode(values)

    def test_v18_report_still_decodes(self):
        v18 = [0, 7, report_modes.tag(18)] + BASE[3:]
        line = (" ".join(map(str, v18)) + "\n").encode()
        raw = b"G030RES1" + WIT[8:w.HEADER.size] + struct.pack("<III", 0, 0, len(line)) + \
            line.ljust(report_modes.ENVELOPE[18], b"\0")
        facts = w.result(raw + w.tag(KEY, ID, 20, raw), WIT, KEY, ID, report_version=18)
        self.assertEqual((facts["status"], facts["report"]), ("UFS_LINK_COMPLETED", "V18_UPSTREAM_HANDOVER"))
        self.assertNotIn("native", facts)


if __name__ == "__main__":
    unittest.main()
