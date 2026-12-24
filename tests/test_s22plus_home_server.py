"""Exercise the server7 evidence readers and client on synthetic events."""
from contextlib import nullcontext
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

SERVER = Path(__file__).resolve().parents[1] / 'workspace/public/src/platform/base_v2/home_server'
with patch.object(sys, 'path', [str(SERVER), *sys.path]), patch.dict(sys.modules):
    import client
    import proof
    import refusals
    from profiles import MODEL, STAYS


class HomeServer(unittest.TestCase):
    def test_thermal_close(self):
        self.assertEqual((MODEL.blocks, MODEL.flushes), (524288, 16384))
        for busy, mode in enumerate(('heat-idle', 'heat-apt')):
            before = 'Unpacking tree' if busy else 'STATION_HTTPS_SSH_OK'
            done = 'Setting up tree' if busy else ''
            trace = f"""CLOCK_NO_QUORUM_REFUSED
source=ntp peers=5
CLOCK_INDEPENDENT_OK
DISK_ROOT parent=nullfs pinned=1
SYSTEMD_EXEC
{before}
HEAT_LATCH start=100 busy={busy} limit=8000
{done}
Exiting container.
HEAT_CLOSE end=8099 elapsed=7999 ro=7 release=1 verified=1
GATE_CLOSED commands=3 blocks=524288 flushes=16384 pending=0 denied=0
RAM_END good=1
""".encode()
            self.assertEqual(proof.heat(trace, MODEL, mode)['elapsed_ms'], 7999)
            for old, new in [(b'limit=8000', b'limit=7999'), (b'parent=nullfs', b'parent=tmpfs'), (b'ro=7', b'ro=6'),
                             (b'pending=0', b'pending=1'), (b'verified=1', b'verified=0'),
                             (b'524288', b'524289'), (b'16384', b'16385')]:
                with self.subTest(mode=mode, field=old), self.assertRaises(ValueError):
                    proof.heat(trace.replace(old, new), MODEL, mode)

    def test_fallback(self):
        line = b'RAM_FALLBACK check=selector_auth measured=0 limit=1 stage=1 errno=0 blocks=0\n'
        self.assertTrue(refusals.verify('wrong', line+b'RAM_END good=0')['unchanged'])
        for bad in (line+line, line+b'USERSPACE', line.replace(b'blocks=0', b'blocks=1')):
            with self.assertRaises(ValueError):
                refusals.verify('wrong', bad+b'RAM_END good=0')

    def test_rescue_binding(self):
        self.assertEqual({k: v.job for k, v in STAYS.items()}, {'server7-30b': 6, 'server7-cut': 7})
        args = client.parser().parse_args(['rescue'])
        for port, live in [('2223', True), ('2222', True), ('2223', False)]:
            ssh = ['ssh', '-p', port, 'fixture']
            active = (Mock(), ssh, None, 1800, Mock(), None, None, lambda: live, bytes(32))
            with patch.object(client.slot_pc, 'session', return_value=nullcontext(active)), \
                    patch.object(client.sp, 'call') as call:
                if live and port == '2223':
                    client.main(args)
                    call.assert_called_once_with(['ssh', '-tt', *ssh[1:]])
                else:
                    with self.assertRaises(ValueError):
                        client.main(args)
                    call.assert_not_called()
