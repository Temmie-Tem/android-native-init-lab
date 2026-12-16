"""H0 checks of the STA1 comparison. No task or real device required."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

SRC=Path(__file__).resolve().parents[1]/"workspace/public/src"
sys.path[:0]=[str(SRC),str(SRC/"scripts/revalidation")]
import s22plus_mainline_m4_v1 as m
import s22plus_v2_attended_registry as registry


class StationControl(unittest.TestCase):
    def setUp(self):
        self.row=registry.read(registry.ROOT/registry.CONTROL_CATALOG)
        self.control=m.CONTROL["control-20261216-1"]
        self.station=m.EARLY["station-20261216-2"]
        self.parent=m.LINK["link-20261216-1"]

    def test_reference_is_not_the_predecessor(self):
        self.assertEqual(self.control.previous_owner,self.parent.owner)
        self.assertNotEqual(self.control.previous_owner,self.station.owner)
        self.assertEqual(self.row["after"],self.parent.ap)
        self.assertNotIn(self.control.ap,[self.station.ap,self.parent.ap])
        self.assertNotEqual(self.control.review,self.station.review)
        self.assertNotEqual(self.control.owner,self.station.owner)

    def test_station_only(self):
        self.assertEqual(self.control.scope,self.station.scope)
        self.assertIn(self.control,m.V2_ATTENDED)
        self.assertIn(self.control,m.EARLY.values())
        self.assertNotIn(self.control,m.BRIDGE.values())
        self.assertFalse(m.is_session(self.control))
        self.assertIn(registry.CONTROL_CATALOG,m.watchdog_sources(self.control))
        self.assertNotIn(registry.CONTROL_CATALOG,m.watchdog_sources(self.station))

    def test_wrong_executable_chain_or_registration(self):
        read=registry.read
        for key,val in (("init","0"*64),("transport","0"*64),("family","USB1"),
                        ("previous",self.parent.previous),("after",self.station.ap),
                        ("network_sha256",""),("ap",self.station.ap),("ap",self.parent.ap),
                        ("id","station-20261216-2"),("authority",True)):
            def wrong(path):
                return dict(self.row,**{key:val}) if path==registry.ROOT/registry.CONTROL_CATALOG else read(path)
            with self.subTest(k=key),patch.object(registry,"read",side_effect=wrong):
                with self.assertRaises(ValueError):
                    registry.load_control(m.Release,m.LINK)


if __name__=="__main__":
    unittest.main()
