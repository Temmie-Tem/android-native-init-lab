"""S22+ private station: verify the four reports before one USB return request."""
import hashlib
import re


# Immutable approval order: original 2 s measurement, then the conditional 6 s comparison.
MAC_TRIALS = {
    '165b78e06867d38b8303a7e6c3900a46ba96ea7d76da50f11a9159f3b44b6a28':
        'c904c190bcadfa30e16c8412099b6bae5a2fe26a3c0bf91a1540778ba8ad3ab3',
    '55b19fb22b8289e7198183e67c6d58b5953bc10f3f597393223badcaecb81c38':
        'd0d165a726f245454c5ad0fc7bd8acaa6d8b55b3c02e6acd5c2425a6c83e1075',
}
RING_TRIALS = {
    '15c43226f2862114a46c2f4e64ecaa4a0b8be94cb7dd8c05b22d5540fbe12697':
        '94d45113456b8db6c10cf2cae0f2453f1320560dd4adabe53ec76443c3961922',
}
INTERNET_START = 1796081501
INTERNET_END = 1796167901
INTERNET_TRIALS = {
    '030f63fdf39adcb13aaf554bf42a90a82f61b3be96c085369a82084d89aba974':
        'b07917e204ead4413844aabfcc15039e4185974e836c6e64159951a4a23e89a0',
}
STATION_TRIALS = MAC_TRIALS | RING_TRIALS | INTERNET_TRIALS


def cycle_admission_pin(root, qualification):
    """Name one candidate declaration by its qualification digest."""
    from pathlib import Path
    from s22plus_native_records_v3 import pin, require
    require(type(qualification) is str and re.fullmatch('[0-9a-f]{64}', qualification),
            'invalid cycle qualification digest')
    path = Path(root) / 'workspace/public/src/device-action/bindings' / ('s22plus_wifi_cycle_' + qualification + '.json')
    require(path.is_file() and path.resolve() == path, 'unqualified Wi-Fi station: missing reviewed cycle admission')
    return pin(path)


def cycle_admission(root, qualification, *, receipt=None):
    from pathlib import Path
    import s22plus_mainline_profile_v1 as profile
    from s22plus_native_records_v3 import pin, read, require, verify
    current = cycle_admission_pin(root, qualification)
    require(receipt is None or current == receipt, 'Wi-Fi cycle admission changed')
    row = read(verify(current))
    require(set(row) == {'schema', 'qualification', 'ap', 'previous', 'scope_sha256', 'reviewer',
                         'verdict', 'change', 'evidence'} and row['schema'] == 's22plus-wifi-cycle-admission-v1'
            and row['qualification'] == qualification and row['verdict'] == 'PASS_GO'
            and isinstance(row['reviewer'], str) and row['reviewer'].strip()
            and row['change'] in ('observation', 'buffer-posting', 'response-dispatch')
            and all(type(row[k]) is str and re.fullmatch('[0-9a-f]{64}', row[k])
                    for k in ('ap', 'previous', 'evidence'))
            and row['scope_sha256'] == pin(Path(root) / profile.STATION_POLICY)['sha256'],
            'Wi-Fi cycle admission differs')
    return row


def station_ap(root, qualification):
    if qualification in STATION_TRIALS:
        return STATION_TRIALS[qualification]
    return cycle_admission(root, qualification)['ap']


READS = ('wifi-enumeration', 'wifi-station', 'wifi-link', 'wifi-traffic')


