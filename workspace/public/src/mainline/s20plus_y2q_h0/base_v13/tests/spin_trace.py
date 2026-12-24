"""Verify both PL011 sinks agreed on each timestamped event. Retain raw evidence."""
import re


def events(raw):
    assert b'legacy bootconsole [pl11] enabled' in raw
    for marker in (b'Y2Q simulated unresponsive cpu=1', b'Y2Q return cause=',
                   b'Y2Q_MODEL write', b'Restarting system', b'failed to stop secondary CPUs'):
        lines = [line for line in raw.splitlines(keepends=True) if marker in line]
        assert len(lines) == 2 and lines[0] == lines[1] and lines[0]*2 in raw
        assert re.match(rb'^\[\s*\d+\.\d+\] ', lines[0])
        raw = raw.replace(lines[0]*2, lines[0], 1)
    assert raw.index(b'Y2Q simulated unresponsive cpu=1') < raw.index(b'panel=worker-timeout') < \
           raw.index(b'Y2Q return cause=') < raw.index(b'Y2Q_MODEL write') < \
           raw.index(b'Restarting system directly cpu=0') < raw.index(b'failed to stop secondary CPUs 1')
    return raw
