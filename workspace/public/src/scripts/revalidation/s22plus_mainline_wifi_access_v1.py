"""Bounded acquisition and raw rederivation of the exact S22+ PCI enumeration reports."""
import json
import re
import shlex
import time

import device_action_raw_capture_v1 as raw
import s22plus_mainline_access_v1 as access
import s22plus_mainline_profile_v1 as profile
from mainline.s22plus_wifi_h0 import enumeration_report as reports
from s22plus_native_records_v3 import clock, pin, publish, read, require, verify

COMMANDS = ('wifi-enumeration', 'wifi-enumeration-late', 'wifi-enumeration')
MAX_ATTEMPTS = 48


def classify(early, late, repeated):
    require(early == repeated, 'early report changed on readback')
    early_hash, late_hash = reports.check_pair(early, 0, late, 0)
    snapshot, = [line for line in late.splitlines() if line.startswith(b'rc=')]
    fields = {}
    for k, v in re.findall(rb'(?:^| )(\w+)=(\S+)', snapshot):
        require(k not in fields, 'duplicate PCI report field')
        fields[k] = v
    root = (fields[b'rc'] == fields[b'bridges'] == b'1' and fields[b'root_identity'] == b'matched'
            and fields[b'root_header'] == b'17cb:0110')
    endpoint = (root and fields[b'matches'] == b'1' and fields[b'endpoint_header'] == b'14e4:4441'
                and fields[b'live'] == b'headers_match' and fields[b'state'] == b'enumerated_unbound'
                and fields[b'binding'] == b'unbound')
    root_only = (root and fields[b'endpoint_header'] == b'unobserved' and fields[b'state'] == b'endpoint_unobserved'
                 and fields[b'matches'] == b'0' and fields[b'binding'] == b'none' and fields[b'live'] == b'unobserved')
    outcome = 'both_headers' if endpoint else 'root_only' if root_only else 'no_confirmed_pair'
    return dict(status=profile.WIFI_STATUS, enumeration=outcome, early_sha256=early_hash, late_sha256=late_hash)


def commands_for(image):
    if profile.station_board(image):
        from s22plus_mainline_wifi_station_v1 import READS
        return READS
    return COMMANDS


def read_budget(image):
    return 120 if profile.station_board(image) else MAX_ATTEMPTS


def ssh_command(image, manifest, endpoint_path, command, deadline):
    is_ack = profile.station_board(image) and re.fullmatch(r'wifi-return [0-9a-f]{64}', command) is not None
    require(command in commands_for(image) or is_ack, 'unselected Wi-Fi SSH command')
    known = verify(manifest['known'])
    client = verify(manifest['client'])
    ssh = verify(manifest['ssh'], maximum=32 << 20)
    proxy = shlex.join(['/usr/bin/python3', '-I', str(profile.ROOT / profile.WIFI_PROXY),
                        str(endpoint_path), image['qualification']['path'], str(deadline)])
    return [str(ssh), '-F', '/dev/null', '-T', '-i', str(client), '-o', 'IdentitiesOnly=yes',
            '-o', 'IdentityAgent=none', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UpdateHostKeys=no', '-o', 'GlobalKnownHostsFile=/dev/null', '-o', f'UserKnownHostsFile={known}',
            '-o', 'HostKeyAlias=g0q-report-vm', '-o', 'ClearAllForwardings=yes', '-o', 'ProxyUseFdpass=yes',
            '-o', f'ProxyCommand={proxy}', '-o', 'ConnectionAttempts=1', '-o', 'ConnectTimeout=6',
            'probe@' + manifest['network']['device_ip'], command]


def command_result(handle):
    require(not handle.timed_out and not handle.output_exceeded and handle.producer_error_type is None,
            'incomplete Wi-Fi SSH capture')
    body = raw.read_stdout(handle, maximum=reports.MAX_REPORT_BYTES)
    if handle.returncode == 75 and not body and not raw.read_stderr(handle, maximum=4096):
        return None
    raw.require_success(handle)
    return body


