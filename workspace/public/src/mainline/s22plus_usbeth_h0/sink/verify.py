"""Check the guest console without forwarding any raw kernel messages."""
import re
import sys
from pathlib import Path


def require(name, measured, expected):
    if measured != expected:
        raise ValueError(f'check={name} measured={measured} limit={expected}')


def check(data):
    lines = data.splitlines()
    for error in (b'G0Q_FAIL', b'WARNING:', b'BUG:', b'Oops:'):
        require(error.decode(), data.count(error), 0)
    for tag in (b'G0Q_BOOT', b'G0Q_END',
                b'G0Q_PULSE before=5 independent=14 after=5 host=blocked',
                b'G0Q_SYSFS sample=sink mode=5 host=blocked inhibit=unknown',
                b'G0Q_STOCK charge=66 port=2', b'G0Q_HISTORY sink=61 detached=3'):
        require(tag.split()[0].decode(), lines.count(tag), 1)
    require('end_last', int(lines[-1] == b'G0Q_END'), 1)
    checks = re.findall(rb'^G0Q_PASS checks=(\d+) faults=28 bad_forwarded=0$',
                        b'\n'.join(lines), re.M)
    require('summary', len(checks), 1)
    refused = [s for s in lines if s.startswith(b'G0Q_RO check=')]
    for line in refused:
        valid = re.fullmatch(rb'G0Q_RO check=\w+ measured=-?\d+ limit=\S+ deny=1', line)
        require('refusal_fields', int(bool(valid)), 1)
    for name in ('messages', 'selector_bytes', 'reply_flags', 'selector_flags',
                 'same_target', 'selector_in_table', 'reply_bytes', 'part', 'revision',
                 'direct_id', 'direct_state', 'vbus_present', 'boost', 'buck',
                 'mode_defined', 'mode_change', 'cc_state', 'independent_inhibit'):
        present = any(('check='+name+' ').encode() in line for line in refused)
        require(name, int(present), 1)
    require('fault_positions', data.count(b'check=completed_messages '), 28)
    return int(checks[0]), len(refused)


if __name__ == '__main__':
    raw = Path(sys.argv[1]).read_bytes()
    print('kernel checks, refusal records:', *check(raw))
    for bad in (raw + raw, raw.split(b'G0Q_END')[0], raw.replace(b'limit=',b'lim='),
                raw.replace(b'bad_forwarded=0',b'bad_forwarded=1'),
                raw.replace(b'inhibit=unknown',b'inhibit=ok'), b'WARNING:' + raw):
        try:
            check(bad)
        except ValueError:
            continue
        raise ValueError('check=accepted_negative measured=1 limit=0')
    print('six negative log controls rejected')
