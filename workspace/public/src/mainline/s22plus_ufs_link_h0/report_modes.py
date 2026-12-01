"""The single declaration of module report versions and their compile modes.

Report v3 has no explicit return; v4 adds it; v5 is the HCI-snapshot side
branch; V6 through V20 are cumulative. V21 branches from the read-only V19 mode. Builders, the guest observer,
candidate reproduction and the host decoder derive their choices from here.
"""

LATEST = 22
# (first report version, builder keyword, C define), in Kbuild/compiler order.
CHAIN = (
    (6, 'hce_handoff', 'G0Q_HCE_HANDOFF'),
    (7, 'reset_config', 'G0Q_RESET_CONFIG'),
    (8, 'disabled_ucrdy', 'G0Q_DISABLED_UCRDY'),
    (9, 'stale_uccs_ack', 'G0Q_STALE_UCCS_ACK'),
    (10, 'cfg1_diagnostics', 'G0Q_CFG1_DIAGNOSTICS'),
    (11, 'cfg1_ordered_selection', 'G0Q_CFG1_ORDERED_SELECTION'),
    (12, 'link_irq_diagnostics', 'G0Q_LINK_IRQ_DIAGNOSTICS'),
    (13, 'upstream_link', 'G0Q_UPSTREAM_LINK'),
    (14, 'storage_read', 'G0Q_STORAGE_READ'),
    (15, 'storage_header', 'G0Q_STORAGE_HEADER'),
    (16, 'storage_response', 'G0Q_STORAGE_RESPONSE'),
    (17, 'storage_write', 'G0Q_STORAGE_WRITE'),
    # V18 (roadmap step 4b) is a different module: the composite upstream-driver handover.
    # It joins the chain only for the observer's cumulative defines and envelope.
    (18, 'upstream_handover', 'G0Q_UPSTREAM_HANDOVER'),
    # V19 (roadmap step 4c) is the same composite with the read-only native_data mount appended.
    (19, 'native_mount', 'G0Q_NATIVE_MOUNT'),
    # V20 (roadmap step 4d) adds the range-gated read-write mount and one persistent marker.
    (20, 'native_write', 'G0Q_NATIVE_WRITE'),
    (21, 'native_census', 'G0Q_NATIVE_CENSUS'),
    (22, 'census_paths', 'G0Q_CENSUS_PATHS'),
)
KEYWORDS = ('pre_effect_return', 'hci_snapshot', *(kw for _, kw, _ in CHAIN))
# Decimal fields in each report version's status line (host decoder schema).
FIELDS = {1: 19, 2: 21, 3: 23, 4: 23, 5: 30, 6: 30, 7: 30, 8: 30, 9: 30,
          10: 33, 11: 33, 12: 33, 13: 38, 14: 54, 15: 55, 16: 55, 17: 57, 18: 69, 19: 96, 20: 133, 21: 106, 22: 354}
# Report envelope in bytes; the storage fields (V14 on) need 512, the V18 handover report 1024 and
# the V19 mount report 2048.
ENVELOPE = {v: 4096 if v == 22 else 2048 if v >= 19 else 1024 if v >= 18 else 512 if v >= 14 else 256 for v in FIELDS}
FIRST = {kw: first for first, kw, _ in CHAIN}


def tag(version):
    """The report tag in field 21: version << 28 through v15, then 0xf plus the
    excess over 15 in bits 20-27 (bits 0-15 are the site, bit 16 the certificate)."""
    if type(version) is not int or not 4 <= version <= LATEST:
        raise ValueError('unselected module report version')
    return version << 28 if version <= 15 else 0xf0000000 | (version - 15) << 20


def modes(version):
    """Builder keywords selected by one report version."""
    if type(version) is not int or not 3 <= version <= LATEST:
        raise ValueError('unselected module report version')
    out = dict(pre_effect_return=version >= 4, hci_snapshot=version == 5)
    out.update({kw: version >= first for first, kw, _ in CHAIN})
    if version in (21, 22):
        out['native_write'] = False
    return out


def version_of(**keywords):
    """The unique report version for a complete or partial keyword set."""
    if set(keywords) - set(KEYWORDS) or any(type(v) is not bool for v in keywords.values()):
        raise ValueError('unknown or non-boolean module mode keyword')
    chosen = dict.fromkeys(KEYWORDS, False) | keywords
    for version in range(3, LATEST + 1):
        if modes(version) == chosen:
            return version
    raise ValueError('inconsistent module mode keywords')


def defines(version, *, observer=False):
    """C defines in their historical order; the observer arms recovery with handoff."""
    selected = modes(version)
    out = [name for kw, name in (('pre_effect_return', 'G0Q_PRE_EFFECT_RETURN'),
                                 ('hci_snapshot', 'G0Q_HCI_SNAPSHOT')) if selected[kw]]
    for _, kw, name in CHAIN:
        if selected[kw]:
            out.append(name)
            if observer and kw == 'hce_handoff':
                out.append('G0Q_AUTOMATIC_RECOVERY')
    return out
