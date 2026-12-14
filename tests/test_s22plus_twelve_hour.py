"""Offline-only boundary, negative and regression controls for the S22+ long fixture."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

SRC=Path(__file__).resolve().parents[1]/"workspace/public/src"
sys.path.insert(0,str(SRC))
from mainline.s22plus_soak_h0.twelve import plan, wire, evidence, replay, timing, accelerate


def sample_body():
    data=bytearray(plan.TRACE)
    p=plan.Plan("full")
    # ABI fields checked independently, including layouts after the old uint16 limit.
    plan.HEAD.pack_into(data,0,86000,0,43296000,70000,*([43209000]*4+[0]*4),
        216081,8,0,17,200,4322,15,721,0,*([4000,18000,4000,18000]*3),
        *([376]*17),*([65535]*6),8,0,p.seconds)
    for j in range(721):
        t=78000+60000*j
        plan.METER.pack_into(data,144+16*j,t,t+5,25762,245)
    for j in range(4322):
        plan.ROW.pack_into(data,11680+32*j,86000+10000*j,376,*([18000]*9),80000*j)
    return data


class Limits(unittest.TestCase):
    def test_profiles(self):
        p=plan.Plan("full")
        self.assertEqual((p.seconds,p.overlap),(43210,43200))
        self.assertEqual(p.limits(),dict(service=43349,meter=43350,owner=43360,
                                          host=43380,seal=43405,fallback=43420,reset=43425))
        self.assertEqual(p.counts()["central_max_bytes"],11324620800)
        self.assertEqual((plan.TRACE,plan.PAGES,plan.LAN_LIMIT),(149984,74,172912))
        with self.assertRaises(ValueError):
            plan.Plan("custom")

    def test_dual_budget(self):
        for grant,elapsed,lease,ok in [(45900,352,43425,True),(45900,353,43425,False),
                                       (45547,0,43425,False),(45548,0,43425,True),
                                       (45900,0,43424,False),(2100,0,99999,False)]:
            result=plan.budget(grant,elapsed,lease)
            self.assertIs(result["enough_time"],ok)
            self.assertFalse(result["authority"])
            self.assertEqual((result["normal"],result["fault"]),(44570,45547))
        for n in (-1,True,0.0):
            with self.assertRaises(ValueError):
                plan.budget(n,1,1)

    def test_gauge_window(self):
        self.assertIsNone(timing.sample(56499,0,1,0))
        self.assertEqual(timing.sample(116500,62000,2,0),(117000,500))
        self.assertEqual(timing.sample(43200000,43140000,720,0),(43200000,0))
        for args in [(65000,0,1,0),(60000,0,1,2000),(43260000,43200000,721,0)]:
            with self.assertRaises(ValueError):
                timing.sample(*args)
        with self.assertRaises(ValueError):
            timing.project([8000000000],0,1,0,15)


class Framing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=bytes(sample_body())
        cls.stream=accelerate.record(cls.data)

    def decode(self,data):
        return evidence.trace(data,plan.Plan("full"),8660,{25762:245})

    def test_boundaries(self):
        self.assertEqual(wire.u32(256),bytes.fromhex("00000100"))
        for n in (True,-1,2**32):
            with self.assertRaises(ValueError):
                wire.u32(n)
        result=wire.replay(self.stream,accelerate.CTX,8660)
        self.assertEqual(result,self.data)
        self.assertEqual(self.decode(result)["elapsed_s"],43210)

    def test_missing_extra_reordered_changed(self):
        size=wire.BLOCK+plan.PAGE
        raw=self.stream
        for bad in (raw[:-1],raw+b"X",raw[size:2*size]+raw[:size]+raw[2*size:],
                    raw[:size]+raw[:size]+raw[2*size:],raw[:-76],raw[1:]+b"Z"):
            with self.assertRaises(ValueError):
                wire.replay(bad,accelerate.CTX,8660)
        for offset in (0,8,40,44,48,50,82,90000,len(raw)-1):
            damaged=bytearray(raw)
            damaged[offset]^=1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                wire.replay(damaged,accelerate.CTX,8660)
        for context,steps in ((bytes(32),8660),(accelerate.CTX,8659),(accelerate.CTX,20)):
            with self.assertRaises(ValueError):
                wire.replay(raw,context,steps)

    def test_invalid_thermals_and_counts(self):
        cases=[(4,"I",1),(48,"I",216081%65536),(54,"H",1),(56,"H",16),
               (58,"H",750),(60,"H",62),(62,"H",255),(64,"H",11),(66,"H",1),
               (92,"H",700),(140,"H",1),(142,"H",43209),(144+16*720,"I",0),
               (144+16*720+12,"i",380),(11680+32*4321+4,"H",700),
               (11680+32*4321+24,"Q",0),(11680+32*4321+24,"Q",2**34)]
        for offset,fmt,v in cases:
            damaged=bytearray(self.data)
            struct.pack_into("<"+fmt,damaged,offset,v)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.decode(damaged)

    def test_lan_excludes_wrong_body_burst_or_hole(self):
        p=plan.Plan("check")
        boot=accelerate.FAKE_BOOT
        digest=hashlib.sha256(boot.encode()+b"\n"+b"Z"*(65536-37)).digest()
        def row(n):
            return evidence.LAN.pack(n,n+1000,n+2000,8080,digest)
        body=[row(10**9+i*250000000) for i in range(700)]
        def reduce(parts,who=boot):
            return evidence.http_summary(b"".join(parts),who,p,10**9,176*10**9)
        self.assertEqual(len(reduce(body)["windows"]),17)
        for bad in (body[:670],body[:30]+body[36:],body[:30]+body[29:],body+[b"x"]):
            with self.assertRaises(ValueError):
                reduce(bad)
        with self.assertRaises(ValueError):
            reduce(body,"another-boot")


class Terminal(unittest.TestCase):
    @staticmethod
    def trace():
        return ("BASE_SERVICE PID1=SysV HTTP=lighttpd\n"
                "BASE_CHECK stage=12 step=0 ok=1 errno=0 ms=32000 value=0 2147483649 0 0\n"
                "BASE_CHECK stage=12 step=1 ok=1 errno=0 ms=37000 value=0 1 1 0\n"
                "BASE_CHECK stage=15 step=0 ok=1 errno=0 ms=73475 value=0 0 0 0\n"
                "BASE_DISARMED release=0\nVM_RELEASE B 0 0\nBASE_SEALED disarm_received=0\n"
                "VM_GUARD intercepted ms=73845\n")

    def test_guard_order(self):
        p=plan.Plan("full")
        self.assertEqual(replay.shutdown(self.trace(),"service-stop",p,{}),73845)
        for bad in (self.trace().replace("73845","60000"),self.trace()*2,
                    self.trace().replace("B 0 0","B 1 0"),self.trace().replace("release=0","release=1"),
                    self.trace()+"BASE_WINDOW complete_ms=212000\n"):
            with self.assertRaises(ValueError):
                replay.shutdown(bad,"service-stop",p,{})

    def test_stop_needs_exact_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp).resolve()
            def store(name,**fields):
                (folder/name).write_text(json.dumps(fields))
            store("stop.json",at=33,reason="VM stop")
            for i,decision in enumerate(("CONT","CONT","STOP")):
                store(f"step-{i:08x}.json",step=i,decision=decision,at=15+10*i,context="fixture")
            r=dict(steps=3,done=False,tls="stopped",active_checks=2,disabled_verified=True)
            def validate(row=r):
                with patch.object(replay.wd,"_panel_receipt"), patch.object(replay.wd,"_panel_completed",return_value=True):
                    return replay.actions(folder,self.trace(),row,dict(at=10,context="fixture"),50,"service-stop")
            self.assertEqual(len(validate()),3)
            for name in ("done.json","session-lost.json"):
                store(name,at=49)
                with self.assertRaises(ValueError):
                    validate()
                (folder/name).unlink()
            for changed in (dict(done=True),dict(tls="completed"),dict(disabled_verified=False)):
                with self.assertRaises(ValueError):
                    validate({**r,**changed})
            store("step-00000002.json",at=35,step=2,decision="CONT",context="fixture")
            with self.assertRaises(ValueError):
                validate()
            (folder/"stop.json").unlink()
            with self.assertRaises(ValueError):
                validate()



class ActiveStop(unittest.TestCase):
    """An interrupted active workload must never masquerade as a disarmed one."""
    def setUp(self):
        self.rows=["BASE_SERVICE started","VM_GAUGE n=1 ms=78500",
                   "S12 timers switched ms=78503 limit=43420000"]
        self.rows.extend(f"BASE_CHECK stage=12 step={i} ok=1 errno=0 ms={33000+i*5000} value=0 1 0 0"
                         for i in range(161))
        self.rows.extend(["METER_PARK quiet=1 pending=0 fault=0","VM_RELEASE B 0 0",
                          "BASE_SEALED disarm_received=0","VM_GUARD intercepted ms=838001"])
        self.result=dict(case="late-stop",active_checks=161,steps=162,disabled_verified=False,
                         done=False,tls="stopped")
        self.serial="\n".join(self.rows)+"\n"

    def test_late_return(self):
        p=plan.Plan("full")
        def check(s):
            return replay.shutdown(s,"late-stop",p,self.result)
        self.assertEqual(check(self.serial),838001)
        for s in (self.serial.replace("838001","78000"),self.serial.replace("78503","78499"),
                  self.serial.replace("43420000","820000"),self.serial.replace("METER_PARK","BASE_DISARMED"),
                  self.serial.replace("B 0 0","B 0 1"),self.serial+"BASE_DISARMED release=0\n"):
            with self.assertRaises(ValueError):
                check(s)

    def test_loss_and_disarm_incompatible_with_park(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp).resolve()
            for i in range(162):
                (d/f"step-{i:08x}.json").write_text(json.dumps(dict(
                    context="vm",step=i,decision="CONT" if i<161 else "STOP",at=10+i)))
            (d/"stop.json").write_text(json.dumps(dict(reason="VM stop",at=171)))
            def check(s=self.serial,row=None):
                with patch.object(replay.wd,"_panel_receipt"),patch.object(replay.wd,"_panel_completed",return_value=True):
                    return replay.actions(d,s,row or self.result,dict(context="vm",at=1),200,"late-stop")
            self.assertEqual(len(check()),162)
            for k,v in [("steps",161),("disabled_verified",True),("done",True),("tls","completed")]:
                with self.assertRaises(ValueError):
                    check(row={**self.result,k:v})
            for filename in ("done.json","session-lost.json"):
                (d/filename).write_text("{}")
                with self.assertRaises(ValueError):
                    check()
                (d/filename).unlink()
            for bad in (self.serial.replace("fault=0","fault=1"),self.serial+"BASE_CHECK stage=15 ",
                        self.serial.replace("METER_PARK","unconfirmed")):
                with self.assertRaises(ValueError):
                    check(bad)


class Reentry(unittest.TestCase):
    def test_refused_boot_cannot_activate(self):
        from mainline.s22plus_soak_h0.twelve import reentry
        trace="W12_SWITCH_ATTEMPT n=1 err=0 reply=D guest_ms=32004\nW12_SWITCH_PERMISSION_DENIED\nVM_GUARD intercepted ms=32051\n"
        self.assertEqual(reentry.evaluate(trace,32004),32051)
        with self.assertRaises(ValueError):
            reentry.evaluate(trace,32005)
        for bad in ("BASE_CHECK stage=3 ","S12 timers switched","BASE_SERVICE ",
                    "VM_GAUGE","W12_SWITCH_PERMISSION_ACCEPTED","VM_RELEASE B 0 0",
                    "W12_SWITCH_PERMISSION_DENIED","VM_GUARD intercepted ms=32100"):
            with self.subTest(marker=bad), self.assertRaises(ValueError):
                reentry.evaluate(trace+bad+"\n",32004)
        with self.assertRaises(ValueError):
            reentry.evaluate(trace.replace("32051","120000"),32004)

    def test_reply_guard_never_forwards_an_allow(self):
        from mainline.s22plus_soak_h0.twelve import reentry
        from mainline.s22plus_root_handoff_h0 import apt_wire
        from unittest.mock import Mock
        sock=Mock()
        with patch.object(apt_wire,"reply",return_value=b"deny"):
            gate=reentry.DenyOnly(sock,b"fixture",b"mock")
        with self.assertRaises(ValueError):
            gate.sendto(b"allow",None)
        sock.sendto.assert_not_called()
        sock.sendto.return_value=4
        self.assertEqual(gate.sendto(b"deny",None),4)
        with self.assertRaises(ValueError):
            gate.sendto(b"deny",None)
        sock.sendto.assert_called_once()


if __name__=="__main__":
    unittest.main()
