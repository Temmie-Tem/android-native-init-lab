"""Tiny synthetic files and in-memory, per-test Ed25519 keys only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "workspace/public/src/platform/base_v2"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import signed_rescue_h0 as lab


class SignedRescue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "workspace/private")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.signer = Ed25519PrivateKey.generate()
        self.key = self.signer.public_key()
        self.source = self.bundle("good")
        self.good, _ = lab.verify(self.source, self.key, "BOOT", "a")
        self.update = self.bundle("update", generation=8, slot="b", rollback=self.good.identity)
        self.staged = shutil.copytree(self.update, self.base / "slot-b")
        self.pending = lab.stage_root(self.update, self.staged, self.key, self.good, 7, operation=self.base)
        self.state = lab.Rescue(self.pending, self.good, 8, 2, "rescue-pending", self.base)
        self.installed = shutil.copytree(self.source, self.base / "slot-a")

    def sign(self, folder, raw):
        (folder / "manifest").write_bytes(raw)
        (folder / "signature").write_bytes(self.signer.sign(raw))

    def carrier(self, parts, role):
        # Header fields and sections only. No machine code, real DTB or ramdisk.
        page = 4096
        header = bytearray(page)
        header[:8] = b"ANDROID!"
        loader = b"dummy|" + b"|".join(parts[k] for k in ("kernel", "dtb", "initramfs"))
        struct.pack_into("<I", header, 8, len(loader))
        if role == "BOOT":
            struct.pack_into("<I", header, 20, 1584)
            struct.pack_into("<I", header, 40, 4)
            return header + loader.ljust(page, b"\0")
        struct.pack_into("<II", header, 36, page, 2)
        overlay = parts["recovery_dtbo"]
        struct.pack_into("<IQII", header, 1632, len(overlay), 2 * page, 1660, len(parts["abl_dtb"]))
        return header + loader.ljust(page, b"\0") + overlay.ljust(page, b"\0") + parts["abl_dtb"]

    def bundle(self, label, role="BOOT", slot="a", generation=7, rollback=None, **changes):
        folder = self.base / label
        folder.mkdir()
        files = {}
        names = ["image", "kernel", "dtb", "modules", "initramfs"]
        names += ["root"] if role == "BOOT" else ["abl_dtb", "recovery_dtbo"]
        parts = {name: f"synthetic {label} {name}".encode() for name in names}
        parts["image"] = self.carrier(parts, role)
        for name, data in parts.items():
            (folder / name).write_bytes(data)
            files[name] = [len(data), sha256(data).hexdigest()]
        doc = dict(format="FYG8-rescue-h0-v1", state_schema=1, target="SM-S906N/g0q/S906NKSS7FYG8",
                   role=role, slot=slot, generation=generation, rollback=rollback, files=files)
        self.sign(folder, json.dumps(doc | changes, sort_keys=True, separators=(",", ":")).encode())
        return folder

    def test_independent_rescue_and_immutable_image(self):
        folder = self.bundle("rescue", role="RECOVERY", slot="ram")
        expected = (folder / "image").read_bytes()
        _, image = lab.verify(folder, self.key, "RECOVERY", "ram", minimum_recovery=7)
        (folder / "image").write_bytes(b"changed")
        self.assertEqual(image, expected)
        with self.assertRaises(ValueError):
            lab.verify(folder, self.key, "RECOVERY", "ram", minimum_recovery=7)

    def test_recovery_requires_a_trusted_minimum(self):
        old = self.bundle("old", role="RECOVERY", slot="ram", generation=1)
        with self.assertRaises(ValueError):
            lab.verify(old, self.key, "RECOVERY", "ram")
        for minimum in (2, 0, True):
            with self.assertRaises(ValueError):
                lab.verify(old, self.key, "RECOVERY", "ram", minimum_recovery=minimum)

    def test_resigned_unrelated_components_or_malformed_layout(self):
        rescue = self.bundle("rescue", role="RECOVERY", slot="ram")
        for folder, role, slot, names in (
            (self.source, "BOOT", "a", ("kernel", "dtb", "initramfs", "header", "extent", "duplicate")),
            (rescue, "RECOVERY", "ram", ("kernel", "dtb", "abl_dtb", "recovery_dtbo", "offset")),
        ):
            original = (folder / "image").read_bytes()
            doc = json.loads((folder / "manifest").read_bytes())
            for name in names:
                image = bytearray(original)
                if name == "extent":
                    struct.pack_into("<I", image, 8, len(image))
                elif name == "duplicate":
                    size = struct.unpack_from("<I", image, 8)[0]
                    dtb = (folder / "dtb").read_bytes()
                    image[4096 + size:4096 + size + len(dtb)] = dtb
                    struct.pack_into("<I", image, 8, size + len(dtb))
                elif name == "offset":
                    struct.pack_into("<Q", image, 1636, 4096)
                else:
                    index = 40 if name == "header" else image.index((folder / name).read_bytes())
                    image[index] ^= 1
                    if name == "kernel":
                        image.extend((folder / name).read_bytes())  # Decoy outside loader.
                (folder / "image").write_bytes(image)
                doc["files"]["image"] = [len(image), sha256(image).hexdigest()]
                self.sign(folder, json.dumps(doc, sort_keys=True, separators=(",", ":")).encode())
                with self.subTest(role=role, name=name), self.assertRaises(ValueError):
                    lab.verify(folder, self.key, role, slot, minimum_recovery=7)

    def test_wrong_key_and_modified_signature(self):
        with self.assertRaisesRegex(ValueError, "signature"):
            lab.verify(self.source, Ed25519PrivateKey.generate().public_key(), "BOOT", "a")
        sig = self.source / "signature"
        sig.write_bytes(bytes([sig.read_bytes()[0] ^ 1]) + sig.read_bytes()[1:])
        with self.assertRaisesRegex(ValueError, "signature"):
            lab.verify(self.source, self.key, "BOOT", "a")

    def test_noncanonical_even_when_signed(self):
        raw = (self.source / "manifest").read_bytes()
        for modified in (b'{"slot":"b",' + raw[1:], raw + b"\n", b"[]"):
            self.sign(self.source, modified)
            with self.assertRaises(ValueError):
                lab.verify(self.source, self.key, "BOOT", "a")

    def test_signed_wrong_target_slot_schema_or_generation(self):
        for i, change in enumerate((dict(target="SM-S906N/g0q/OTHER"), dict(slot="b"),
                                    dict(state_schema=2), dict(extra=True), dict(generation=True),
                                    dict(generation=0), dict(generation=2**64))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lab.verify(self.bundle(str(i), **change), self.key, "BOOT", "a")

    def test_wrong_partition(self):
        rescue = self.bundle("rescue", role="RECOVERY", slot="ram")
        for role, slot in (("BOOT", "a"), ("BOOT_b", "b"), ("RECOVERY", "a")):
            with self.assertRaises(ValueError):
                lab.verify(rescue, self.key, role, slot)

    def test_partial_corrupt_appended_and_mixed_components(self):
        for name in ("image", "root", "dtb", "kernel", "modules", "initramfs"):
            path = self.source / name
            original = path.read_bytes()
            for data in (original[:-1], original + b"!", b"?" + original[1:]):
                path.write_bytes(data)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    lab.verify(self.source, self.key, "BOOT", "a")
            path.write_bytes(original)

    def test_missing_and_extra_files(self):
        (self.source / "extra").touch()
        (self.installed / "root").unlink()
        for folder in (self.source, self.installed):
            with self.assertRaises(ValueError):
                lab.verify(folder, self.key, "BOOT", "a")

    def test_reject_symlink_and_fifo_without_opening_for_data(self):
        image = self.source / "image"
        image.unlink()
        image.symlink_to(self.installed / "image")
        with self.assertRaisesRegex(ValueError, "regular"):
            lab.verify(self.source, self.key, "BOOT", "a")
        image.unlink()
        os.mkfifo(image)
        with self.assertRaisesRegex(ValueError, "regular"):
            lab.verify(self.source, self.key, "BOOT", "a")

    def test_update_requires_new_generation_inactive_root_and_exact_predecessor(self):
        for i, change in enumerate((dict(generation=6), dict(generation=7), dict(slot="a"),
                                    dict(rollback=None), dict(rollback="0" * 64))):
            args = dict(slot="b", generation=8, rollback=self.good.identity) | change
            source = self.bundle(str(i), **args)
            operation = self.base / f"case-{i}"
            staged = shutil.copytree(source, operation / "slot-b")
            with self.subTest(change=change), self.assertRaises(ValueError):
                lab.stage_root(source, staged, self.key, self.good, 7, operation=operation)

    def test_interrupted_root_update_cannot_publish_pending_pair(self):
        operation = self.base / "torn"
        staged = shutil.copytree(self.update, operation / "slot-b")
        (staged / "root").write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            lab.stage_root(self.update, staged, self.key, self.good, 7, operation=operation)
        self.assertFalse((operation / "pending").exists())
        good, _ = lab.verify(self.source, self.key, "BOOT", "a")
        self.assertEqual(good, self.good)

    def test_exact_rollback_preserves_floor_and_spends_repair(self):
        self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual((self.state.phase, self.state.attempts, self.state.floor), ("pair-verified", 2, 8))
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)
        with self.assertRaises(ValueError):
            lab.stage_root(self.update, self.staged, self.key, self.good, self.state.floor, operation=self.base)

    def test_different_signed_pair_same_generation(self):
        other = self.bundle("other")
        with self.assertRaisesRegex(ValueError, "known-good"):
            self.state.check_repair(other, self.installed, self.key)
        self.assertEqual(self.state.phase, "rescue-pending")

    def test_no_rollback_with_wrong_history(self):
        for change in (dict(attempts=1), dict(attempts=3), dict(floor=9), dict(phase="return-pending"),
                       dict(phase="repair-spent"), dict(pending=replace(self.pending, rollback=None)),
                       dict(pending=replace(self.pending, slot="a"))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(self.state, **change).check_repair(self.source, self.installed, self.key)

    def test_changed_pending_identity(self):
        state = replace(self.state, pending=replace(self.pending, identity="f" * 64))
        with self.assertRaises(ValueError):
            state.check_repair(self.source, self.installed, self.key)

    def test_cut_before_readback_survives_process_restart(self):
        child = os.fork()
        if child == 0:
            try:
                with patch.object(lab, "_check_readback", side_effect=lambda *a: os._exit(44)):
                    self.state.check_repair(self.source, self.installed, self.key)
            finally:
                os._exit(45)
        self.assertEqual(os.waitpid(child, 0)[1], 44 << 8)
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)

    def test_same_operation_has_one_winner(self):
        barrier = threading.Barrier(2)

        def attempt(_):
            state = replace(self.state)
            barrier.wait(timeout=5)
            try:
                state.check_repair(self.source, self.installed, self.key)
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, range(2))), 1)

    def test_failed_intent_sync_never_reaches_readback(self):
        fresh = replace(self.state)
        calls = []

        def fail_directory(fd):
            calls.append(stat.S_IFMT(os.fstat(fd).st_mode))
            if calls[-1] == stat.S_IFDIR:
                raise OSError("directory sync")

        with patch.object(os, "fsync", fail_directory), \
                patch.object(lab, "_check_readback") as observe:
            with self.assertRaises(OSError):
                self.state.check_repair(self.source, self.installed, self.key)
            observe.assert_not_called()
        self.assertEqual(calls, [stat.S_IFREG, stat.S_IFDIR])
        with self.assertRaisesRegex(ValueError, "already exists"):
            fresh.check_repair(self.source, self.installed, self.key)

    def test_empty_intent_stays_spent(self):
        (self.base / "repair-spent").touch()
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.state.check_repair(self.source, self.installed, self.key)

    def test_damaged_pending_signature(self):
        path = self.base / "pending"
        data = bytearray(path.read_bytes())
        data[0] ^= 1
        path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "signature"):
            self.state.check_repair(self.source, self.installed, self.key)
        self.assertFalse((self.base / "repair-spent").exists())

    def test_separate_copy_cannot_substitute_for_destination(self):
        other = shutil.copytree(self.source, self.base / "other")
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, other, self.key)

    def test_readback_must_pin_every_component(self):
        (self.installed / "dtb").unlink()
        (self.installed / "dtb").hardlink_to(self.source / "dtb")
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)

    def test_swap_to_source_during_readback(self):
        read = lab._read
        manifest = (self.source / "manifest").read_bytes()
        calls = 0

        def swap(*args):
            nonlocal calls
            data = read(*args)
            if data == manifest:
                calls += 1
                if calls == 2:
                    (self.installed / "image").unlink()
                    (self.installed / "image").hardlink_to(self.source / "image")
            return data
        with patch.object(lab, "_read", swap), self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual(calls, 2)

    def test_move_source_into_readback_after_verification(self):
        check = lab._check_readback

        def move(*args):
            (self.source / "root").replace(self.installed / "root")
            return check(*args)

        with patch.object(lab, "_check_readback", move), self.assertRaises((OSError, ValueError)):
            self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual(self.state.phase, "repair-spent")

    def test_interruption_even_if_later_bytes_match(self):
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.state.check_repair(self.source, None, self.key)
        self.assertEqual(self.state.phase, "repair-spent")
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)

    def test_missing_readback_spends_repair_before_io_error(self):
        (self.installed / "image").unlink()
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual(self.state.phase, "repair-spent")

    def test_torn_boot_or_corrupt_root_consumes_repair(self):
        for name in ("image", "root"):
            operation = self.base / name
            installed = shutil.copytree(self.source, operation / "slot-a")
            staged = shutil.copytree(self.update, operation / "slot-b")
            lab.stage_root(self.update, staged, self.key, self.good, 7, operation=operation)
            state = replace(self.state, operation=operation)
            (installed / name).write_bytes(b"partial")
            with self.assertRaises(ValueError):
                state.check_repair(self.source, installed, self.key)
            self.assertEqual(state.phase, "repair-spent")
            shutil.copyfile(self.source / name, installed / name)
            with self.assertRaises(ValueError):
                state.check_repair(self.source, installed, self.key)

    def test_alias_is_not_readback(self):
        with self.assertRaisesRegex(ValueError, "aliased"):
            self.state.check_repair(self.source, self.source, self.key)
        self.assertEqual(self.state.phase, "repair-spent")

    def test_other_valid_release_in_destination_is_not_readback(self):
        shutil.copytree(self.bundle("other"), self.installed, dirs_exist_ok=True)
        with self.assertRaisesRegex(ValueError, "readback mismatch"):
            self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual(self.state.phase, "repair-spent")


if __name__ == "__main__":
    unittest.main()
