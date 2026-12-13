"""Post-DCS evidence only. PP1 is never a source of watchdog or recovery authority."""
import re
from mainline.s22plus_root_handoff_h0 import panel_off

LEVELS = ('hold', 'icc', 'mmcx')
NOMINAL = [1, 1, 0, 256, 0]
SUSPENDED = [0, 0, 1, 0, 256]


def fixture(frame, profile):
    if profile is None:
        return frame
    level = LEVELS.index(profile)
    values = [level, level+1, 0, 0] + NOMINAL + (SUSPENDED if level == 2 else NOMINAL)
    return frame.removesuffix(b'\n')+b' PP1 '+' '.join(map(str, values)).encode()+b'\n'


def decode(raw, profile):
    if profile not in LEVELS or not 0 < len(raw) < 1536 or raw.count(b' PP1 ') != 1:
        raise ValueError('invalid PP1 carrier')
    panel, tail = raw.split(b' PP1 ')
    record = panel_off.decode(panel+b'\n', 1)
    if not re.fullmatch(rb'[012] [0-3](?: (?:0|-?[1-9][0-9]{0,9})){12}\n', tail):
        raise ValueError('invalid PP1 fields')
    level, stage, icc, pm, *counts = map(int, tail.split())
    before, after = counts[:5], counts[5:]
    if (profile != LEVELS[level] or stage > level+1 or not -4095 <= icc <= 0 or
            not -4095 <= pm <= 1 or (stage < 2 and icc) or (stage < 3 and pm) or
            (stage == 3 and icc) or (not stage and any(counts)) or
            (stage >= 2 and before != NOMINAL)):
        raise ValueError('inconsistent PP1 attempt')
    for usage, active, suspended, vote, saved in (before, after):
        if not (0 <= usage < 2**31 and active in (0,1) and suspended in (0,1) and
                active+suspended <= 1 and 0 <= vote < 2**32 and 0 <= saved < 2**32):
            raise ValueError('invalid PM observations')
    words = record.get('words', {})
    flags = words.get('flags') or 0
    if stage and (record.get('outcome') != 'DONE' or words.get('icc_rc') != 0 or
                  flags & 0x10001c != 0x10001c or flags & 0x22):
        raise ValueError('PP1 without restored panel and original vote')
    observed = (before == NOMINAL and stage == level+1 and icc == pm == 0 and
                after == (SUSPENDED if level == 2 else NOMINAL))
    return dict(profile=profile, status='VERIFIED' if observed else 'INCONCLUSIVE',
                panel=record, stage=stage, icc_rc=icc if stage >= 2 else None,
                pm_rc=pm if stage == 3 else None, before=before, after=after)
