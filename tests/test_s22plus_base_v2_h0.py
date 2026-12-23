"""Host-only checks for the inactive FYG8 base integration."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/"workspace/public/src/platform/base_v2"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import build_l0 as lab
    import panel_refusal


class Integration(unittest.TestCase):
    def test_only_rekey_and_init_may_differ_before_overlay(self):
        old = {k:(b"a",0o100400,0,0,0) for k in ("init","hostkey","driver.ko",*lab.sk.MEMBERS)}
        new = {k:(b"b",*v[1:]) if k!="driver.ko" else v for k,v in old.items()}
        lab.check_delta(new, old)
        for change in ({"hostkey":old["hostkey"]}, {"driver.ko":new["init"]},
                       {"extra":old["init"]}, {"init":(b"b",0,0,0,0)}):
            with self.assertRaises(ValueError):
                lab.check_delta(new | change, old)

    def test_overlay_refuses_both_kinds_of_existing_payload(self):
        for key in (lab.build.PANEL_MODULE,"model-panel-result"):
            for virtual in (True,False):
                with self.assertRaises(ValueError):
                    lab.overlay({key:None}, virtual)

    def test_stop_requires_armed_unpromoted_return(self):
        valid = b"SESSION_PANEL bytes=1328\nSOAK return active=0 armed=1 rows=0 ms=61000"
        panel_refusal.verify_stop(valid)
        for bad in (b"", valid*2, valid+b"disarm=0", valid+b"SOAK long 60000",
                    valid.replace(b"armed=1",b"armed=0"), valid.replace(b"rows=0",b"rows=1")):
            with self.assertRaises(ValueError):
                panel_refusal.verify_stop(bad)

    @unittest.skipUnless(shutil.which("aarch64-linux-gnu-gcc") and shutil.which("qemu-aarch64"),
                         "requires retained ARM64 tools")
    def test_real_panel_gate_arm64(self):
        source = r'''
#define BACKUP_VM
#include <assert.h>
#include <stdio.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/socket.h>
#include <string.h>
#include <unistd.h>
#include "panel_gate.inc"
int main(void) {
    unsigned char buf[1538]={0};
    char *p=(char *)buf+2;
    p+=sprintf(p,"PANELOFF3 DONE 14 0 4 4");
    for (int i=0;i<143;i++) p+=sprintf(p," 00000000");
    p+=sprintf(p," 00100008\n");
    int n=p-(char *)buf;
    buf[0]=(n-2)>>8; buf[1]=(n-2)&255;
    assert(panel_done(buf,n));
    assert(!panel_done(buf,-1) && !panel_done(buf,n+1) && !panel_done(buf,n-1));
    buf[n-2]='0'; assert(!panel_done(buf,n)); buf[n-2]='8';
    buf[1]++; assert(!panel_done(buf,n)); buf[1]--;
    buf[30]='!'; assert(!panel_done(buf,n)); buf[30]='0';
    memcpy(buf+12,"SKIP",4); assert(!panel_done(buf,n));
}
'''
        lab.HOME.mkdir(parents=True,exist_ok=True,mode=0o700)
        with tempfile.TemporaryDirectory(dir=lab.HOME) as tmp:
            d = Path(tmp)
            (d/"model.c").write_text(source)
            lab.run(["aarch64-linux-gnu-gcc","-static","-Wall","-Werror","-Wno-unused-function",
                     "-I",HERE,"-I",lab.build.HERE,"model.c","-o","check"], d/"compile.log",cwd=d)
            lab.run(["file","check"],d/"file.log",cwd=d)
            self.assertIn("ARM aarch64",(d/"file.log").read_text())
            lab.run(["qemu-aarch64","./check"],d/"run.log",cwd=d)

    @unittest.skipUnless((lab.PRIVATE/"outputs/s22plus-mainline-loader-h0-20261028-1/python-deps").is_dir(),
                         "requires retained loader dependencies")
    def test_evidence_order_and_board_vm_separation(self):
        with patch.object(sys,"path",[str(HERE),*sys.path]), patch.dict(sys.modules):
            import verify_l0 as check
            sequence = (b"SESSION_PANEL bytes=1320\nBASE_V2 panel DONE 4/4\nSOAK long 60000\n"
                        b"SOAK stopped reason=0 disarm=0\nSOAK return active=1 armed=0 rows=11 ms=369000")
            check.panel_order(sequence)
            for bad in (sequence*2, sequence.replace(b"rows=11",b"rows=10"), b"SOAK long "+sequence):
                with self.assertRaises(ValueError):
                    check.panel_order(bad)
            with patch.object(check.carrier,"read",return_value={"vm":True}):
                with self.assertRaisesRegex(ValueError,"board profile"):
                    check.carrier.inputs(Path("unused"))


if __name__=="__main__":
    unittest.main()
