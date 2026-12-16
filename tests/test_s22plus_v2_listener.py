"""Offline checks for the exact passive listener and the inherited census rule."""
from copy import deepcopy
from itertools import permutations
import unittest
from unittest.mock import patch

import test_s22plus_v2_reread as first
import test_s22plus_v2_mountns as previous
from s22plus_native_records_v3 import read

auto, m4 = first.auto, first.m4
registry = m4.attended_registry
version = m4.LISTENER["listener-20261216-1"]


def owner():
    candidate = first.owner()
    candidate.request["N"] = dict(schema=version.schema, ap=dict(sha256=version.ap),
                                  qualification=dict(sha256=version.seal))
    return candidate


class ListenerScope(unittest.TestCase):
    def test_predecessor(self):
        self.assertEqual(version.previous_owner, previous.mount.owner)
        self.assertEqual(version.previous, registry.LISTENER_PARENT)
        self.assertNotEqual(version.ap, previous.mount.ap)
        self.assertNotEqual(version.seal, previous.mount.seal)
        self.assertIn(version, m4.V2_ATTENDED)
        self.assertFalse(m4.is_session(version))
        self.assertEqual(m4.release(owner().request["N"]), version)
        self.assertEqual(set(m4.watchdog_sources(version)),
                         set(m4.watchdog_sources(previous.mount)) | {registry.LISTENER_CATALOG})
        self.assertNotIn(registry.LISTENER_CATALOG, m4.watchdog_sources(previous.mount))

    def test_cross_study_evidence(self):
        for mine, foreign in permutations((owner(), previous.owner(), first.owner()), 2):
            gate = auto._reread_owner
            self.assertTrue(gate(mine, "N_INTENDED"))
            self.assertFalse(gate(mine, "PRE_N_DEPARTURE"))
            for key in ("ap", "qualification", "schema"):
                with self.subTest(key=key), patch.dict(mine.request["N"], {key:foreign.request["N"][key]}):
                    self.assertFalse(gate(mine, "N_INTENDED"))
            for grant in (dict(session_claim=True), dict(operation_budget=True), dict(operation_budget=2),
                          dict(task=None), dict(task={"other":1}), dict(recovery_mode="automatic")):
                with self.subTest(grant=grant), patch.dict(mine.grant, grant):
                    self.assertFalse(gate(mine, "N_INTENDED"))

    def test_reject_edited_catalog(self):
        path = registry.ROOT/registry.LISTENER_CATALOG
        original = read(path)
        prior = read(registry.ROOT/registry.MOUNTNS_CATALOG)
        for key, value in (("init",prior["init"]), ("network_sha256","0"*64), ("transport","1"*64),
                           ("previous",prior["previous"]), ("after",prior["after"]), ("ap",prior["ap"]),
                           ("id",prior["id"]), ("authority",True), ("family","SESSION"),
                           ("seal",prior["seal"]), ("target","other"), ("init",original["ap"])):
            def changed(p):
                return dict(original, **{key:value}) if p==path else read(p)
            with self.subTest(key=key), patch.object(registry,"read",side_effect=changed):
                with self.assertRaises(ValueError):
                    registry.load_listener(m4.Release, m4.MOUNTNS)


class ListenerInventory(first.Inventory):
    def setUp(self):
        candidate = owner()
        self.enterContext(patch.object(first, "owner", side_effect=lambda:deepcopy(candidate)))
        super().setUp()
