"""Offline fixtures for the L0/L1 delta and partial host evidence."""
import base64
import hashlib
import hmac
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/base_v2"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import build_l0 as lab
    import host_tail
    import l1_vm
    import probe
    import classify


class Changes(unittest.TestCase):
    def test_radio_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            wifi = Path(tmp)/"model"
            wifi.write_bytes(b"fixed")
            with patch.multiple(lab, WIFI=wifi, SHIPPED=lab.build.sha(b"original"),
                                RECHECK=lab.build.sha(b"fixed")):
                original = {lab.WIFI_MEMBER:(b"original", 88, 0, 0, 0), "other":(b"same",)}
                ram = original.copy()
                lab.replace_wifi(ram)
                self.assertEqual(ram, original | {lab.WIFI_MEMBER:(b"fixed", 88, 0, 0, 0)})
                with self.assertRaises(ValueError):
                    lab.replace_wifi(ram)
                wifi.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    lab.replace_wifi(original)

    def test_step_after_invalid_then_slew_only(self):
        lines = """L1 NTP unavailable
L1 NTP step_us=2208988440000000 utc_us=2208988800000000 boot_us=63900123
L1 NTP slew_us=1000123 utc_us=2208988861000000 boot_us=123900123
L1 NTP slew_us=1000111 utc_us=2208988921000000 boot_us=183900123
L1 NTP unavailable
"""
        self.assertEqual(l1_vm.check_time(lines)["slews_us"], [1000123,1000111])
        for old, new in [("step_us","slew_us"), ("slew_us","step_us"),
                         ("2208988800000000","123"), ("123900123","900123"),
                         ("1000123","9999999"), ("unavailable","")]:
            with self.assertRaises(ValueError):
                l1_vm.check_time(lines.replace(old,new,1))


class UsbTail(unittest.TestCase):
    key = bytes(32)

    def setUp(self):
        self.enterContext(patch.dict(sys.modules, probe=probe, classify=classify))
        self.enterContext(lab.battery.observer())

    def trace(self, corrupt=False):
        sample = dict(seq=1,boot=60100,uptime=60,battery=31000,soc=97,current=-6250,
                      available=1024,slab=512,processes=1,cpu=42000,kick_ok=1)
        row = lab.battery.ROW.pack(*(sample.get(n,0) for n in probe.FIELDS),
                                   1,123,*([0]*30),*([42000]*17),3906250,60000,0x38)
        events = []
        for i,op in enumerate("AHSU"):
            token = f"{op}/00000000/{i:032x}"
            body = probe.HEADER.pack(b"BV21", b"B"*16, int(i>0), int(i>0)*5000, 0)
            if op == "U":
                body += row
            body += hmac.digest(self.key, token.encode()+body, "sha256")
            if corrupt and op == "U":
                body = body[:-1]+bytes([body[-1]^1])
            raw = f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body
            if op == "S":
                raw = b"SSH-2.0-OpenSSH_fixture\r\n"
            t = 1 if i == 0 else 5000000004+3*i
            events.extend([dict(ns=t,start=op,token=token,due=0),
                           dict(ns=t+1,end=op,raw=base64.b64encode(raw).decode(),error=None)])
            if not i:
                events.append(dict(ns=4,epoch=3))
        return b"".join(json.dumps(e).encode()+b"\n" for e in events)

    def test_crash_prefix_kept_without_positive_verdict(self):
        prefix = self.trace()
        saved = {}
        replay = host_tail.Replay(prefix+b'{"start":', self.key, saved.__setitem__)
        with self.assertRaises(probe.Invalid):
            replay.assess(300)
        data = saved["usb-tail-00000001.json"]
        self.assertEqual(data["rows"][0]["charger_status"], "discharging")
        self.assertIsNone(data["panic_reason"])
        self.assertEqual(data["prefix_sha256"],hashlib.sha256(prefix).hexdigest())
        replay.ring.reset = True
        with self.assertRaises(ValueError):
            host_tail.snapshot(replay.ring,prefix)

    def test_corrupt_or_torn_pull_never_published(self):
        for raw in (self.trace(True),self.trace()[:-5]):
            saved = {}
            with self.assertRaises(probe.Invalid):
                host_tail.Replay(raw,self.key,saved.__setitem__).assess(300)
            self.assertFalse(saved)
