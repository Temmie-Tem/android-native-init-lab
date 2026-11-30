import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ACTOR = ROOT / 'workspace/public/src/mainline/s22plus_wifi_h0/debian/connect-station'
STATUS = ('bssid=02:11:22:33:44:55\nfreq=5745\nssid=private-test-name\n'
          'key_mgmt=WPA2-PSK\nwpa_state=COMPLETED\n')
POLL = 'FREQUENCY=5745\nWIDTH=80 MHz\nCENTER_FRQ1=5775\n'


@unittest.skipUnless(shutil.which('busybox'), 'BusyBox is required for the station shell')
class StationChannelTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'wpa_supplicant').mkdir()
        (self.root / 'wpa_supplicant/g0q.conf').write_text('')
        (self.root / 'boot').write_text('11111111-1111-1111-1111-111111111111\n')
        shell = ACTOR.read_text().replace('/run/', str(self.root) + '/')
        shell = shell.replace('/proc/sys/kernel/random/boot_id', str(self.root / 'boot'))
        for name in ('ifup', 'iw', 'ip', 'wpa_cli'):
            shell = shell.replace('/usr/sbin/' + name, str(self.root / name))
        self.actor = self.root / 'report'
        shell = shell.replace('b=/bin/busybox', 'b=' + str(self.root / 'busybox'))
        self.actor.write_text(shell)

        def script(name, body):
            path = self.root / name
            path.write_text('#!/bin/sh\n' + body + '\n')
            path.chmod(0o700)
        script('busybox', 'if [ "$1" = ip ]; then echo " inet 192.0.2.20/24"; exit 0; fi\n'
                          'exec busybox "$@"')
        script('ifup', 'exit 1')  # Exercise the sealed report without waiting for DHCP.
        script('iw', '[ "$LINK" = up ] && echo "Connected to 02:11:22:33:44:55 (on wlan0)"')
        script('ip', 'echo "default dev wlan0"')
        script('wpa_cli', '''
for op do :; done
case "$op" in
  status) if [ -e "$SAMPLES/seen" ]; then file=after; else file=before; touch "$SAMPLES/seen"; fi ;;
  signal_poll) file=poll ;;
  *) exit 1 ;;
esac
cat "$SAMPLES/$file"
[ "$file" != "$FAIL" ]
''')

    def report(self, poll=POLL, before=STATUS, after=STATUS, link='up', fail=''):
        (self.root / 'seen').unlink(missing_ok=True)
        for file, data in [('poll', poll), ('before', before), ('after', after)]:
            (self.root / file).write_text(data)
        env = os.environ | dict(SAMPLES=str(self.root), LINK=link, FAIL=fail)
        subprocess.run(['busybox', 'sh', self.actor, 'wlan0'], check=True,
                       capture_output=True, env=env, timeout=10)
        data = (self.root / 'g0q-link.log').read_bytes()
        payload, seal = data.rsplit(b'LINK_SHA256 ', 1)
        self.assertEqual(hashlib.sha256(payload).hexdigest(), seal.decode().strip())
        self.assertNotIn(b'private-test-name', payload)
        self.assertNotIn(b'02:11:22:33:44:55', payload)
        row, = [line for line in payload.decode().splitlines() if line.startswith('SIGNAL_POLL ')]
        return row.removeprefix('SIGNAL_POLL ')

    def test_packaged_supplicant_width_strings(self):
        for label, width, center, second in [
            ('20 MHz (no HT)', '20', 5745, None), ('20 MHz', '20', 5745, None),
            ('40 MHz', '40', 5755, None), ('80 MHz', '80', 5775, None),
            ('160 MHz', '160', 5815, None), ('80+80 MHz', '80+80', 5775, 5210),
        ]:
            with self.subTest(width=label):
                poll = f'FREQUENCY=5745\nWIDTH={label}\nCENTER_FRQ1={center}\n'
                if second:
                    poll += f'CENTER_FRQ2={second}\n'
                self.assertEqual(self.report(poll), f'primary_mhz=5745 width_mhz={width} '
                                 f'center1_mhz={center} center2_mhz={second or "none"}')

    def test_disconnected_changed_failed_or_ambiguous(self):
        for kwargs in [
            dict(link='down'), dict(before=STATUS.replace('COMPLETED', 'SCANNING')),
            dict(after=STATUS.replace('COMPLETED', 'SCANNING')),
            dict(after=STATUS.replace(':55', ':56')), dict(after=STATUS.replace('5745', '5180')),
            dict(before=STATUS+'freq=5745\n'), dict(after=STATUS.replace(':55', ':XX')),
            dict(fail='before'), dict(fail='poll'), dict(fail='after'),
            dict(poll=POLL+'WIDTH=80 MHz\n'), dict(poll=POLL.replace('5745', '5180')),
            dict(poll=POLL.replace('5775', '5210')), dict(poll=POLL.replace('80 MHz', 'unknown')),
            dict(poll=POLL.replace('80 MHz', '80+80 MHz')), dict(poll=POLL+'CENTER_FRQ2=5210\n'),
            dict(poll=POLL.replace('80 MHz', '80+80 MHz')+'CENTER_FRQ2=5855\n'),
        ]:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.report(**kwargs), 'unobserved')
