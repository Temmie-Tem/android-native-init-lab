"""Original research host only. No client, grant or device action."""
import sys
import unittest
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import verify as study
import verify_registration as pilot
from s22plus_mainline_m4_v1 import V2_PILOT, V2_LOSS, binding, image_for, delivery, session_release
from mainline.s22plus_wdt_h0 import watchdog_owner as watchdog


class Loss(pilot.Pilot):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.release=V2_LOSS
        cls.old=study.PREV
        cls.base=study.ROOT/V2_LOSS.owner
        cls.delivery=delivery(study.ROOT,V2_LOSS)[1]
        cls.image=image_for(study.ROOT,V2_LOSS)
        cls.task=dict(cls.prior,N=cls.image,runtime_scope=cls.image["runtime_sources"],recovery_mode="attended")

    def test_never_a_session_release(self):
        for version in (V2_PILOT,V2_LOSS):
            image=image_for(study.ROOT,version)
            with self.assertRaisesRegex(ValueError,"cannot be an automatic release"):
                session_release(image)

    def test_pilot_cannot_substitute(self):
        former=image_for(study.ROOT,V2_PILOT)
        with self.assertRaises(ValueError):
            binding(study.ROOT,dict(former,schema=V2_LOSS.schema))
        with self.assertRaises(ValueError):
            watchdog._lan_profile(dict(self.delivery,ap=former["ap"]))

    def test_omission_or_timeout_required(self):
        text=(study.B/"normal/serial.log").read_text(errors="replace")
        self.assertGreaterEqual(study.trace(text,True)["poll_ms"],1000)
        for marker in ("LOSS_COMMITTED", "BASE_SEALED", "LOSS_TIMEOUT", "VM_GUARD intercepted",
                       "BASE_DISARMED", "VM_RELEASE B", "meters=4", "checks=180"):
            with self.subTest(marker=marker),self.assertRaises(ValueError):
                study.trace(text.replace(marker,"other"),True)
        with self.assertRaises(ValueError):
            study.trace(text+text,True)
        with self.assertRaises(ValueError):
            study.trace(text,False)

    def test_false_timeout(self):
        import re
        text=(study.B/"normal/serial.log").read_text(errors="replace")
        match=re.search(r"LOSS_TIMEOUT before=(\d+) after=(\d+)",text)
        for delta in (-1,0,999,1500):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                study.trace(text.replace(match[0],f"LOSS_TIMEOUT before={match[1]} after={int(match[1])+delta}"),True)

    def test_final_cpu_gate(self):
        import base64
        import subprocess
        import tempfile
        src=(study.B/"board/owner.c").read_text()
        fragment=src[src.index("struct long_sample {"):src.index("static const unsigned domains[3]")]
        gate=(HERE/"complete.inc").read_text()
        self.assertIn(gate,src)
        driver=r"""
#include <assert.h>
#include <stdio.h>
int main(void){
 struct cpu_trace v;
 assert(fread(&v,sizeof v,1,stdin)==1);
 assert(loss_complete(&v));
 #define BAD(k,a) do {struct cpu_trace u=v; u.k=a;assert(!loss_complete(&u));} while(0)
 BAD(error,89); BAD(stop_ms,v.end); BAD(busy_ms[3],0); BAD(scans,930); BAD(count,18);
 BAD(rows[18].ms,v.end-1); BAD(rows[18].peak,700); BAD(rows[18].chunks,v.rows[17].chunks);
 BAD(end,v.begin+178000); BAD(longest_gap,750); BAD(workers,7); BAD(peak[4],700);
}
"""
        pilot_dir=study.PREV/"operation-0001/io-mainline-evidence/watchdog"
        cases=(pilot_dir,study.OUT/"control/build/normal",study.B/"normal")
        with tempfile.TemporaryDirectory() as tmp:
            binary=Path(tmp)/"gate"
            subprocess.run(["cc","-O2","-std=c11","-Wall","-Werror","-x","c","-o",binary,"-"],
                           input=("#include <stdint.h>\n"+fragment+gate+driver).encode(),check=True,timeout=30)
            for folder in cases:
                with self.subTest(folder=folder):
                    raw=bytes.fromhex(study.read(folder/"idle.json")["raw"])
                    data=base64.b64decode(raw[8:-1],validate=True)
                    self.assertEqual(len(data),2052)
                    subprocess.run([binary],input=data,check=True,timeout=3)

    def test_control_not_loss(self):
        text=(study.OUT/"control/build/normal/serial.log").read_text(errors="replace")
        study.trace(text,False)
        with self.assertRaises(ValueError):
            study.trace(text,True)


if __name__=="__main__":
    unittest.main()
