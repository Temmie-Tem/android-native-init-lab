"""One-way list takeover, observed HCE disable and sticky no-return outcomes."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import verify_ufs_nop_owned_h0 as owned

CASES = {
    "good": ("nop-stopped", 1, 6, 1),
    "timeout": ("timeout-hce-off", 1, 7, 1), "late-clear": ("timeout-hce-off", 1, 7, 1),
    "last-tick": ("timeout-hce-off", 1, 7, 1),
    "stuck": ("hold", 1, 7, 0), "stuck-sendback": ("hold", 1, 7, 0),
    "deadline-hce": ("hold", 1, 7, 0), "lost-mmio": ("hold", 1, 7, 0),
    "mmio-all-zero": ("hold", 1, 7, 0), "timeout-run-stuck": ("hold", 1, 6, 0),
    "invalid-hce": ("hold", 1, 7, 0), "foreign-dbr": ("hold", 1, 5, 0),
    "link-change": ("hold", 1, 5, 0), "ocs": ("hold", 1, 5, 0),
    "tag": ("hold", 1, 5, 0), "stale": ("hold", 1, 5, 0),
    "initial-stop-stuck": ("hold", 0, 1, 0), "candidate-stop-stuck": ("hold", 1, 6, 0),
    "base-stuck": ("hold", 0, 3, 0),
    **{case: ("guard", 0, 0, 0) for case in ("busy", "task", "alias", "wrong-version")},
}


def faults(path, compiler, emulator=()):
    (path/"linux").mkdir(exist_ok=True)
    for header in ("dma-mapping.h", "unaligned.h"):
        (path/"linux"/header).touch()
    binary = path/"owned-faults"
    subprocess.run([compiler, "-std=gnu11", "-O2", "-static", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-function", "-I", path, "-I", SRC/"ufs-link",
                    Path(__file__).with_name("s20plus_ufs_nop_owned_faults.c"), "-o", binary], check=True)
    for case, expected in CASES.items():
        subprocess.run([*emulator, binary, case, *map(str, expected)], check=True)


class OwnedOnly(unittest.TestCase):
    def test_controller(self):
        with tempfile.TemporaryDirectory() as tmp:
            faults(Path(tmp), "cc")

    def test_checked_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            inc = Path(tmp)
            for name in ("linux/of_address.h","linux/regmap.h","linux/reset.h",
                         "dt-bindings/clock/qcom,gcc-sm8250.h","linux/dma-mapping.h","linux/unaligned.h"):
                header = inc/name
                header.parent.mkdir(parents=True,exist_ok=True)
                header.touch()
            flags=["cc","-std=gnu11","-O2","-Wall","-Wextra","-Werror","-Wno-unused-function",
                   "-I",inc,"-I",SRC/"ufs-link","-DY2Q_CHECKED_RESET"]
            binary=inc/"reset"
            subprocess.run([*flags,Path(__file__).with_name("s20plus_ufs_checked_reset.c"),"-o",binary],check=True)
            for state in ("not-stuck","wrong-line","wrong-gcc","no-reset","already-set","read-fail",
                          "domain-lost","version-lost","run-lost","foreign","stuck","write-lost",
                          "assert-error","unreadable"):
                subprocess.run([binary,state],check=True,stdout=subprocess.DEVNULL)
            subprocess.run([*flags,Path(__file__).with_name("s20plus_ufs_nop_owned_faults.c"),"-o",binary],check=True)
            for case, expected in CASES.items():
                subprocess.run([binary,case,*map(str,expected)],check=True,stdout=subprocess.DEVNULL)

    def test_wire(self):
        serial = "y2q-" + "a"*32
        nonce, req = owned.request(serial)
        prefix = req.replace(b"Y2Q7 L", b"Y2Q7 R")[:-1] + b" "
        for payload in owned.VALID:
            frame = prefix + payload + b"\n"
            self.assertEqual(owned.response(frame, serial, nonce)["state"], payload.split()[0].decode())
            for bad in (frame+frame, frame[:-1], frame.replace(nonce, b"x"*32), frame.replace(b"a"*32, b"b"*32)):
                with self.assertRaises(ValueError):
                    owned.response(bad, serial, nonce)
        for payload in (b"timeout-hce-off 0", b"nop-stopped 0", b"nop-restored 1", b"hold 2"):
            with self.assertRaises(ValueError):
                owned.response(prefix + payload + b"\n", serial, nonce)
