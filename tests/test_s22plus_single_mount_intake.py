"""Fixed same-boot examples for the single-mount signed report pair."""
from pathlib import Path
import os
import struct
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'workspace/public/src'))
from mainline.s22plus_root_handoff_h0 import single_mount_intake as intake


class SingleMountTests(unittest.TestCase):
    def setUp(self):
        self.key = b'k' * 32
        self.identity = b'i' * 32
        self.binding = intake.BootWitness(b'a'*32, b'b'*32, b'x'*16, 2000)
        self.witness = intake.wire.frame(b'G030WIT1', 17, self.key, self.identity, self.binding.first,
                                         self.binding.late, self.binding.boot_id, 2000, 61000, floor_ms=60000)

    def pair(self, *, identity=b'8:41\n', device=None, load=0, read=0, error=0):
        body = b'G0QDEV01' + self.witness[8:136] + struct.pack('<III', load, read, len(identity))
        body += identity.ljust(intake.wire.result_size(22)-32-len(body), b'\0')
        module = body + intake.wire.tag(self.key, self.identity, 20, body)
        proof = (0,0,0,0,0) if error else (1,os.makedev(8,41) if device is None else device,2,299,15)
        post = b'G0QP1R01' + self.witness[8:136] + intake.FORMAT.pack(70000,error,*proof)
        return module, post + intake.wire.tag(self.key, self.identity, 30, post)

    def derive(self, pair):
        return intake.derive(*pair, self.witness, self.key, self.identity, self.binding)

    def test_success_and_expected_busy(self):
        self.assertTrue(self.derive(self.pair())['installed_pid1'])
        self.assertEqual(self.derive(self.pair(error=16))['post_errno'],16)

    def test_real_module_refusal_and_impossible_error(self):
        self.assertEqual(self.derive(self.pair(identity=b'',load=19,error=19))['load_errno'],19)
        for err in (0,16):
            with self.assertRaises(ValueError):
                self.derive(self.pair(identity=b'',load=19,error=err))

    def test_other_device_malformed_identity_and_short_frame(self):
        for pair in (self.pair(device=os.makedev(8,42)), self.pair(identity=b'08:41\n'),
                     self.pair(identity=b'4096:1\n'), self.pair(identity=b'8:1048576\n')):
            with self.assertRaises(ValueError):
                self.derive(pair)
        module, post = self.pair()
        for bad in ((module[:-1],post),(module,post[:-1]),(module,post[:-1]+bytes([post[-1]^1]))):
            with self.assertRaises(ValueError):
                self.derive(bad)