def rederive(adapter, request):
    manifest = profile.image_binding(request['N'])
    folder = adapter.folder(profile.SELECTION)
    window = read(folder / 'window.json')
    require(window == access.window_for(adapter, request), 'Wi-Fi report outside original operation')
    endpoint = read(folder / 'endpoint.json')
    plan = adapter.configuration(request)['mainline_access']
    require(read(folder / 'network-intent.json') == dict(plan=plan, endpoint=endpoint), 'Wi-Fi network intent differs')
    access.direct_route(raw.load_handle(folder / 'route.capture.json'), manifest, endpoint)
    record = read(folder / 'acquisition.json')
    require(record['window'] == pin(folder / 'window.json') and record['endpoint'] == pin(folder / 'endpoint.json')
            and window['opened_ns'] <= record['started_ns'] < record['finished_ns'] < window['deadline_ns']
            and len(record['attempts']) == len(commands_for(request['N'])), 'Wi-Fi acquisition binding differs')
    bodies = []
    previous = record['started_ns']
    for index, count in enumerate(record['attempts']):
        require(type(count) is int and 1 <= count <= read_budget(request['N']), 'invalid Wi-Fi read count')
        for attempt in range(1, count + 1):
            label = f'ssh-{index}-{attempt}'
            times = {}
            for phase in ('before', 'after'):
                cap = raw.load_handle(folder / f'{label}-{phase}.capture.json')
                require(access.endpoint(cap, manifest) == endpoint, 'Wi-Fi USB identity differs')
                lines = raw.read_stdout(cap, maximum=access.MAX_SYSFS).splitlines()
                times[phase] = (json.loads(lines[0])['boottime_ns'], json.loads(lines[-1])['boottime_ns'])
            intent_path = folder / (label + '-intent.json')
            intent = read(intent_path)
            done = read(folder / (label + '-done.json'))
            actual = raw.load_handle(folder / (label + '.capture.json'))
            argv = ssh_command(request['N'], manifest, folder / 'endpoint.json', commands_for(request['N'])[index], window['deadline_ns'])
            require(intent == dict(argv=argv, executable=manifest['ssh'], window=record['window'],
                                   endpoint=record['endpoint'], opened_ns=intent['opened_ns'])
                    and done == dict(intent=pin(intent_path), capture=pin(actual.receipt_path), returned_ns=done['returned_ns']),
                    'Wi-Fi SSH command or capture binding differs')
            a, b = times['before']
            c, e = times['after']
            require(previous <= a <= b <= intent['opened_ns'] < done['returned_ns'] <= c <= e <= record['finished_ns'],
                    'Wi-Fi USB and SSH records are outside their ordered brackets')
            previous = e
            body = command_result(actual)
            require((body is not None) == (attempt == count), 'unexpected Wi-Fi read sequence')
        bodies.append(body)
    if profile.station_board(request['N']):
        from s22plus_mainline_wifi_station_v1 import INTERNET_TRIALS, classify_station
        proof = classify_station(*bodies, require_startup=True,
                                 internet=request['N']['qualification']['sha256'] in INTERNET_TRIALS)
    else:
        proof = classify(*bodies)
    return dict(action=profile.SELECTION, proof=proof, acquisition=pin(folder / 'acquisition.json'),
                window=record['window'], endpoint=record['endpoint'])


def observe(adapter, request, guard):
    manifest = profile.image_binding(request['N'])
    plan = adapter.configuration(request)['mainline_access']
    folder = adapter.folder(profile.SELECTION, create=True)
    window = access.window_for(adapter, request)
    window_ref = publish(folder / 'window.json', window)
    deadline = window['deadline_ns']

    def bounded_guard():
        guard()
        require(clock() < deadline, 'Wi-Fi acquisition deadline reached')

    found = access.poll_endpoint(folder, manifest, deadline, bounded_guard)
    found = access.configure(plan, manifest, found, folder, bounded_guard, deadline_ns=deadline)
    started = clock()
    counts = []
    for index, command in enumerate(commands_for(request['N'])):
        argv = ssh_command(request['N'], manifest, folder / 'endpoint.json', command, deadline)
        for attempt in range(1, read_budget(request['N']) + 1):
            bounded_guard()
            label = f'ssh-{index}-{attempt}'
            before = access.capture_endpoint(folder, label + '-before')
            require(access.endpoint(before, manifest) == found, 'USB interface changed before Wi-Fi read')
            intent = publish(folder / (label + '-intent.json'), dict(argv=argv, executable=manifest['ssh'],
                             window=window_ref, endpoint=pin(folder / 'endpoint.json'), opened_ns=clock()))
            h = raw.acquire_command(argv, folder, label, timeout=10, stdout_maximum=reports.MAX_REPORT_BYTES,
                                    stderr_maximum=4096, start_new_session=True, boottime_deadline_ns=deadline,
                                    before_spawn=bounded_guard)
            publish(folder / (label + '-done.json'), dict(intent=intent, capture=pin(h.receipt_path), returned_ns=clock()))
            after = access.capture_endpoint(folder, label + '-after')
            require(access.endpoint(after, manifest) == found, 'USB interface changed during Wi-Fi read')
            if command_result(h) is not None:
                counts.append(attempt)
                break
            time.sleep(2)
        else:
            raise ValueError('Wi-Fi report not published within its read budget')
    ended = clock()
    require(ended < deadline, 'Wi-Fi reports arrived after the window')
    publish(folder / 'acquisition.json', dict(window=window_ref, endpoint=pin(folder / 'endpoint.json'),
            attempts=counts, started_ns=started, finished_ns=ended))
    value = rederive(adapter, request)
    publish(folder / 'result.json', value)
    if profile.station_board(request['N']):
        from s22plus_mainline_wifi_station_v1 import acknowledge
        acknowledge(adapter, request, folder, request['N'], manifest, found, window_ref, value, bounded_guard)
    return value
