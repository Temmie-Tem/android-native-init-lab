"""Offline tests of the watchdog station archive selection. No credentials or hardware."""
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'workspace/public/src'))
from mainline.s22plus_wdt_h0 import station_runtime as station


def entry(name, kind=stat.S_IFREG | 0o555, data=b'fixture'):
    return name, kind, data, 0, 0


class StationTests(unittest.TestCase):
    def setUp(self):
        self.files = {name: entry(name) for name in (
            'init', 'network/station', 'network/lease', 'network/check_lease', 'network/busybox',
            'network/iw', 'network/wpa_cli', 'network/wpa_supplicant', 'network/' + station.LINK,
            'network/modules/g0q_wlan_gate.ko', 'lib/unrelated')}
        self.files['lib'] = entry('lib', stat.S_IFDIR | 0o755, b'')
        self.files[station.LINK] = entry(station.LINK, stat.S_IFLNK | 0o777, station.TARGET.encode())

    def test_only_station_and_exact_link(self):
        names = [item[0] for item in station.station_entries(self.files)]
        self.assertEqual(set(names), self.files.keys() - {'lib/unrelated', 'init'})
        self.assertLess(names.index('lib'), names.index(station.LINK))

    def test_incomplete_donor(self):
        for name in ('lib', station.LINK, 'network/' + station.LINK, 'network/iw', 'network/wpa_cli'):
            with self.subTest(name), self.assertRaises(ValueError):
                station.station_entries({n: v for n, v in self.files.items() if n != name})

    def test_bad_contents(self):
        for item in (entry(station.LINK, stat.S_IFLNK | 0o777, b'/wrong'),
                     entry(station.LINK), entry('network/iw', stat.S_IFREG | 0o444),
                     entry('network/wpa_cli', stat.S_IFLNK | 0o777),
                     entry('network/../init'), entry('network//iw')):
            with self.subTest(item[0]), self.assertRaises(ValueError):
                station.station_entries({**self.files, item[0]: item})


if __name__ == '__main__':
    unittest.main()
