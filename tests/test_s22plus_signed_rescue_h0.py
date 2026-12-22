"""Tiny synthetic files and in-memory, per-test Ed25519 keys only."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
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
        self.staged = shutil.copytree(self.update, self.base / "staged")
        self.pending = lab.stage_root(self.update, self.staged, self.key, self.good, 7)
        self.state = lab.Rescue(self.pending, self.good, 8, 2, "rescue-pending")
        self.installed = shutil.copytree(self.source, self.base / "readback")

    def sign(self, folder, raw):
        (folder / "manifest").write_bytes(raw)
        (folder / "signature").write_bytes(self.signer.sign(raw))

    def bundle(self, label, role="BOOT", slot="a", generation=7, rollback=None, **changes):
        folder = self.base / label
        folder.mkdir()
        files = {}
        names = ["image", "kernel", "dtb", "modules", "initramfs"]
        names += ["root"] if role == "BOOT" else ["abl_dtb", "recovery_dtbo"]
        for name in names:
            data = f"synthetic {label} {name}".encode()
            (folder / name).write_bytes(data)
            files[name] = [len(data), sha256(data).hexdigest()]
        doc = dict(format="FYG8-rescue-h0-v1", state_schema=1, target="SM-S906N/g0q/S906NKSS7FYG8",
                   role=role, slot=slot, generation=generation, rollback=rollback, files=files)
        self.sign(folder, json.dumps(doc | changes, sort_keys=True, separators=(",", ":")).encode())
        return folder

    def test_independent_rescue_and_immutable_image(self):
        folder = self.bundle("rescue", role="RECOVERY", slot="ram")
        _, image = lab.verify(folder, self.key, "RECOVERY", "ram")
        (folder / "image").write_bytes(b"changed")
        self.assertEqual(image, b"synthetic rescue image")
        with self.assertRaises(ValueError):
            lab.verify(folder, self.key, "RECOVERY", "ram")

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
            staged = shutil.copytree(source, self.base / f"staged-{i}")
            with self.subTest(change=change), self.assertRaises(ValueError):
                lab.stage_root(source, staged, self.key, self.good, 7)

    def test_interrupted_root_update_cannot_publish_pending_pair(self):
        (self.staged / "root").write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            lab.stage_root(self.update, self.staged, self.key, self.good, 7)
        good, _ = lab.verify(self.source, self.key, "BOOT", "a")
        self.assertEqual(good, self.good)

    def test_exact_rollback_preserves_floor_and_spends_repair(self):
        self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual((self.state.phase, self.state.attempts, self.state.floor), ("pair-verified", 2, 8))
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)
        with self.assertRaises(ValueError):
            lab.stage_root(self.update, self.staged, self.key, self.good, self.state.floor)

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

    def test_interruption_even_if_later_bytes_match(self):
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.state.check_repair(self.source, None, self.key)
        self.assertEqual(self.state.phase, "repair-spent")
        with self.assertRaises(ValueError):
            self.state.check_repair(self.source, self.installed, self.key)

    def test_missing_readback_spends_repair_before_io_error(self):
        (self.installed / "image").unlink()
        with self.assertRaises(FileNotFoundError):
            self.state.check_repair(self.source, self.installed, self.key)
        self.assertEqual(self.state.phase, "repair-spent")

    def test_torn_boot_or_corrupt_root_consumes_repair(self):
        for name in ("image", "root"):
            state = replace(self.state)
            (self.installed / name).write_bytes(b"partial")
            with self.assertRaises(ValueError):
                state.check_repair(self.source, self.installed, self.key)
            self.assertEqual(state.phase, "repair-spent")
            shutil.copyfile(self.source / name, self.installed / name)
            with self.assertRaises(ValueError):
                state.check_repair(self.source, self.installed, self.key)

    def test_alias_or_another_valid_release_is_not_readback(self):
        for folder in (self.source, self.bundle("other")):
            state = replace(self.state)
            with self.assertRaises(ValueError):
                state.check_repair(self.source, folder, self.key)
            self.assertEqual(state.phase, "repair-spent")


if __name__ == "__main__":
    unittest.main()
