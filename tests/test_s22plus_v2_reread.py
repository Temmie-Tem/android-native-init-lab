"""Offline unit tests for the one attended inventory comparison. No live USB."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import tempfile
import unittest

import s22plus_mainline_auto_recovery_v1 as auto
import s22plus_mainline_access_v1 as access
import s22plus_early_station_v1 as station
import s22plus_mainline_m4_v1 as m4
from s22plus_native_records_v3 import clock, read, verify
from test_s22plus_odin_transition_core import SequenceRunner, FakeClock
from test_s22plus_odin_usbfs_identity import node, USB_008

core = auto.transition
usb = core.usbfs_identity
version = m4.REREAD["reread-20261216-1"]


def owner():
    task = dict(sha256="a"*64)
    image = dict(schema=version.schema, ap=dict(sha256=version.ap), qualification=dict(sha256=version.seal))
    return SimpleNamespace(request=dict(operation="mainline-ram", N=image, task=task),
                           grant=dict(operation_budget=1, recovery_mode="attended", task=task))


class Scope(unittest.TestCase):
    def test_release(self):
        prior=m4.READYFD["readyfd-20261216-1"]
        self.assertEqual((version.previous_owner,version.scope),(prior.owner,prior.scope))
        self.assertNotEqual(version.ap,prior.ap)
        self.assertFalse(m4.is_session(version))
        self.assertIn(version,m4.V2_ATTENDED)
        self.assertIn(m4.attended_registry.REREAD_CATALOG,m4.watchdog_sources(version))
        self.assertNotIn(m4.attended_registry.REREAD_CATALOG,m4.watchdog_sources(prior))
        self.assertEqual(m4.release(owner().request["N"]),version)

    def test_host_clock(self):
        self.assertIs(auto.clock,clock)
        self.assertIs(station.clock,clock)
        self.assertIs(access.clock,clock)

    def test_different_authority_or_identity(self):
        gate=auto._reread_owner
        s=owner()
        self.assertTrue(gate(s,"N_INTENDED"))
        self.assertFalse(gate(s,"PRE_N_DEPARTURE"))
        for k,v in (("operation_budget",0),("operation_budget",True),("operation_budget",2),
                    ("recovery_mode","automatic"),("task",{}),("session_claim",{"other":1})):
            with self.subTest(k=k), patch.dict(s.grant,{k:v}):
                self.assertFalse(gate(s,"N_INTENDED"))
        for k,v in (("schema",auto.profile.STATION_SCHEMA),("schema",m4.SESSION_SCHEMA),
                    ("schema",m4.READYFD["readyfd-20261216-1"].schema),
                    ("ap",dict(sha256="0"*64)),("qualification",dict(sha256="0"*64))):
            with self.subTest(k=k), patch.dict(s.request["N"],{k:v}):
                self.assertFalse(gate(s,"N_INTENDED"))
        with patch.dict(s.request,operation="other"):
            self.assertFalse(gate(s,"N_INTENDED"))

    def test_invalid_catalog(self):
        cat=m4.attended_registry
        source=cat.ROOT/cat.REREAD_CATALOG
        prior=read(cat.ROOT/cat.READYFD_CATALOG)
        for k,v in (("init","0"*64),("transport","1"*64),("network_sha256","2"*64),
                    ("previous",prior["previous"]),("after",prior["after"]),("id",prior["id"]),
                    ("family","SESSION"),("seal",prior["seal"]),("ap",prior["ap"]),("authority",True)):
            def wrong(p):
                return dict(read(p),**{k:v}) if p==source else read(p)
            with self.subTest(k=k), patch.object(cat,"read",side_effect=wrong):
                with self.assertRaises(ValueError):
                    cat.load_reread(m4.Release,m4.READYFD)

    def test_no_missing_path_or_legacy_owner(self):
        session=owner()
        for cause in (None, OSError(), usb.UsbfsEndpointDeparture(USB_008)):
            failure=core.OdinMeasuredEvidenceFailure("usbfs-endpoint-departed","UsbfsEndpointDeparture")
            failure.__cause__=cause
            self.assertFalse(auto._matched_departure(session,None,None,0,failure,None))
        self.assertFalse(auto._matched_departure(session,None,None,1,failure,None))


class Inventory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.dir=self.root/"endpoints"
        self.marker=self.dir/"station-departure-reobserved.json"
        self.timer=FakeClock()
        self.runner=SequenceRunner([USB_008])
        self.attempts=0

    def inventory(self):
        self.attempts+=1
        if self.attempts==1:
            raise usb.UsbfsEndpointDeparture(USB_008,inventory_paths=(USB_008,))
        return {USB_008:node(usb)}

    def wait(self,check,limit=5):
        policy=auto._initial_policy(owner(),{"phase":"N_INTENDED"},None,self.root)
        with patch.object(auto,"_matched_departure",side_effect=check) as self.check, \
             core.transaction_session(self.dir) as lease:
            return core.wait_for_single_live_endpoint(Path("fixture-only"),self.dir,timeout_sec=limit,
                lease=lease,runner=self.runner,monotonic=self.timer.monotonic,sleep=self.timer.sleep,
                endpoint_observer_factory=lambda:usb.MeasuredUsbfsIdentityObserver(inventory_reader=self.inventory),
                allow_empty_census_departure=True,**policy)

    def test_callback_error_preserves_measured_stop(self):
        with self.assertRaises(core.OdinMeasuredEvidenceFailure) as ex:
            self.wait(OSError("no evidence storage"))
        self.assertEqual(ex.exception.observation_stage,core.INITIAL_INVENTORY_OBSERVATION_STAGE)
        self.assertFalse(self.marker.exists())
        self.assertEqual((self.runner.index,self.attempts),(0,1))

    def test_no_truthy_substitute(self):
        with self.assertRaises(core.OdinMeasuredEvidenceFailure):
            self.wait(lambda *_:1)
        self.assertFalse(self.marker.exists())

    def test_marker_write_failure_stops_before_next_read(self):
        write=core._create_sealed_receipt
        def fail_marker(path,value):
            if path==self.marker:
                raise OSError("cannot seal")
            return write(path,value)
        with patch.object(core,"_create_sealed_receipt",side_effect=fail_marker):
            with self.assertRaises(OSError):
                self.wait(lambda *_:True)
        self.assertFalse(self.marker.exists())
        self.assertEqual((self.runner.index,self.attempts),(0,1))

    def test_callback_takes_remaining_time(self):
        def slow(*_):
            self.timer.sleep(5)
            return True
        result=self.wait(slow)
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.ticket)
        self.assertEqual((self.runner.index,self.attempts),(0,1))

    def test_below_census_floor(self):
        result=self.wait(lambda *_:True,limit=.099)
        self.assertTrue(result.timed_out)
        self.assertEqual((self.runner.index,self.attempts),(0,0))
        self.assertFalse(self.marker.exists())

    def test_arrival_before_departure(self):
        real=core._snapshot_and_record
        def arrival(*args,**kw):
            if not getattr(self,"seen",False):
                self.seen=True
                raise core.OdinEndpointArrivalRace("first poll lost")
            return real(*args,**kw)
        with patch.object(core,"_snapshot_and_record",side_effect=arrival):
            with self.assertRaises(core.OdinMeasuredEvidenceFailure):
                self.wait(lambda *_:True)
        self.assertFalse(self.marker.exists())
        self.check.assert_not_called()

    def test_second_departure_cannot_spend_again(self):
        def gone():
            raise usb.UsbfsEndpointDeparture(USB_008,inventory_paths=(USB_008,))
        self.inventory=gone
        with self.assertRaises(core.OdinMeasuredEvidenceFailure):
            self.wait(lambda *_:True)
        self.check.assert_called_once()
        self.assertEqual(self.runner.index,0)
        self.assertEqual(read(verify(read(self.marker)))["ordinal"],0)
        self.assertEqual(len(list((self.dir/"diagnostics").glob("*.json"))),2)

    def test_generation_gate_and_reused_sequence(self):
        # The legacy helper also imports a top-level verify module.
        with patch.dict(sys.modules), patch.object(sys,"path",list(sys.path)):
            from test_s22plus_automatic_recovery import measured_ticket
        sample=node(usb)
        old=auto.ticket_generation(measured_ticket(self.root,"old",sample.birth_time_ns))
        result=self.wait(lambda *_:True)
        self.assertEqual(result.ticket.snapshot_sequence,0)
        self.assertFalse(auto.after_original_generation(old,result.ticket))
        self.assertTrue(auto.after_original_generation(old,measured_ticket(self.root,"new",sample.birth_time_ns+1)))
        self.assertEqual(self.runner.index,1)

    def test_birth_capture_names_do_not_collide(self):
        self.dir.mkdir()
        for ordinal in range(3):
            label=usb._next_birth_capture_name(self.dir,USB_008)
            self.assertTrue(label.endswith(f"-{ordinal:04d}"))
            with (self.dir/(label+".capture.json")).open("xb") as fp:
                fp.write(b"fixture")
        self.assertEqual(len(list(self.dir.iterdir())),3)
