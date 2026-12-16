"""Host-only checks of the ready pair change and its single attended registration."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1]/"workspace/public/src"
sys.path[:0] = [str(SRC),str(SRC/"scripts/revalidation"),str(SRC/"platform/controllers/fyg8_attended/readyfd")]
import s22plus_mainline_m4_v1 as m
import s22plus_v2_attended_registry as registry
import build_readyfd as guest


class StationPair(unittest.TestCase):
    def setUp(self):
        self.row=registry.read(registry.ROOT/registry.READYFD_CATALOG)
        self.study=m.READYFD["readyfd-20261216-1"]
        self.control=m.CONTROL["control-20261216-1"]
        self.previous=registry.read(registry.ROOT/registry.CONTROL_CATALOG)

    def test_only_init_changed(self):
        self.assertEqual(self.study.previous_owner,self.control.owner)
        self.assertEqual(self.row["after"],self.control.ap)
        for key in ("network_sha256","transport","family","target"):
            self.assertEqual(self.row[key],self.previous[key])
        for key in ("ap","init","id","seal","previous"):
            self.assertNotEqual(self.row[key],self.previous[key])
        self.assertNotEqual(self.study.owner,self.control.owner)
        self.assertNotEqual(self.study.review,self.control.review)

    def test_attended_only(self):
        self.assertIn(self.study,m.V2_ATTENDED)
        self.assertIn(self.study,m.EARLY.values())
        self.assertNotIn(self.study,m.CONTROL.values())
        self.assertEqual(self.study.scope,self.control.scope)
        self.assertFalse(m.is_session(self.study))
        self.assertIn(registry.READYFD_CATALOG,m.watchdog_sources(self.study))
        self.assertIn(registry.CONTROL_CATALOG,m.watchdog_sources(self.study))
        self.assertNotIn(registry.READYFD_CATALOG,m.watchdog_sources(self.control))

    def test_catalog_mismatch(self):
        read=registry.read
        for key,val in (("init","0"*64),("init",self.previous["init"]),("transport","0"*64),
                        ("family","USB1"),("previous",self.control.previous),("after",self.previous["after"]),
                        ("network_sha256","0"*64),("ap",self.control.ap),("seal",self.study.ap),
                        ("id","control-20261216-1"),("authority",True)):
            def wrong(path):
                if path==registry.ROOT/registry.READYFD_CATALOG:
                    return dict(self.row,**{key:val})
                return read(path)
            with self.subTest(key=key),patch.object(registry,"read",side_effect=wrong):
                with self.assertRaises(ValueError):
                    registry.load_readyfd(m.Release,m.CONTROL)

    def test_only_two_exact_substitutions(self):
        template="guard\n"+guest.FORK+"\nwait\n"+guest.WAIT_END+"\nreturn"
        self.assertEqual(guest.render(template),"guard\n"+guest.PAIR+"\nwait\n"+guest.CLOSE+"\nreturn")
        for anchor in (guest.FORK,guest.WAIT_END):
            for bad in (template.replace(anchor,""),template+anchor):
                with self.assertRaises(ValueError):
                    guest.render(bad)

    def test_no_ready_signal_or_extra_wait(self):
        change=guest.PAIR+guest.CLOSE.removesuffix("#ifdef STATION_VM").split("    }\n")[-1]
        self.assertEqual(guest.PAIR.count("fork()"),1)
        self.assertIn("SOCK_SEQPACKET|SOCK_CLOEXEC",guest.PAIR)
        self.assertIn("close(ready[0]);\n            _exit(observe());",guest.PAIR)
        self.assertIn("close(ready[1]);\n        if(child_pid<0)close(ready[0]);",guest.PAIR)
        self.assertIn("if(child_pid>0)close(ready[0]);",guest.CLOSE)
        self.assertNotRegex(change,r"\b(?:read|write|send|recv|waitpid|usleep|sleep|poll|connect|listen)\(")


if __name__=="__main__":
    unittest.main()
