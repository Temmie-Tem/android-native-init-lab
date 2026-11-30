"""Host-only tests of the one-candidate Wi-Fi F1 observation and recovery split."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock
import sys
import tempfile

from test_s22plus_wifi_enumeration_report import report, sealed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/revalidation'))
import s22plus_mainline_access_v1 as access
import s22plus_mainline_auto_recovery_v1 as recovery
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_task_v1 as tasks
import s22plus_mainline_wifi_access_v1 as wifi
import s22plus_mainline_wifi_enum_v1 as image


class EnumerationTests(TestCase):
    def snapshot(self, state='enumerated_unbound', matches=1, binding='unbound', endpoint='14e4:4441', live='headers_match'):
        early = sealed(report(0, 0, 1))
        boot = early.splitlines()[0].decode()
        line = (f'rc=1 bridges=1 matches={matches} binding={binding} state={state} root_header=17cb:0110 '
                f'endpoint_header={endpoint} root_identity=matched live={live}')
        late = sealed([boot, 'WINDOW_END observed_us=1 scans=1 root=1 endpoint=1', line], 'LATE_SHA256')
        return early, late

    def test_station_report_requires_same_boot_and_attributed_echo(self):
        from test_s22plus_wifi_station_report import BOOT, captures
        from s22plus_mainline_wifi_station_v1 import classify_station
        early, station, link = captures()[::2]
        def traffic(target, echo, boot=BOOT):
            return sealed([boot, f'TRAFFIC target={target} gateway_echo={echo}'], 'TRAFFIC_SHA256')
        good = classify_station(early, station, link, traffic('matched', 'reply'))
        self.assertEqual(good['outcome'], 'TARGET_WIFI_GATEWAY_ROUND_TRIP')
        for target, echo, expected in [('matched', 'no_reply', 'TARGET_WIFI_ASSOCIATED'),
                                      ('unconfirmed', 'unattributed', 'TARGET_WIFI_UNCONFIRMED')]:
            self.assertEqual(classify_station(early, station, link, traffic(target, echo))['outcome'], expected)
        with self.assertRaises(ValueError):
            classify_station(early, station, link, traffic('unconfirmed', 'reply'))
        with self.assertRaises(ValueError):
            classify_station(early, station, link, traffic('matched', 'reply', BOOT.replace('1111', '2222')))

    def test_internet_reports_separate_resolved_and_fixed_address_https(self):
        from test_s22plus_wifi_station_report import BOOT, captures
        from s22plus_mainline_wifi_station_v1 import classify_station
        evidence = captures()[::2]
        def traffic(dns, https, target='matched', echo='reply'):
            return sealed([BOOT, f'TRAFFIC target={target} gateway_echo={echo}',
                           f'INTERNET dns={dns} https={https}'], 'TRAFFIC_SHA256')
        for dns, https, expected in [('answer', 'reply', 'TARGET_WIFI_DNS_AND_HTTPS'),
                                     ('failed', 'reply', 'TARGET_WIFI_HTTPS_FIXED_ADDRESS'),
                                     ('unexpected', 'tls_failed', 'TARGET_WIFI_GATEWAY_ROUND_TRIP'),
                                     ('answer', 'timeout', 'TARGET_WIFI_GATEWAY_ROUND_TRIP')]:
            proof = classify_station(*evidence, traffic(dns, https), internet=True)
            self.assertEqual((proof['dns'], proof['https'], proof['outcome']), (dns, https, expected))
        for data in (traffic('answer','reply','unconfirmed','unattributed'), traffic('unrun','reply'),
                     traffic('unattributed','reply'), traffic('answer','reply',echo='no_reply')):
            with self.assertRaises(ValueError):
                classify_station(*evidence, data, internet=True)
        with self.assertRaises(ValueError):
            classify_station(*evidence, traffic('answer', 'reply'))

    def test_headers_require_the_exact_snapshot(self):
        early, late = self.snapshot()
        self.assertEqual(wifi.classify(early, late, early)['enumeration'], 'both_headers')
        with self.assertRaises(ValueError):
            wifi.classify(early, late, early + b'x')
        for state, expected in [('endpoint_unobserved', 'root_only'), ('ambiguous', 'no_confirmed_pair'),
                                ('other_topology', 'no_confirmed_pair')]:
            with self.subTest(state=state):
                first, last = self.snapshot(state, 0, 'none', 'unobserved', 'unobserved')
                self.assertEqual(wifi.classify(first, last, first)['enumeration'], expected)

    def test_candidate_not_interchangeable_with_route_timer(self):
        candidate = {'schema': profile.WIFI_SCHEMA}
        self.assertFalse(profile.max77705_route_timer_board(candidate))
        self.assertTrue(recovery.selected({'operation': 'mainline-ram', 'N': candidate}))
        self.assertFalse(recovery.selected({'operation': 'other', 'N': candidate}))
        with self.assertRaises(ValueError):
            image.image_fields(ROOT, {'sha256': '0' * 64})
        consumed = '27a40fe23dfc9577251bde3d62c5b287e919bad12fb96b7eab876af7f50d5d39'
        with self.assertRaisesRegex(ValueError, 'unqualified'):
            image.image_fields(ROOT, {'sha256': consumed})
        sources = set(tasks.source_paths(ROOT, image=candidate))
        self.assertTrue({ROOT / p for p in profile.WIFI_CANDIDATE_SOURCES} <= sources)
        with self.assertRaises(ValueError):
            tasks.source_paths(ROOT, image=candidate, ordinary_cue=True)

    def test_no_observation_import_after_failed_source_review(self):
        with mock.patch.object(tasks, 'capability', side_effect=ValueError('stale execution review')), \
             mock.patch.object(wifi, 'rederive') as called:
            with self.assertRaisesRegex(ValueError, 'stale execution review'):
                access.rederive(SimpleNamespace(root=ROOT), {'N': {'schema': profile.WIFI_SCHEMA}})
            called.assert_not_called()

    def test_exact_usb_descriptors(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            port = access.target.lane.CANDIDATE_TOPOLOGY.removeprefix('usb:')
            usb = folder/'usb'/port
            nic = folder/'net'/'eth1'
            nic.mkdir(parents=True)
            dev = usb/'ctrl'
            dev.mkdir(parents=True)
            driver = folder/'drivers'/'cdc_ncm'
            driver.mkdir(parents=True)
            (dev/'driver').symlink_to(driver)
            (nic/'device').symlink_to(dev)
            for key, value in [('address', '02:00:00:00:00:01'), ('ifindex', '4')]:
                (nic/key).write_text(value+'\n')
            bus = port.split('-')[0]
            for key, value in [('idVendor','1d6b'), ('idProduct','0104'), ('product','G0Q Wi-Fi report'),
                               ('busnum',bus), ('devnum','12'), ('speed','480')]:
                (usb/key).write_text(value+'\n')
            def observe(tag):
                raw = access.capture_endpoint(folder, tag, usb_root=folder/'usb', net_root=folder/'net')
                return access.endpoint(raw, dict(wifi_enumeration=True))
            self.assertEqual(observe('expected')['ifindex'], 4)
            for field in ('serial','manufacturer'):
                (usb/field).write_text('foreign\n')
                with self.assertRaises(ValueError):
                    observe(field)
                (usb/field).unlink()
            (usb/'busnum').write_text('99999\n')
            with self.assertRaises(ValueError):
                observe('wrong-bus')
