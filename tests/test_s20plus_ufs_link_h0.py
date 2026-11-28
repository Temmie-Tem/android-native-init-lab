"""Exercise the SM8250 dispatch path and strict host decoder without devices."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SRC = HERE.parent/"workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0,str(SRC))
import ufs_link_wire as wire


class LinkTrial(unittest.TestCase):
    def test_target_sequence(self):
        serial = "y2q-"+"c"*32
        nonce, query = wire.request(serial)
        self.assertEqual(len(query),74)
        prefix = b"\nY2Q7 R "+wire.build_id(serial)+b" "+nonce+b" "
        cases = {"pm":"power","rail":"power","domain":"power","map":"resource",
                 "delayed-uic":"linked-with-uic-error", "uic-timeout":"timeout","uic-result":"result"}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            kernel=(SRC/"ufs-link/kernel.h").read_text()
            begin=kernel.index("static void y2q_warm_link(")
            end=kernel.index("static void y2q_board_attempt(",begin)
            (out/"warm.inc").write_text(kernel[begin:end])
            subprocess.run(["cc","-Wall","-Wextra","-Werror","-I",SRC/"ufs-link","-I",out,
                            HERE/"s20plus_ufs_link_fixture.c","-o",out/"trial"],check=True)
            for case in ["linked","resource","pm","domain","rail","clocks","map","version","hce-off",
                         "busy","present","hcs-error","not-ready","stale","error","timeout",
                         "result","hcs-after","no-device","linked-with-uic-error","delayed-uic","uic-timeout","uic-result"]:
                with self.subTest(case=case):
                    line=subprocess.check_output([out/"trial",case])
                    report=wire.response(prefix+line,serial,nonce)
                    self.assertEqual(report["state"],cases.get(case,case))
                    self.assertEqual(report["sent"],int(case in
                        ("linked","error","timeout","result","hcs-after","no-device",
                         "linked-with-uic-error","delayed-uic","uic-timeout","uic-result")))
                    if case in ("linked-with-uic-error","delayed-uic","uic-result"):
                        self.assertEqual(report["interrupt"],0x404)
        good=prefix+b"linked 1 00000008 00000400 00 0000000f\n"
        for bad in (good[:-1],good+good,good.replace(nonce,b"z"*32),
                    good.replace(b"00000008",b"00000009"),good.replace(b"00000400",b"00000000"),good.replace(b"00000400",b"00000404"),
                    good.replace(b"00 0000000f",b"05 0000000f"),good.replace(b"0000000f",b"ffffffff"),
                    good.replace(b"linked 1",b"linked 0"),good.replace(wire.build_id(serial),b"0"*32)):
            with self.assertRaises(ValueError):
                wire.response(bad,serial,nonce)


if __name__=="__main__":
    unittest.main()
