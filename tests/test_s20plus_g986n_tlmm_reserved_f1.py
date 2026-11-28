"""Controls for the reserved-line cut, historical isolation and live owner bindings."""
from pathlib import Path
import struct
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0,str(SRC))
import reserved_return_reader as reader

KEY = bytes(range(16)).hex()
BB = ROOT / "workspace/private/analysis/s20plus-y2q-fdt-d0-20261123/busybox"


def fixture(worker=0, initial=0, key=KEY):
    head = reader.frames(key)["fixed_anchor"]
    instance = reader.direction.direction.digest(head[24:40],bytes.fromhex(key))
    msg = b"TLW2" + struct.pack("<5I",1,initial,worker,0,0)
    return head + bytes(80) + msg + reader.direction.direction.digest(msg,instance) + bytes(40)


def scan(data):
    raw = subprocess.check_output(["od","-An","-v","-tx1"],input=data)
    return subprocess.run(["qemu-aarch64",BB,"awk","-v","key="+KEY,"-v",f"expected={len(data)}",
                           reader.program()],input=raw,capture_output=True,check=True).stdout


class Reserved(unittest.TestCase):
    def test_reader(self):
        end = 7 << 25
        old = fixture(key=reader.PREVIOUS_KEY)
        gp = fixture(key=reader.direction.PREVIOUS_KEY)
        out = scan(old+gp+fixture(3<<25)+fixture(end))
        result = reader.parse(0,out.replace(b",960,",b",2097136,"),b"")
        self.assertEqual((result["windows"],result["previous_windows"]),(2,2))
        self.assertEqual(result["worker"],list(reader.offline.EVENTS[-3:]))
        self.assertEqual(reader.parse(0,out,b"")["state"],"insufficient_bytes")
        for data in (fixture(1<<27),fixture(1<<26),fixture(initial=end),fixture(end,key=reader.PREVIOUS_KEY),
                     fixture(key="ff"*16),old+b"TLD3",fixture()[:-1]):
            self.assertEqual(scan(data), b"RS4,invalid\n")
        for initial,worker in ((0,1<<27),(0,1<<26),(end,0)):
            with self.assertRaises(ValueError):
                reader.parse(0,f"RS4,2097136,0,1,1,0,{initial},{worker},0,0,0,0,,\n".encode(),b"")

    def test_owner(self):
        scripts = ROOT / "workspace/public/src/scripts/revalidation"
        code = """
import s20plus_g986n_tlmm_reserved_f1 as m
m.bind()
assert m.owner.ACTIVATION == m.RUN_ROOT/'activation.json'
assert m.stage._configure_runtime.__code__.co_filename == str(m.SCRIPT)
assert m.owner.effect_profile()['byte_stores_max']==3160
assert m.owner.effect_profile()['qualified_direction_reads']==173
assert m.stage.reader.FILTER==m.FILTER and m.stage.capture_options('mainline-return-scan')['stdout_maximum']==8293
assert m.base.execute is m.acm.execute and m.base.restore is m.acm.restore
assert m.base.review is m.review and m.owner.terminal_verdict is m.verdict
assert m.pair()['candidate']['ap']['sha256']==m.CANDIDATE
m.calibrated_identity()
m.parent.observer().witness()
"""
        subprocess.run([sys.executable,"-B","-c",code],cwd=scripts,check=True)
