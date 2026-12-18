"""H0-only ELF validation. No host library fallback or hardware discovery."""
import copy
import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"workspace/private/outputs"
SOURCE=ROOT/"workspace/public/src"
OLD=OUT/"s22plus-bv2-12h-board-1/sealed/delivery.json"
NEW=OUT/"s22plus-bv2-12h-board-2"
with patch.object(sys,"path",[str(SOURCE/"scripts/revalidation"),str(SOURCE),*sys.path]), patch.dict(sys.modules):
    import s22plus_bv2_layout_v1 as layout
    from s22plus_native_records_v3 import read


def row(name, mode=0o40755, data=b""):
    return dict(name=name,mode=mode,data=data,rdev=(0,0))


class Resolver(unittest.TestCase):
    def test_namespace_separation(self):
        ld=layout.LOADER[1:]
        entries=[row("lib"),row("network"),row("network/lib"),row("network/"+ld,0o100555),
                 row(ld,0o120777,b"/run/net/"+ld.encode())]
        view=layout.Layout(entries)
        self.assertIsNone(view.resolve("/"+ld,"early"))
        self.assertEqual(view.resolve("/"+ld,"station"),"/network/"+ld)
        self.assertEqual(view.resolve("/"+ld,"wpa"),"/network/"+ld)
        self.assertIsNone(view.resolve("/network/"+ld,"wpa"))
        self.assertIsNone(view.resolve("/lib/aarch64-linux-gnu/libc.so.6","wpa"))
        entries[-1]["data"]=b"/network/"+ld.encode()
        self.assertEqual(view.resolve("/"+ld,"early"),"/network/"+ld)
        self.assertEqual(view.resolve("/"+ld,"wpa"),"/network/"+ld)

    def test_malformed_entries(self):
        for entries in ([row("lib"),row("lib")],[row("lib/x")],[row("lib/../x")],
                        [row("x",0o100555,b"\x7fELF")]):
            with self.subTest(name=entries[0]["name"]),self.assertRaises(ValueError):
                layout.Layout(entries)
        view=layout.Layout([row("x",0o120777,b"/y"),row("y",0o120777,b"/x")])
        with self.assertRaisesRegex(ValueError,"symlink loop"):
            view.resolve("/x","early")

    def test_recursive_dependency_and_wrong_namespace(self):
        entries=[row("lib"),row("app",0o100555),row("lib/first",0o100555),
                 row("network"),row("network/lib"),row("network/lib/second",0o100555)]
        view=layout.Layout(entries)
        view.objects={"/app":layout.Object("ET_DYN",None,("first",),None),
                      "/lib/first":layout.Object("ET_DYN",None,("second",),"first"),
                      "/network/lib/second":layout.Object("ET_DYN",None,(),"second")}
        with self.assertRaisesRegex(ValueError,"DT_NEEDED second"):
            view.closure("/app","early")
        self.assertEqual(len(view.closure("/app","station")),3)
        with self.assertRaisesRegex(ValueError,"DT_NEEDED first"):
            view.closure("/app","wpa")

    @unittest.skipUnless(OLD.is_file(),"requires private consumed AP")
    def test_failed_seal_from_19_december(self):
        self.assertEqual(hashlib.sha256(OLD.read_bytes()).hexdigest(),
                         "050d48357b96f8b88f224e80a2896c72cb67018e7d56de16fb6f860c824fc452")
        with self.assertRaisesRegex(ValueError,"early /l1-filter unresolved PT_INTERP"):
            layout.final_ap(read(OLD))


@unittest.skipUnless((NEW/"carrier/carrier.json").is_file(),"requires private rebuilt AP")
class RealArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carrier=read(NEW/"carrier/carrier.json")
        cls.report=layout.final_ap(cls.carrier)
        cls.entries=layout.decode(layout.verify(cls.carrier["runtime_sources"]["initramfs"],
                                               maximum=128<<20).read_bytes())

    def test_full_schedules_use_board_layout(self):
        self.assertEqual(self.report["resolved"]+self.report["modules"],self.report["elf"])
        for name in ("rt02","model02","short02"):
            folder=NEW/"qualification"/name
            raw=(folder/"init.cpio.gz").read_bytes()
            layout.match_vm(self.report,raw,read(folder/"build-sk02.json")["archive"])

    def test_old_vm_mismatch_and_link_only_delta(self):
        old=read(OLD)
        rows=layout.decode(layout.verify(old["runtime_sources"]["initramfs"],maximum=128<<20).read_bytes())
        self.assertEqual([a["name"] for a in rows],[a["name"] for a in self.entries])
        self.assertEqual([a["name"] for a,b in zip(rows,self.entries) if a!=b],[layout.LOADER[1:]])
        wrong=copy.deepcopy(self.entries)
        ld=next(e for e in wrong if e["name"]==layout.LOADER[1:])
        ld.update(mode=0o100555,data=next(e["data"] for e in wrong if e["name"]=="network"+layout.LOADER))
        with self.assertRaisesRegex(ValueError,"root loader"):
            layout.Layout(wrong).audit()

    def test_transitive_wpa_and_filter_libraries_are_mandatory(self):
        for lib in ("network/lib/libtinfo.so.6","network/lib/libsystemd.so.0",
                    "lib/aarch64-linux-gnu/libmnl.so.0"):
            with self.subTest(lib=lib),self.assertRaisesRegex(ValueError,"DT_NEEDED"):
                layout.Layout([e for e in self.entries if e["name"]!=lib]).audit()

    def test_drift_cannot_hide_in_a_fixture_slot(self):
        for name in ("network/iw","lib/ld-linux-aarch64.so.1","identity/client.crt"):
            wrong=copy.deepcopy(self.entries)
            entry=next(e for e in wrong if e["name"]==name)
            entry["mode"]^=0o040
            self.assertNotEqual(layout.Layout(wrong).audit()["layout"],self.report["layout"])
        self.assertNotEqual(layout.Layout(self.entries[::-1]).audit()["layout"],self.report["layout"])
