"""Host controls for authenticated direction pairs and the prospective S20+ owner."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "workspace/public/src/mainline/s20plus_y2q_h0"
SCRIPTS = ROOT / "workspace/public/src/scripts/revalidation"
sys.path[:0] = [str(SRC), str(SCRIPTS)]
import direction_return_reader as reader

KEY = bytes(range(16)).hex()
BB = ROOT / "workspace/private/analysis/s20plus-y2q-fdt-d0-20261123/busybox"


def window(rows, key=KEY, epoch=None):
    anchor = reader.frames(key)["fixed_anchor"]
    if epoch:
        head = b"TLEPOCH2" + bytes.fromhex(key) + epoch + bytes(24)
        anchor = head + reader.direction.digest(head, bytes.fromhex(key))
    instance = reader.direction.digest(anchor[24:40], bytes.fromhex(key))
    slots = [bytes(40)] * 4
    for index, fields in rows:
        msg = b"TLD3" + struct.pack("<5I", *fields)
        slots[index] = msg + reader.direction.digest(msg, instance)
    return anchor + b"".join(slots)


def scan(snapshot):
    data = subprocess.check_output(["od", "-An", "-v", "-tx1"], input=snapshot)
    proc = subprocess.run(["qemu-aarch64", BB, "awk", "-v", "key="+KEY,
                           "-v", f"expected={len(snapshot)}", reader.program()],
                          input=data, capture_output=True, timeout=120)
    return proc.stdout


class DirectionTrial(unittest.TestCase):
    def test_slot_fields(self):
        before = (81,45,40,1,0x2c000)
        after = (82,45,45,1,0x2c000)
        old = window([], reader.PREVIOUS_KEY)
        current = window([(2,before),(3,after)], epoch=b"x"*16)
        out = scan(old+current+current+window([(2,(1,1,0,1,0))]))
        self.assertEqual(out,b"DIR3,960,3,1,0,5,0,001051052\n")
        facts = reader.parse(0,out.replace(b",960,", b",2097136,"),b"")
        self.assertEqual([(p["before_gpio"],p["returned_gpio"]) for p in facts["pairs"]],
                         [(0,None),(44,39),(44,44)])
        self.assertEqual(reader.parse(0,out,b"")["state"],"insufficient_bytes")
        for bad in ((81,45,44,1,0x2c000), (81,45,40,0,0x2c000), (81,45,40,1,0x28000),
                    (81,41,40,1,0x28000), (82,45,45,1,0x2c000)):
            self.assertEqual(scan(window([(2,bad)])), b"DIR3,invalid\n")
        torn = bytearray(current)
        torn[-1] ^= 1
        self.assertEqual(scan(torn), b"DIR3,240,1,0,0,1,1,051\n")
        for bad in (current[:-1], old+b"TLD3", window([], "ff"*16),window([(2,before)],reader.PREVIOUS_KEY),
                    window([(0,before)]), old[:80]+b"TLFIXED2"+bytes(152)):
            self.assertEqual(scan(bad), b"DIR3,invalid\n")

    def test_orphan_inside_window(self):
        for key in (KEY, reader.PREVIOUS_KEY):
            for offset in (81, 161, 237):
                blob = bytearray(window([], key) + bytes(16))
                blob[offset:offset+4] = b"TLD3"
                self.assertEqual(scan(blob), b"DIR3,invalid\n")
        # A real epoch can itself contain the header text.
        good = window([], epoch=b"TLD3"*4)
        self.assertNotEqual(scan(good), b"DIR3,invalid\n")

    def test_pair_summary_bounds(self):
        encoded = "".join(f"{s:03x}" for s in range(1,355))
        row = ("DIR3,2097136,177,0,0,354,0," + encoded + "\n").encode()
        self.assertEqual(len(reader.parse(0,row,b"")["pairs"]),354)
        for bad in (b"DIR3,2097136,1,0,0,2,0,001003\n",b"DIR3,2097136,1,0,0,2,0,001\n",
                    b"DIR3,2097136,1,0,0,1,0,163\n",b"DIR3,2097136,0,1,0,1,0,001\n"):
            with self.assertRaises(ValueError):
                reader.parse(0,bad,b"")

    def test_owner(self):
        code = """
import s20plus_g986n_tlmm_direction_f1 as m
m.bind()
assert m.owner.ACTIVATION == m.RUN_ROOT / 'activation.json'
assert m.owner.effect_profile()['byte_stores_max'] == 20536
assert m.stage._configure_runtime.__code__.co_filename == str(m.SCRIPT)
assert m.stage.reader.FILTER == m.FILTER and m.stage.derive is m.prior.derive
assert m.stage.capture_options('mainline-return-scan')['stdout_maximum'] == 1152
assert m.base.execute is m.acm.execute and m.base.restore is m.acm.restore
assert m.base.review is m.review and m.owner.terminal_verdict is m.verdict
assert m.pair()['candidate']['ap']['sha256'] == m.CANDIDATE
m.parent.observer().witness()
"""
        subprocess.run([sys.executable, "-B", "-c", code], cwd=SCRIPTS, check=True)

    def test_terminal_claims(self):
        import s20plus_g986n_tlmm_direction_f1 as m
        with m.stage.bound_run(Path("/fixture")), patch.object(m, "proof") as proof:
            for items, usb, expected in (([], "not_seen", "NO_PROOF_DIRECTION"),
                    ([], "pid1_exact", "OBSERVED_ACM_PID1"),
                    ([reader.pair_for(1)], "not_seen", "OBSERVED_GPIO_CTL_BEFORE"),
                    ([reader.pair_for(81)], "not_seen", "OBSERVED_GPIO_CTL_BEFORE_DIRECTION_CALLBACK_RETURN")):
                proof.return_value = dict(pairs=items, usb_pid1=usb)
                self.assertEqual(m.verdict("odin_transfer_completed","NO_PROOF",True)[0],
                                 expected+"_ORIGINAL_RETURNED")
            with self.assertRaises(m.owner.Stop):
                m.verdict("odin_transfer_completed","NO_PROOF",False)


if __name__ == "__main__":
    unittest.main()
