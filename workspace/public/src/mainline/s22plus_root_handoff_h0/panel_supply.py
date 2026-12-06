"""Decode the single cached result returned by the pinned installed SSH command."""
import re

STATUS = 'AUTHENTICATED_G0Q_DISPCC_SAMPLE'
ERROR = re.compile(rb'(LOAD-ERROR|READ-ERROR) (-[1-9][0-9]{0,3})\n')
FRAME = re.compile(rb'SUPPLY1 ([1-7]) (0|-[1-9][0-9]{0,3}) ([06])' + 6 * rb' ([0-9a-f]{8})' + rb'\n')
FIELDS = ('mdss_gdsc', 'mdss_ahb', 'dsi0_byte', 'dsi0_byte_intf', 'dsi0_pclk', 'dsi0_esc')


def decode(raw, slot):
    if slot == 0 and raw == b'PENDING\n':
        return dict(status='PENDING')
    if slot != 1:
        raise ValueError('unexpected supply observation slot')
    error = ERROR.fullmatch(raw)
    if error:
        rc = int(error[2])
        if rc < -4095:
            raise ValueError('invalid display reader error')
        return dict(status='UNAVAILABLE', source=error[1].decode(), rc=rc)
    frame = FRAME.fullmatch(raw)
    if not frame:
        raise ValueError('invalid cached DISPCC result')
    stage, rc, count = (int(x) for x in frame.groups()[:3])
    words = [int(x, 16) for x in frame.groups()[3:]]
    if (rc < -4095 or (rc == 0 and stage != 6) or
        (stage < 6 and count != 0) or (stage == 6 and count != 6) or
        (count == 0 and any(words))):
        raise ValueError('inconsistent DISPCC evidence')
    return dict(status='OBSERVED' if rc == 0 else 'UNAVAILABLE', stage=stage, rc=rc,
                count=count, words=dict(zip(FIELDS, words)) if count else {})
