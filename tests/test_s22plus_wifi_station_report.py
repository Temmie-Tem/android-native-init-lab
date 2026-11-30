import unittest

from test_s22plus_wifi_enumeration_report import report, sealed
from station_report import check_station_reports


BOOT = "BOOT 11111111-1111-4111-8111-111111111111"
STATION = [
    BOOT, "MODULES load_rc=0 core=1 wcc=1",
    "WAKE of=other descriptor=present policy=disabled named_irq_rows=0",
    "FIRMWARE cached_id=matches_fyg8", "CLM external_upload=acknowledged",
    "STATION result=managed_interface",
]
LINK = [
    BOOT, "LINK result=observed ifup_rc=0 associated=1 ipv4=1",
    "IPV4_ROUTE main_default_on_wlan0=present", "SUPPLICANT personal_akm=wpa2_psk",
    "SIGNAL_POLL primary_mhz=5745 width_mhz=80 center1_mhz=5775 center2_mhz=none",
]


def captures(station=STATION, link=LINK):
    return [sealed(report(0, 0)), 0, sealed(station, "STATION_SHA256"), 0, sealed(link, "LINK_SHA256"), 0]


class StationReportTest(unittest.TestCase):
    def test_startup_trace_preserves_callback_order_return_codes_and_truncation(self):
        from station_report import startup_facts
        state = b'DRIVER_OBJECTS bound=0 phys=0 netdevs=0'
        events = [b'DRIVER_STEP fw_files_cb 0', b'DRIVER_STEP fw_request_rc 0',
                  b'DRIVER_STEP phy_register -5', b'DRIVER_STEP cfg_attach -12']
        facts = startup_facts([state, b'STARTUP overflow=0 count=4', *events])
        self.assertEqual([row['rc'] for row in facts['events']], [0, 0, -5, -12])
        self.assertFalse(startup_facts([state, b'STARTUP unavailable'])['available'])
        self.assertTrue(startup_facts([state, b'STARTUP overflow=1 count=64', *([events[0]] * 64)])['overflow'])
        for tail in ([b'STARTUP overflow=1 count=4', *events], [b'STARTUP overflow=0 count=3', *events],
                     [b'STARTUP unavailable', *events], [b'STARTUP overflow=0 count=1', b'DRIVER_STEP unknown 0']):
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                startup_facts([state, *tail])

    def test_check_integrity_with_independent_network_observations(self):
        for method, width, second in [("wpa2_psk", "80", "none"), ("sae", "160", "none"),
                                      ("unobserved", "80+80", "5210")]:
            rows = LINK.copy()
            rows[1] = "LINK result=observed ifup_rc=1 associated=1 ipv4=0"
            rows[3] = f"SUPPLICANT personal_akm={method}"
            rows[4] = rows[4].replace("width_mhz=80", "width_mhz="+width).replace("none", second)
            data = captures(link=rows)
            self.assertEqual(check_station_reports(*data),
                             tuple(x.splitlines()[-1].split()[1].decode() for x in data[::2]))

    def test_negative_first_observations_are_complete(self):
        for state, loader in [("loader_error", 127), ("not_observed", 0)]:
            st = STATION.copy()
            st[1] = f"MODULES load_rc={loader} core=0 wcc=0"
            st[3:] = ["FIRMWARE cached_id=unobserved", "CLM external_upload=unobserved",
                      f"STATION result={state}"]
            for outcome in ("interface_unavailable", "profile_absent"):
                rows = [BOOT, f"LINK result={outcome} ifup_rc=unrun associated=0 ipv4=0",
                        "IPV4_ROUTE main_default_on_wlan0=unobserved",
                        "SUPPLICANT personal_akm=unobserved", "SIGNAL_POLL unobserved"]
                check_station_reports(*captures(st, rows))
            with self.assertRaises(ValueError):
                check_station_reports(*captures(st, LINK))

    def test_receipts_and_boot_binding(self):
        data = captures()
        for index in (0, 2, 4):
            for invalid in (data[index][:-1], data[index].replace(b"BOOT ", b"boot ", 1),
                            data[index]+b"extra\n"):
                changed = data.copy()
                changed[index] = invalid
                with self.assertRaises(ValueError):
                    check_station_reports(*changed)
            changed = data.copy()
            changed[index+1] = 75
            with self.assertRaises(ValueError):
                check_station_reports(*changed)
            lines = data[index].decode().splitlines()
            lines[0] += "\r"
            changed[index] = sealed(lines[:-1], lines[-1].split()[0])
            changed[index+1] = 0
            with self.assertRaises(ValueError):
                check_station_reports(*changed)
        for index in (2, 4):
            rows = (STATION if index == 2 else LINK).copy()
            rows[0] = BOOT.replace("1111", "2222")
            changed = data.copy()
            changed[index] = sealed(rows, data[index].splitlines()[-1].split()[0].decode())
            with self.assertRaises(ValueError):
                check_station_reports(*changed)

    def test_current_image_layout_and_geometry(self):
        for rows in (LINK[:-1], LINK+[LINK[-1]],
                     LINK[:-1]+[LINK[-1].replace("5775", "5000")],
                     LINK[:-1]+[LINK[-1].replace("none", "5210")],
                     LINK[:3]+["SUPPLICANT personal_akm=not_completed", LINK[4]],
                     [BOOT, LINK[1].replace("associated=1", "associated=0")]+LINK[2:]):
            with self.assertRaises(ValueError):
                check_station_reports(*captures(link=rows))
