from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"workspace/public/src/scripts/revalidation"))
import s20plus_g986n_route_incident_boot_d0 as probe


class IncidentCompare(unittest.TestCase):
    def simulate(self, raw=b"BOOT_MATCH\n", bad_boot=False, different_end=False):
        boot="a1234567-1234-5678-abcd-0123456789ab"
        serial="fixture"; port="usb:fixture"
        historical={"health":{key:probe.io.sha(value.encode()) for key,value in
                              zip(("serial_sha256","topology_sha256","boot_id_sha256"),
                                  (serial,port,"other" if bad_boot else boot))}}
        ticket=dict(subject="subject",issued=int(time.time()),expires=int(time.time())+900,nonce="fixture")
        target=dict(serial=serial,metadata=set())
        values=[{"boot_id":boot},{"boot_id":"changed" if different_end else boot}]
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as ctx:
            def mock(obj,name,**kw):
                return ctx.enter_context(patch.object(obj,name,**kw))
            root=Path(tmp); mock(probe,"STORE",new=root)
            mock(probe.io,"checked",return_value=json.dumps(historical).encode())
            mock(probe,"admit",return_value="subject")
            h=probe.health
            mock(h.base,"tool_receipt",return_value={});mock(h,"_validate_adb_receipt",return_value={"path":"fixture-adb"})
            mock(h.base,"bounded_command",return_value=(0,b"",b""));mock(h,"_decode_inventory",return_value="")
            mock(h,"parse_inventory",return_value=(target,));mock(h,"select_exact_target",return_value=target)
            mock(h,"_validate_devpath_binding");mock(h,"_validate_snapshot_binding")
            mock(h,"_parse_devpath",return_value=port);mock(h,"parse_public_snapshot",side_effect=values)
            mock(h.base,"sanitized_inventory",return_value="fixed")
            def call(args,timeout,cap):
                self.assertTrue((root/"read-intent.json").is_file())
                self.assertEqual(args[1:6],["-s",serial,"shell","su","-c"])
                self.assertEqual((timeout,cap),(30,256))
                self.assertIn(boot,args[-1])
                return "completed",0,raw,b""
            dispatch=mock(probe.io,"root_capture",side_effect=call)
            if bad_boot or different_end or raw not in (b"BOOT_MATCH\n",b"BOOT_DIFFERENT\n"):
                with self.assertRaises(ValueError):
                    probe.collect(ticket)
                self.assertEqual(dispatch.call_count,0 if bad_boot else 1)
                self.assertEqual((root/"capture.json").exists(),not bad_boot)
            else:
                result=probe.collect(ticket)
                self.assertEqual(result["current_boot_match"],raw==b"BOOT_MATCH\n")
                self.assertFalse(result["historical_transfer_proved"] or result["guard_released"])
                with self.assertRaises(FileExistsError):
                    probe.publish("read-intent.json",ticket)
                self.assertEqual(dispatch.call_count,1)

    def test_match(self):
        self.simulate()

    def test_mismatch(self):
        self.simulate(b"BOOT_DIFFERENT\n")

    def test_wrong_boot(self):
        self.simulate(bad_boot=True)

    def test_post_boot_change(self):
        self.simulate(different_end=True)

    def test_malformed(self):
        self.simulate(b"BOOT_MATCH\nother")

    def test_expiry_and_fixed_command(self):
        with self.assertRaises(ValueError):
            probe.fresh({"issued":1,"expires":901})
        s=probe.template()
        self.assertEqual(s.count("sha256sum <&3"),1)
        self.assertEqual(s.count(probe.io.ZERO_BOOT),1)
        self.assertIn("exec 3<",s)
        self.assertIn('test -b /proc/self/fd/3\ntest ',s)
