"""Verify wifi-enumeration, wifi-station and wifi-link from the geometry-capable S22+ image."""

import argparse
import re
from pathlib import Path

if __package__:
    from .enumeration_report import _check_samples, _read_capture, _sealed
else:
    from enumeration_report import _check_samples, _read_capture, _sealed


def _match(pattern, row):
    match = re.fullmatch(pattern, row)
    if match is None:
        raise ValueError("unexpected station report field")
    return match.groups()


def _canonical(data, status, label, boot):
    rows, digest, actual_boot = _sealed(data, status, label, boot)
    if b"\n".join(rows) + b"\n" + label + b" " + digest.encode() + b"\n" != data:
        raise ValueError("unexpected line framing")
    return rows, digest, actual_boot


_STEPS = frozenset("""probe_enter dma_defer chip_attach hostwake_required hostwake otp fw_request_rc
fw_files_cb raminfo cpu_release shared_timeout shared_info fw_boot completion_mode rings scratch
pci_irq bus_preinit clm_step fw_control protocol phy_setup phy_register bands cfg_attach net_register
primary_attach bus_attach setup_failed probe_failed mac_get mac_set mac_submit mac_wait_ms mac_irq_delta
mac_cpl_delta mac_wait_done mac_fw_status mac_get_rc mac_set_rc ring_slot ring_hdepth ring_ddepth
ring_hread_before ring_hread_after ring_hwrite_before ring_hwrite_after ring_dwrite_before
ring_dwrite_after ring_dread_before ring_dread_after ring_drains ring_marker_waits
rx_requested rx_posted event_posted response_posted event_failure response_failure first_control_type""".split())


def startup_facts(rows):
    bound, phys, netdevs = _match(rb"DRIVER_OBJECTS bound=([01]) phys=(0|[1-9][0-9]*) netdevs=(0|[1-9][0-9]*)", rows[0])
    facts = dict(bound=bool(int(bound)), phys=int(phys), netdevs=int(netdevs))
    if rows[1:] == [b"STARTUP unavailable"]:
        return dict(facts, available=False)
    if len(rows) < 2:
        raise ValueError("missing startup history")
    overflow, count = _match(rb"STARTUP overflow=([01]) count=(0|[1-9][0-9]?)", rows[1])
    count = int(count)
    if count > 64 or count != len(rows) - 2 or (overflow == b"1" and count != 64):
        raise ValueError("inconsistent startup event count")
    events = []
    for row in rows[2:]:
        stage, rc = _match(rb"DRIVER_STEP ([a-z_]+) (0|-?[1-9][0-9]{0,9})", row)
        name, value = stage.decode(), int(rc)
        if name not in _STEPS or not -(2**31) <= value < 2**31:
            raise ValueError("unknown startup event or invalid return code")
        events.append(dict(stage=name, rc=value))
    return dict(facts, available=True, overflow=bool(int(overflow)), events=events)


def _station(rows):
    if len(rows) > 6:
        startup_facts(rows[6:])
    if len(rows) < 6:
        raise ValueError("incomplete station report")
    rc, = _match(rb"MODULES load_rc=(0|[1-9][0-9]{0,2}) core=[01] wcc=[01]", rows[1])
    node, descriptor = _match(rb"WAKE of=(unobserved|g0q_rc0|other) descriptor=(unmeasured|present|absent) "
                              rb"policy=(?:enabled|disabled|unmeasured) named_irq_rows=(?:0|[1-9][0-9]*|unmeasured)", rows[2])
    firmware, = _match(rb"FIRMWARE cached_id=(unobserved|different_id|matches_fyg8)", rows[3])
    clm, = _match(rb"CLM external_upload=(unobserved|unavailable|acknowledged)", rows[4])
    result, = _match(rb"STATION result=(loader_error|not_observed|managed_interface)", rows[5])
    if int(rc) > 255 or (rc != b"0") != (result == b"loader_error"):
        raise ValueError("station result differs from the module-loader status")
    if (node == b"unobserved") != (descriptor == b"unmeasured"):
        raise ValueError("wake descriptor differs from the node observation")
    if result != b"managed_interface" and (firmware, clm) != (b"unobserved", b"unobserved"):
        raise ValueError("firmware observations require a managed interface")
    return result


def _link(rows, first_station_result):
    if len(rows) != 5:
        raise ValueError("incomplete geometry-capable link report")
    state, rc, associated, addr = _match(
        rb"LINK result=(observed|profile_absent|interface_unavailable) "
        rb"ifup_rc=(unrun|0|[1-9][0-9]{0,2}) associated=([01]) ipv4=([01])", rows[1])
    route, = _match(rb"IPV4_ROUTE main_default_on_wlan0=(present|absent|unobserved)", rows[2])
    method, = _match(rb"SUPPLICANT personal_akm=(wpa2_psk|sae|unclassified|unobserved|not_completed)", rows[3])
    if state == b"observed":
        if first_station_result != b"managed_interface":
            raise ValueError("first link observation requires a managed interface")
        if rc == b"unrun" or int(rc) > 255:
            raise ValueError("missing or invalid ifup status")
    elif (rc, associated, addr, route, method) != (b"unrun", b"0", b"0", b"unobserved", b"unobserved"):
        raise ValueError("link fields differ from the unavailable observation")
    if rows[4] == b"SIGNAL_POLL unobserved":
        return
    freq = rb"([1-9][0-9]{3,4})"
    primary, width, center, second = _match(
        rb"SIGNAL_POLL primary_mhz=" + freq + rb" width_mhz=(20|40|80|80\+80|160) center1_mhz=" +
        freq + rb" center2_mhz=(none|[1-9][0-9]{3,4})", rows[4])
    # A completed status can still have a missing or duplicated key_mgmt field.
    if associated != b"1" or method == b"not_completed":
        raise ValueError("channel without a bracketed connection")
    split = width == b"80+80"
    if split != (second != b"none") or (split and abs(int(second) - int(center)) <= 80):
        raise ValueError("invalid secondary segment")
    span = 80 if split else int(width)
    offset = abs(int(primary) - int(center))
    if (span == 20 and offset != 0) or (span > 20 and (offset >= span // 2 or offset % 20 != 10)):
        raise ValueError("invalid primary-to-center offset")


def check_station_reports(early, early_exit, station, station_exit, link, link_exit, expected_boot=None):
    """Check a common boot and current producer layout. Negative observations are valid."""
    rows, early_digest, boot = _canonical(early, early_exit, b"REPORT_SHA256", expected_boot)
    if any(row.startswith(b"BOOT ") for row in rows[1:]):
        raise ValueError("multiple early boot records")
    _check_samples(rows)
    station_rows, station_digest, _ = _canonical(station, station_exit, b"STATION_SHA256", boot)
    result = _station(station_rows)
    link_rows, link_digest, _ = _canonical(link, link_exit, b"LINK_SHA256", boot)
    _link(link_rows, result)
    return early_digest, station_digest, link_digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("early", "station", "link"):
        parser.add_argument(name, type=Path)
        parser.add_argument(f"--{name}-ssh-exit", type=int, required=True)
    parser.add_argument("--expected-boot")
    args = parser.parse_args()
    try:
        early, station, link = check_station_reports(
            _read_capture(args.early), args.early_ssh_exit, _read_capture(args.station),
            args.station_ssh_exit, _read_capture(args.link), args.link_ssh_exit, args.expected_boot)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"same_boot=1 early_sha256={early} station_sha256={station} link_sha256={link}")


if __name__ == "__main__":
    main()
