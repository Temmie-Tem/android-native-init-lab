"""USB1 packaging checks on synthetic labels only."""
import sys
from pathlib import Path
import unittest

SRC = Path(__file__).resolve().parents[1]/"workspace/public/src"
sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended"))
import usb_identity as usb


class ServiceIdentity(unittest.TestCase):
    def setUp(self):
        self.service = {k: "sample-"+k+"-unique" for k in usb.FIELDS}
        self.station = dict(self.service, serial="station-only")
        self.header = "".join(f'static const char canary_{k}[]="{v}";\n'
                              for k, v in self.service.items())
        self.elf = b"".join(v.encode()+b"\0" for v in self.service.values())

    def test_service_serial_survives_station_predecessor(self):
        guest = usb.constants(self.header, self.elf)
        plan = usb.network_for_service(guest, self.service, self.station)
        self.assertEqual(plan, self.service)
        self.assertIsNot(plan, guest)
        self.assertNotEqual(plan, self.station)
        with self.assertRaisesRegex(ValueError, "mismatch in serial"):
            usb.require_match(self.station, guest)

    def test_each_projection_is_checked(self):
        for name in usb.FIELDS:
            wrong = dict(self.service, **{name: "other"})
            with self.subTest(name=name), self.assertRaises(ValueError):
                usb.network_for_service(wrong, self.service, self.station)
            if name != "serial":
                with self.subTest(station=name), self.assertRaises(ValueError):
                    usb.network_for_service(self.service, self.service, wrong)

    def test_complete_declarations(self):
        for header in (self.header+self.header, self.header.replace("canary_udc", "other"),
                       self.header+'static const char canary_extra[]="extra";\n'):
            with self.assertRaises(ValueError):
                usb.constants(header, self.elf)

    def test_elf_requires_whole_unique_value(self):
        needle = self.service["serial"].encode()
        for blob in (self.elf.replace(needle, b"other"), self.elf.replace(needle, needle+b"-old"),
                     self.elf+needle+b"\0"):
            with self.assertRaises(ValueError):
                usb.constants(self.header, blob)


if __name__ == "__main__":
    unittest.main()
