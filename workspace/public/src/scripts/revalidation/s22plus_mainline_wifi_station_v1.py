"""S22+ private station: verify the four reports before one USB return request."""
import hashlib
import re


STATION_AP = 'c398b74e34412a73510b64a01e39daf893015e521aea1af109466d9730bb250e'
STATION_QUALIFICATION = 'f7ea249330d82566230bd922b51fa6501ab9c3ca8659b894a45015c7c3df5523'
READS = ('wifi-enumeration', 'wifi-station', 'wifi-link', 'wifi-traffic')


def classify_station(early, station, link, traffic, *, require_startup=False):
    from mainline.s22plus_wifi_h0 import station_report
    import s22plus_mainline_profile_v1 as profile
    from s22plus_native_records_v3 import require

    station_report.check_station_reports(early, 0, station, 0, link, 0)
    boot = early.splitlines()[0][5:].decode()
    rows, _, _ = station_report._canonical(traffic, 0, b'TRAFFIC_SHA256', boot)
    require(len(rows) == 2, 'unexpected traffic report length')
    match = re.fullmatch(rb'TRAFFIC target=(matched|unconfirmed) gateway_echo=(unrun|reply|no_reply|unattributed)', rows[1])
    require(match is not None, 'unexpected traffic report fields')
    matched = match[1] == b'matched'
    echo = match[2].decode()
    require((matched and echo != 'unattributed') or (not matched and echo in ('unrun', 'unattributed')), 'traffic without a matching station')
    outcome = 'TARGET_WIFI_GATEWAY_ROUND_TRIP' if echo == 'reply' else (
        'TARGET_WIFI_ASSOCIATED' if matched else 'TARGET_WIFI_UNCONFIRMED')
    hashes = [hashlib.sha256(buf).hexdigest() for buf in (early, station, link, traffic)]
    receipt = hashlib.sha256(('\n'.join(hashes) + '\n').encode()).hexdigest()
    details = {}
    station_rows = station.splitlines()[1:-1]
    if require_startup or len(station_rows) > 5:
        require(len(station_rows) > 5, 'missing station startup snapshot')
        details['driver_startup'] = station_report.startup_facts(station_rows[5:])
    return dict(status=profile.STATION_STATUS, outcome=outcome, matched=matched, gateway_echo=echo,
                report_hashes=hashes, receipt=receipt, **details)


def acknowledge(adapter, request, folder, image, manifest, endpoint, window_ref, result, guard):
    import device_action_raw_capture_v1 as raw
    import s22plus_mainline_access_v1 as access
    from s22plus_mainline_wifi_access_v1 import ssh_command
    from s22plus_native_records_v3 import clock, pin, publish, read, require, verify

    from consumed_candidate_registry_v1 import require_f1_owner
    from s22plus_native_session_v3 import Session

    def effect_guard():
        guard()
        session = Session(adapter.root, adapter.directory, adapter)
        require(session.request == request and session.consumed() is not None, 'station owner was not consumed')
        require_f1_owner(adapter.root, adapter.directory, session.binding)

    deadline = read(verify(window_ref))['deadline_ns']
    effect_guard()
    before = access.capture_endpoint(folder, 'return-before')
    require(access.endpoint(before, manifest) == endpoint, 'USB station changed before return request')
    argv = ssh_command(image, manifest, folder/'endpoint.json', 'wifi-return ' + result['proof']['receipt'], deadline)
    # Exclusive publication consumes the single command even on SSH disconnect.
    intent = publish(folder/'return-intent.json', dict(window=window_ref, result=pin(folder/'result.json'),
                     endpoint=pin(folder/'endpoint.json'), argv=argv, opened_ns=clock()))
    h = raw.acquire_command(argv, folder, 'return-command', timeout=10, stdout_maximum=4096,
                            stderr_maximum=4096, start_new_session=True, boottime_deadline_ns=deadline,
                            before_spawn=effect_guard)
    publish(folder/'return-command-result.json', dict(intent=intent, capture=pin(h.receipt_path)))
