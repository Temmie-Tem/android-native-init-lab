"""H0 only. Exact study admission and isolation from prior inventory evidence."""
from copy import deepcopy
from unittest.mock import patch
import unittest

import test_s22plus_v2_reread as prior
from s22plus_native_records_v3 import read

m4, auto = prior.m4, prior.auto
catalog = m4.attended_registry
mount = m4.MOUNTNS["mountns-20261216-2"]


def owner():
    session = prior.owner()
    session.request["N"] = dict(schema=mount.schema, ap=dict(sha256=mount.ap),
                                qualification=dict(sha256=mount.seal))
    return session


class MountScope(unittest.TestCase):
    def test_parent_and_sources(self):
        self.assertEqual(mount.previous_owner, prior.version.owner)
        self.assertEqual(mount.previous, catalog.MOUNTNS_PARENT)
        self.assertNotEqual(mount.ap, prior.version.ap)
        self.assertNotEqual(mount.seal, prior.version.seal)
        self.assertIn(mount, m4.V2_ATTENDED)
        self.assertFalse(m4.is_session(mount))
        self.assertEqual(m4.release(owner().request["N"]), mount)
        self.assertEqual(set(m4.watchdog_sources(mount))-set(m4.watchdog_sources(prior.version)),
                         {catalog.MOUNTNS_CATALOG})
        self.assertFalse(set(m4.watchdog_sources(prior.version))-set(m4.watchdog_sources(mount)))

    def test_no_mixed_registration(self):
        mine, old = owner(), prior.owner()
        gate = auto._reread_owner
        for session, other in ((mine, old), (old, mine)):
            self.assertTrue(gate(session, "N_INTENDED"))
            self.assertFalse(gate(session, "PRE_N_DEPARTURE"))
            for field in ("ap", "qualification", "schema"):
                with self.subTest(field=field), patch.dict(session.request["N"], {field:other.request["N"][field]}):
                    self.assertFalse(gate(session, "N_INTENDED"))
            for form in (dict(session_claim=True), dict(operation_budget=True), dict(operation_budget=2),
                         dict(task=None), dict(task={"other":1}), dict(recovery_mode="automatic")):
                with self.subTest(form=form), patch.dict(session.grant, form):
                    self.assertFalse(gate(session, "N_INTENDED"))

    def test_invalid_catalog(self):
        src = catalog.ROOT/catalog.MOUNTNS_CATALOG
        old = read(catalog.ROOT/catalog.REREAD_CATALOG)
        row = read(src)
        for key, value in (("init",old["init"]), ("network_sha256","2"*64), ("transport","1"*64),
                           ("previous",old["previous"]), ("after",old["after"]), ("ap",old["ap"]),
                           ("id",old["id"]), ("authority",True), ("family","SESSION"),
                           ("seal",old["seal"]), ("target","not-fyg8"), ("init",row["ap"])):
            def changed(path):
                return dict(row, **{key:value}) if path==src else read(path)
            with self.subTest(key=key), patch.object(catalog, "read", side_effect=changed):
                with self.assertRaises(ValueError):
                    catalog.load_mountns(m4.Release, m4.REREAD)


class MountedInventory(prior.Inventory):
    """Run existing timeout, evidence and repeated-departure cases on this identity."""
    def setUp(self):
        candidate = owner()
        self.enterContext(patch.object(prior, "owner", side_effect=lambda:deepcopy(candidate)))
        super().setUp()
