from pathlib import Path
import sys
from unittest import TestCase, mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'workspace/public/src/scripts/revalidation'))
import s22plus_wifi_odin_preflight_v1 as odin


class OdinParserEvidence(TestCase):
    def setUp(self):
        self.ap = Path('/private/fixture/AP.tar.md5')
        self.accepted = (f'Reboot into normal mode\nCheck file : {self.ap}\n{odin.EMPTY_NODE}\n'
                         'No such file or directory\nusb device Fail\n').encode()

    def test_requires_exact_file_acceptance_before_missing_usb(self):
        odin.check_output(self.ap, 1, self.accepted, b'')
        for code, output, error in [
            (0, self.accepted, b''), (1, b'', b''), (1, self.accepted, b'error'),
            (1, self.accepted.replace(b'AP.tar.md5', b'archive.tar.md5'), b''),
            (1, self.accepted.replace(b'/dev/bus/usb', b'md5 fail\n/dev/bus/usb'), b''),
            (1, self.accepted + b'Setup Connection\n', b''),
        ]:
            with self.subTest(code=code, output=output, error=error), self.assertRaises(ValueError):
                odin.check_output(self.ap, code, output, error)

    def test_capture_for_other_ap_or_odin_is_rejected_before_use(self):
        odin_pin = {'sha256': 'a' * 64}
        ap = {'path': str(self.ap), 'sha256': 'b' * 64}
        evidence = dict(odin=odin_pin, ap=ap, status='ODIN_ACCEPTED_AP_NO_DEVICE', device_actions=0)
        with mock.patch.object(odin, 'private_path', return_value=self.ap), \
             mock.patch.object(odin, 'read', return_value={'transport': {'odin': odin_pin}}):
            for change in [dict(ap=dict(ap, path='/other/AP.tar.md5')),
                           dict(odin={'sha256': 'c' * 64}), dict(device_actions=1)]:
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'different input'):
                    odin.verify_evidence(ROOT, ap, dict(evidence, **change))
