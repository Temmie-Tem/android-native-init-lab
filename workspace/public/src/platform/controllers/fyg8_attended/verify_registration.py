"""Offline integration checks for the V2 attended release. No USB, grant issuance or live backend."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path.cwd()
SRC = ROOT/"workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation")]
import s22plus_mainline_m4_v1 as releases
import s22plus_mainline_task_v1 as main
import s22plus_mainline_auto_recovery_v1 as recovery
import s22plus_native_session_v3 as native
from s22plus_native_records_v3 import read, pin, verify
from mainline.s22plus_wdt_h0 import watchdog_owner as watchdog


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.release = releases.V2_PILOT
        cls.old = ROOT/cls.release.previous_owner/"task-1"
        cls.base = ROOT/cls.release.owner
        cls.delivery = releases.delivery(ROOT, cls.release)[1]
        cls.image = releases.image_for(ROOT,cls.release)
        cls.prior = read(cls.old/"task.json")
        cls.task = dict(cls.prior, N=cls.image, runtime_scope=cls.image["runtime_sources"],
                        recovery_mode="attended")

    def test_exact(self):
        self.assertEqual(releases.release(self.image), self.release)
        self.assertEqual(main.task_seconds(self.image, main.profile), 2100)
        self.assertEqual(watchdog._lan_profile(self.delivery), 180)
        self.assertEqual(watchdog.variant_of(self.delivery), "SESSION")
        self.assertFalse(main.session_image(self.image))
        self.assertFalse(releases.is_session(self.release))
        self.assertTrue(main.needs_properties(self.task))
        self.assertTrue(main.needs_properties(self.prior))
        self.assertFalse(main.needs_properties(dict(N=dict(schema=releases.WATCHDOG_W3.schema),
                                                    recovery_mode="attended")))
        self.assertTrue(recovery.selected(dict(N=self.image,operation="mainline-ram")))
        self.assertEqual(main.profile.image_binding(self.image,artifact_bytes=True)["candidate_id"], self.release.ap)
        releases.verify_predecessor(ROOT, self.base, pin(self.old/"closed.json"), self.release)

    def test_delayed_peer(self):
        mode = watchdog._usb_observer(self.delivery)
        self.assertEqual(mode, "W3U1-32")
        meta = dict(variant="SESSION", lan_seconds=180, usb_observer=mode)
        self.assertTrue(watchdog._observes_usb(meta))
        self.assertEqual([watchdog._switch_time(meta, n) for n in (31999, 32000, 104999, 105000)],
                         [False, True, True, False])
        with self.assertRaises(ValueError):
            watchdog._usb_observer(dict(self.delivery,lan_seconds=360))

    def test_altered_wire_rejected(self):
        for key, value in (("variant","W3"), ("lan_seconds",179), ("lan_seconds",181),
                           ("lan_seconds",610), ("lan_seconds",None), ("performance","clocks"),
                           ("predecessor",{}), ("steps",14), ("authority",True)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                watchdog._lan_profile(dict(self.delivery, **{key:value}))

    def test_altered_runtime(self):
        for field in self.image["runtime_sources"]:
            delivery = copy.deepcopy(self.delivery)
            delivery["runtime_sources"][field]["sha256"] = "a"*64
            with self.subTest(field=field), self.assertRaises(ValueError):
                watchdog._lan_profile(delivery)
        with self.assertRaises(ValueError):
            watchdog._lan_profile(dict(self.delivery,ap=self.prior["N"]["ap"]))

    def test_reject_wrong_grant_class(self):
        for task in (dict(self.task,recovery_mode="automatic"), dict(self.prior,recovery_mode="attended")):
            with self.assertRaisesRegex(ValueError, "automatic recovery"):
                main.validate_task(ROOT,task)

    def test_predecessor_and_owner(self):
        for root, ref in ((self.old.parent, pin(self.old/"closed.json")),
                          (self.base, pin(self.old/"task.json"))):
            with self.assertRaises(ValueError):
                releases.verify_predecessor(ROOT,root,ref,self.release)
        with self.assertRaises(ValueError):
            releases.release(dict(self.image,schema="unknown-pilot"))
        with self.assertRaises(ValueError):
            releases.binding(ROOT,dict(self.image,ap=self.prior["N"]["ap"]))

    def test_recovery_does_not_need_candidate_files(self):
        with patch.object(releases,"delivery",side_effect=AssertionError("candidate lookup")), \
             patch.object(watchdog,"keys",side_effect=AssertionError("candidate secret lookup")):
            releases.require_recovery_image(self.image)
            with self.assertRaises(ValueError):
                releases.require_recovery_image(dict(self.image,qualification={"sha256":"b"*64}))

    def test_deadlines(self):
        # Synthetic epoch and interval, never persisted.
        with patch.object(native, "host_boot",return_value="one"), patch.object(native,"clock",return_value=3):
            grant = dict(schema=native.SCHEMA,host_boot="one",opened_ns=1,deadline_ns=2)
            with self.assertRaisesRegex(ValueError,"expired"):
                native.live_grant(grant)
            native.live_grant(grant,recovery=True)
            with self.assertRaisesRegex(ValueError,"epoch"):
                native.live_grant(dict(grant,host_boot="another"),recovery=True)

    def test_stale_and_foreign_readiness(self):
        # Archived readiness cannot qualify this new pilot.
        for source in [self.prior, self.task]:
            with self.assertRaises(ValueError):
                main.validate_readiness(source,pin(self.old/"closed.json"),pin(self.old/"task.json"),fresh=True)
        for values in (dict(debug_level="0x0000",battery_temp_decic=300),
                       dict(debug_level="0x4f4c",battery_temp_decic=451),
                       dict(debug_level="0x4f4c",battery_temp_decic=-1)):
            self.assertFalse(main.target.session_precondition(values))


if __name__ == "__main__":
    unittest.main()
