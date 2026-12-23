"""BV21 host-only tests, synthetic values and empty directory fixtures."""
import hmac
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/"workspace/public/src/platform/base_v2"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import build_l0 as lab
    import battery
    import key_home
    import probe
    import classify

KEY = bytes(range(32))


def packet(magic=b"BV21", **changes):
    fields = dict(boot=60500,battery=31000,soc=97,current=-6250,charging=0)
    fields.update(changes)
    row = battery.ROW.pack(*(fields.get(name,0) for name in probe.FIELDS),*([0]*49),
                           fields.get("voltage_uv",3906250),fields.get("gauge_ms",60000),
                           fields.get("detail",0x38))
    body = probe.HEADER.pack(magic,b"B"*16,1,1,0)+row
    body += hmac.digest(KEY,b"U"+body,"sha256")
    return f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body


class Battery(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules,probe=probe,classify=classify))

    def test_signed_data_and_isolated_legacy_decoder(self):
        wire=packet()
        with self.assertRaises(probe.Invalid):
            probe.decode(wire,b"U",KEY)
        with battery.observer():
            value=classify.decode(wire,b"U",KEY)[-1][0]
            self.assertEqual(value["charger_status"],"discharging")
            self.assertEqual((value["current"],value["voltage_uv"]),(-6250,3906250))
            self.assertEqual(len(value["zones"]),17)
            self.assertEqual(len(value["rss"]),16)
            self.assertEqual(probe.MAX_REPLY,192+32*336)
        self.assertEqual(probe.ROW.size,324)
        with self.assertRaises(probe.Invalid):
            classify.decode(wire,b"U",KEY)

    def test_negative_controls(self):
        for change in (dict(magic=b"SK02"),dict(detail=9),dict(detail=11),
                       dict(voltage_uv=0),dict(gauge_ms=55500),dict(gauge_ms=60501),
                       dict(battery=45000),dict(charging=2),dict(soc=101)):
            with self.subTest(change=change), self.assertRaises(probe.Invalid):
                battery.decode(packet(**change),b"U",KEY)
        with self.assertRaises(probe.Invalid):
            battery.decode(packet(),b"W",KEY)

    def test_charger_code_independent_of_current_and_soc(self):
        for detail,status in battery.NAMES.items():
            charging=1 if detail<=2 else 2 if detail<=4 else 0
            row=battery.decode(packet(detail=detail,current=0,soc=93,charging=charging),b"U",KEY)[-1][0]
            self.assertEqual(row["charger_status"],status)

    @unittest.skipUnless(shutil.which("qemu-aarch64") and shutil.which("aarch64-linux-gnu-gcc"),"ARM tools")
    def test_guest_conversion(self):
        code=r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
static const struct { int processed; int deci; } pc_cal[]={{23,310},{24,450}};
#include "battery.inc"
int main(void) {
    struct battery_reading r;
    assert(battery_decode(&r,"P2 1 60000 60001 23 24832 50000 65528 56",1,60000,60002));
    assert(r.current_ua==-6250 && r.voltage_uv==3906250 && r.soc==97);
    assert(r.detail==56 && r.charging==0 && r.battery_mc==31000);
    assert(!battery_decode(&r,"P1 1 60000 60001 23 24832 50000 40",1,60000,60002));
    assert(!battery_decode(&r,"P2 1 60000 60001 23 24832 50000 40 11",1,60000,60002));
    assert(!battery_decode(&r,"P2 1 60000 60001 24 24832 50000 40 1",1,60000,60002));
    assert(!battery_decode(&r,"P2 1 60000 60001 23 24832 0 40 1",1,60000,60002));
    assert(!battery_decode(&r,"P2 1 60000 60001 23 24832 50000 40 1",2,60000,60002));
}
"""
        lab.HOME.mkdir(mode=0o700, parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=lab.HOME) as tmp:
            d=Path(tmp)
            (d/"check.c").write_text(code)
            lab.run(["aarch64-linux-gnu-gcc","-Wall","-Werror","-static","-I",HERE,
                     "check.c","-o","check"],d/"cc.log",cwd=d)
            lab.run(["file","check"],d/"file.log",cwd=d)
            self.assertIn("ARM aarch64",(d/"file.log").read_text())
            lab.run(["qemu-aarch64","./check"],d/"run.log",cwd=d)

    def test_inert_board(self):
        old={name:(b"dummy",1) for name in ("network/ssid","network/station.conf")}
        names=("identity/server.key","hostkey","identity/client.crt","identity/server.crt")
        old.update({k:(lab.h0_identity.SENTINEL,1) for k in names})
        lab.h0_identity.scrub_board(old)
        self.assertTrue(all(v[0]==lab.h0_identity.SENTINEL for v in old.values()))
        with self.assertRaises(ValueError):
            lab.h0_identity.scrub_board(old|{"hostkey":(b"unexpected",1)})


class PcHome(unittest.TestCase):
    def test_worktree_always_refused(self):
        p=subprocess.run([sys.executable,"-I","-B",HERE/"key_home.py"],cwd=ROOT/"docs",
                         text=True,capture_output=True,timeout=5)
        self.assertNotEqual(p.returncode,0)
        self.assertIn("Git worktree",p.stderr)

    def test_regular_and_linked_worktree_markers(self):
        with self.assertRaises(ValueError):
            key_home.outside_git(ROOT/"docs")
        with patch.object(Path,"lstat",return_value=None),self.assertRaises(ValueError):
            key_home.outside_git(Path("/example/.git-child"))

    def test_role_permissions_and_links_without_secrets(self):
        lab.HOME.mkdir(mode=0o700, parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=lab.HOME) as tmp:
            d=Path(tmp)
            parent=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
            self.addCleanup(os.close,parent)
            fd=key_home.private_directory(parent,"admin",True)
            self.addCleanup(os.close,fd)
            key_home.check_role(fd)
            fixture=d/"admin/empty"
            fixture.touch(mode=0o600)
            key_home.check_role(fd)
            fixture.chmod(0o644)
            with self.assertRaises(ValueError):
                key_home.check_role(fd)
            fixture.chmod(0o600)
            (d/"admin/linked").symlink_to(fixture)
            with self.assertRaises(ValueError):
                key_home.check_role(fd)
            (d/"rescue").symlink_to(d/"admin")
            with self.assertRaises(OSError):
                key_home.private_directory(parent,"rescue",False)
            (d/"admin").chmod(0o755)
            with self.assertRaises(ValueError):
                key_home.private_directory(parent,"admin",False)


if __name__=="__main__":
    unittest.main()