def classify_station(early, station, link, traffic, *, require_startup=False, internet=False):
    from mainline.s22plus_wifi_h0 import station_report
    import s22plus_mainline_profile_v1 as profile
    from s22plus_native_records_v3 import require

    station_report.check_station_reports(early, 0, station, 0, link, 0)
    boot = early.splitlines()[0][5:].decode()
    rows, _, _ = station_report._canonical(traffic, 0, b'TRAFFIC_SHA256', boot)
    require(len(rows) == (3 if internet else 2), 'unexpected traffic report length')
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
    if internet:
        result = re.fullmatch(rb'INTERNET dns=(unrun|unattributed|answer|unexpected|failed) '
                              rb'https=(unrun|unattributed|reply|tcp_failed|tls_failed|http_failed|timeout)', rows[2])
        require(result is not None, 'invalid Internet report')
        dns, https = (field.decode() for field in result.groups())
        if dns in ('unrun', 'unattributed') or https in ('unrun', 'unattributed'):
            require(dns == https and (dns != 'unrun' or echo != 'reply') and
                    (dns != 'unattributed' or echo in ('unattributed', 'reply')),
                    'inconsistent skipped Internet probe')
        else:
            require(matched and echo == 'reply', 'Internet observation lacks a bracketed station')
        details.update(dns=dns, https=https)
        if https == 'reply':
            outcome = 'TARGET_WIFI_DNS_AND_HTTPS' if dns == 'answer' else 'TARGET_WIFI_HTTPS_FIXED_ADDRESS'

    station_rows = station.splitlines()[1:-1]
    if require_startup or len(station_rows) > 5:
        require(len(station_rows) > 5, 'missing station startup snapshot')
        details['driver_startup'] = station_report.startup_facts(station_rows[5:])
        details['first_station'] = station_rows[4].decode().removeprefix('STATION result=')
        details['first_link_unavailable'] = (link.splitlines()[1] ==
            b'LINK result=interface_unavailable ifup_rc=unrun associated=0 ipv4=0')
    return dict(status=profile.STATION_STATUS, outcome=outcome, matched=matched, gateway_echo=echo,
                report_hashes=hashes, receipt=receipt, **details)


def finished_probe(history):
    """Only the latest probe can establish that the sampled attempt finished."""
    if history.get('available') is not True or history.get('overflow') is not False:
        return False
    events = history.get('events', [])
    start = next((i for i in range(len(events)-1, -1, -1) if events[i]['stage'] == 'probe_enter'), None)
    if start is None or events[start]['rc'] != 0:
        return False
    # Firmware request submission can return after its asynchronous callback.
    tail = [row for row in events[start+1:] if row['stage'] != 'fw_request_rc']
    if not tail:
        return False
    last = tail[-1]
    return ((last['stage'] == 'bus_attach' and last['rc'] == 0) or
            (last['stage'] in ('probe_failed', 'setup_failed') and last['rc'] < 0))


def timeout_comparison_allowed(proof):
    """Only a single submitted initial MAC request with an expired 2 s wait."""
    history = proof.get('driver_startup', {})
    if (proof.get('outcome') != 'TARGET_WIFI_UNCONFIRMED' or proof.get('matched') is not False
            or proof.get('gateway_echo') != 'unrun' or not history.get('available')
            or history.get('overflow') is not False or history.get('bound') is not False
            or history.get('phys') != 0 or history.get('netdevs') != 0
            or proof.get('first_station') != 'not_observed' or proof.get('first_link_unavailable') is not True):
        return False
    events = [(row['stage'], row['rc']) for row in history['events']]
    # Firmware loading is asynchronous. The submission return can precede
    # or follow the callback, but only after OTP and only once.
    if events.count(('fw_request_rc', 0)) != 1 or ('otp', 0) not in events:
        return False
    if events.index(('fw_request_rc', 0)) <= events.index(('otp', 0)):
        return False
    events.remove(('fw_request_rc', 0))
    prefix = [('probe_enter', 0), ('chip_attach', 0)]
    if events[2:3] == [('hostwake_required', 0)]:
        prefix.append(('hostwake_required', 0))
    prefix.extend((name, 0) for name in ('hostwake', 'otp', 'fw_files_cb', 'raminfo', 'cpu_release',
                  'shared_info', 'fw_boot', 'completion_mode', 'rings', 'scratch', 'pci_irq', 'bus_preinit'))
    if events[:len(prefix)] != prefix:
        return False
    mac = events[len(prefix):]
    if len(mac) != 10 or mac[0] not in (('mac_get', 0), ('mac_set', 0)):
        return False
    return (mac[1:3] == [('mac_submit', 0), ('mac_wait_ms', 2000)]
            and mac[3][0] == 'mac_irq_delta' and mac[3][1] >= 0
            and mac[4][0] == 'mac_cpl_delta' and mac[4][1] >= 0
            and mac[5:] == [('mac_wait_done', -110), (mac[0][0] + '_rc', -5),
                            ('fw_control', -5), ('bus_attach', -5), ('setup_failed', -5)])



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
