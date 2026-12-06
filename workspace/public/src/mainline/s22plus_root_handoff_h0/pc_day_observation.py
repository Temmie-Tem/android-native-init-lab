"""Day-trial observations. No device access or permission to dispatch a trial."""
from dataclasses import dataclass
from . import apt_wire as wire
from .pc_service_hold import battery_values

MINUTES = 24 * 60
CHECKPOINTS = (60, 240, 720, MINUTES)


@dataclass(frozen=True)
class ServiceIdentity:
    boot: bytes
    task: bytes
    tree: bytes
    content: bytes
    inode: int


def power_frame(raw, key, identity, slot, calibration, *, parked=False):
    """Validate the complete authenticated service request before interpreting power."""
    verb, boot, nonce, task, data = wire.request(key, raw, day_power=True,watch_rehearsal=parked)
    if (verb, boot, task) != (wire.HTTP, identity.boot, identity.task):
        raise ValueError('wrong service owner')
    stamp, tree, content, uid, gid, inode = wire.WEB.unpack_from(data)
    if (tree, content, uid, gid, inode) != (identity.tree, identity.content, 33, 33, identity.inode):
        raise ValueError('wrong installed service identity')
    if parked:
        if slot!=1 or len(data)!=wire.WEB.size+wire.DAY_LINE_BYTES+8 or not data.endswith(b'PARKRO01'):
            raise ValueError('missing short rehearsal park marker')
        data=data[:-8]
    field = data[wire.WEB.size:]
    line, sep, zeros = field.partition(b'\n')
    if not sep or any(zeros) or not 0 <= slot <= MINUTES:
        raise ValueError('invalid day sample field')
    parts = line.split(b' ')
    if len(parts) < 2:
        raise ValueError('missing day sample data')
    kind, *fields = parts
    # The producer uses decimal snprintf without padding, signs only on negatives.
    values = list(map(int, fields))
    if fields != [str(i).encode('ascii') for i in values] or values[0] != slot:
        raise ValueError('invalid day sample ordinal or encoding')
    if kind == b'POWER-ERROR' and len(values) == 3:
        _, stage, error = values
        if not 0 <= stage <= 6 or not -4095 <= error < 0:
            raise ValueError('invalid power error')
        power = dict(status='UNAVAILABLE', stage=stage, errno=error)
    elif kind == b'POWER' and len(values) == 8:
        _, begun, end, processed, deci, soc, voltage, current = values
        if not (60_000 <= begun <= 86_550_000 and begun <= end <= stamp and
                end - begun <= 3000 and stamp - end <= 3000 and
                calibration.get(processed) == deci and
                all(0 <= word <= 65535 for word in (soc, voltage, current))):
            raise ValueError('stale or invalid battery telemetry')
        power = battery_values(begun, end, processed, deci, soc, voltage, current)
    else:
        raise ValueError('unrecognized power sample')
    return stamp, nonce, power


def checkpoint(samples, minute):
    """Summarize only a complete elapsed interval, keeping SSH misses visible."""
    if minute not in CHECKPOINTS or len(samples) != minute + 1:
        raise ValueError('incomplete checkpoint')
    first = samples[0]
    last = samples[-1]
    for i, row in enumerate(samples):
        if (row['slot'] != i or row['power']['status'] != 'OBSERVED' or
                row['ssh'] not in ('verified', 'timeout', 'connect_failed') or row['http'] != 'verified'):
            raise ValueError('unverified sample')
        if i and not (55_000 <= row['guest_ms'] - samples[i-1]['guest_ms'] <= 65_000 and
                      samples[i-1]['host_ns'] < row['host_ns']):
            raise ValueError('invalid clock progression')
    guest_span_ms = last['guest_ms'] - first['guest_ms']
    host_span_ns = last['host_ns'] - first['host_ns']
    elapsed_proved = guest_span_ms >= minute * 60_000 and host_span_ns >= minute * 60_000_000_000
    temps = [r['power']['battery_deci_c'] for r in samples]
    soc = [r['power']['soc_permille'] for r in samples]
    currents = [r['power']['current_ua'] for r in samples]
    return dict(hours=minute//60, host_span_ns=host_span_ns, guest_span_ms=guest_span_ms,
                elapsed_proved=elapsed_proved, samples=len(samples), http_ok=len(samples),
                ssh_ok=sum(r['ssh']=='verified' for r in samples),
                ssh_timeout_slots=[r['slot'] for r in samples if r['ssh']=='timeout'],
                ssh_connect_failed_slots=[r['slot'] for r in samples if r['ssh']=='connect_failed'],
                battery_deci_c=dict(first=temps[0], last=temps[-1], low=min(temps), high=max(temps)),
                soc_permille=dict(first=soc[0], last=soc[-1]),
                net_current_ua=dict(low=min(currents), high=max(currents),
                                    charging=sum(i>0 for i in currents), zero=currents.count(0),
                                    discharging=sum(i<0 for i in currents)))


def ssh_timeout(folder):
    """Admit the empty, timed-out process capture seen after a pinned SSH attempt."""
    import device_action_raw_capture_v1 as raw
    from s22plus_native_records_v3 import read, verify
    receipt = read(folder / 'ssh-complete.json')['capture']
    path = verify(receipt)
    if path != folder / 'lan-ssh.capture.json':
        raise ValueError('wrong SSH capture')
    handle = raw.load_handle(path)
    if not (handle.timed_out and handle.returncode in (-15, 255) and
            not handle.producer_error_type and not handle.output_exceeded and
            raw.read_stdout(handle, maximum=2048) == b'' and
            raw.read_stderr(handle, maximum=2048) == b''):
        raise ValueError('SSH failure outside the admitted timeout')
    return 'timeout'


class DaySeries:
    """Collect authenticated in-order observations within bounded receive windows."""

    def __init__(self, identity, key, calibration):
        self.identity = identity
        self.key = key
        self.calibration = calibration
        self.samples = []
        self.seen = set()
        self.stopped = False

    def sample(self, raw, arrival_ns, verify_services):
        if self.stopped:
            raise ValueError('series already stopped')
        self.stopped = True
        slot = len(self.samples)
        stamp, nonce, power = power_frame(raw, self.key, self.identity, slot, self.calibration)
        if nonce in self.seen or arrival_ns < 0:
            raise ValueError('repeated challenge or invalid receipt time')
        if slot == 0:
            if not 60_000 <= stamp <= 86_556_000:
                raise ValueError('late first sample')
        else:
            previous = self.samples[-1]
            if not (55_000 <= stamp - previous['guest_ms'] <= 65_000 and
                    0 < arrival_ns - previous['host_ns'] <= 75_000_000_000):
                raise ValueError('observation gap')
        self.seen.add(nonce)
        row = dict(slot=slot, guest_ms=stamp, host_ns=arrival_ns, power=power)
        if power['status'] != 'OBSERVED':
            self.samples.append(row)
            return b'D', None
        http, ssh = verify_services(slot, nonce)
        if http != 'verified' or ssh not in ('verified', 'timeout', 'connect_failed'):
            raise ValueError('unexpected service observation')
        row.update(http=http, ssh=ssh)
        self.samples.append(row)
        summary = checkpoint(self.samples, slot) if slot in CHECKPOINTS else None
        self.stopped = slot == MINUTES
        return b'S', summary


def collect(folder, receive, reply, guard, bound, plan, value, boot, station, tree, block, app, expected, medium, key, task, *, rehearsal=False):
    """Read the day-format exchange and preserve actual HTTP, SSH and battery evidence."""
    import device_action_raw_capture_v1 as raw_capture
    from s22plus_native_records_v3 import clock, publish, read, require, verify
    from .apt_http import get_once, verify_response
    from .local_service_reboot import ssh_read

    identity = ServiceIdentity(boot, task, tree, app, value['init_inode'])
    table = dict(tuple(map(int, row.split())) for row in verify(value['power_calibration']).read_bytes().splitlines())
    require(len(table) == 13769, 'wrong calibration table')
    series = DaySeries(identity, key, table)
    while not series.stopped:
        slot = len(series.samples)
        name = f'service-{slot}'
        report, packet, who, _, data = receive(name, wire.HTTP)
        require(who == boot and report['station'] == station, 'foreign service observation')
        if rehearsal and slot==1 and len(data)==wire.WEB.size+wire.DAY_LINE_BYTES+8:
            stamp, nonce, power = power_frame(packet,key,identity,slot,table,parked=True)
            first, = series.samples
            require(first['ssh']=='verified' and nonce not in series.seen and power['status']=='OBSERVED' and
                    power['started_ms']<=205_000 and
                    55_000<=power['started_ms']-first['power']['started_ms']<=65_000 and 0<report['at']-first['host_ns']<=75_000_000_000,
                    'rehearsal samples or owner changed')
            return dict(status='AUTHENTICATED_REHEARSAL_PARK_MARKER', first=first,
                        park=dict(slot=slot,guest_ms=stamp,host_ns=report['at'],power=power),
                        clean_release_observed=False)
        if rehearsal:
            require(slot<2 and (slot==0 or b'POWER-ERROR' in data or
                    power_frame(packet,key,identity,slot,table)[2]['status']=='THERMAL_STOP'),
                    'unexpected rehearsal message')
        path = folder / f'sample-{slot}'
        deadline = min(bound, report['at'] + 24_000_000_000)
        def services(number, nonce):
            require(number == slot, 'unexpected slot')
            intent = dict(boot=boot.hex(), lease=station, sha256=app.hex())
            if guard:
                guard()
                path.mkdir(mode=0o700)
                publish(path/'http-get-intent.json', intent)
                get_once(plan, station, expected, min(deadline,clock()+8_000_000_000)/1e9, guard,
                         lambda record: publish(path/'http-response.json',record))
            require(read(path/'http-get-intent.json') == intent, 'different HTTP intent')
            captured = read(path/'http-response.json')
            require(captured['complete'] is True, 'incomplete HTTP capture')
            verify_response(bytes.fromhex(captured['raw']), expected)
            signed_line = data[wire.WEB.size:].rstrip(b'\0')
            def same_power(line):
                require(line == signed_line, 'SSH and authenticated power lines differ')
                return True
            try:
                host_key, finished, _ = ssh_read(path,plan,value['installed_ssh'],station,nonce,boot,expected,
                                   deadline,guard,power_decoder=same_power,record_transport_failure=True)
                ssh_status = 'verified' if host_key is not None else 'connect_failed'
            except raw_capture.RawCaptureError:
                ssh_status = ssh_timeout(path)
                finished = read(path/'ssh-complete.json')['finished_ns']
            require(report['at'] <= finished < deadline, 'SSH outside the slot')
            return 'verified', ssh_status
        ack, summary = series.sample(packet, report['at'], services)
        if rehearsal and slot==0 and (series.samples[-1].get('ssh')!='verified' or
                series.samples[-1]['power'].get('started_ms',0)>205_000):
            ack=b'D'
            series.stopped=True
        reply(name, report, packet, ack)
        if summary:
            out = folder / f"checkpoint-{summary['hours']}h.json"
            if guard:
                publish(out, summary)
            require(read(out) == summary, 'checkpoint differs from original observations')
    report, packet, who, _, data = receive('release', wire.RELEASE)
    require(who == boot and report['station'] == station, 'foreign release')
    wire.released(data, b'B', medium, block, app, tree, series.samples[-1]['guest_ms'], 0, before_ms=540_000 if rehearsal else 86_605_000)
    reply('release', report, packet, b'D')
    if rehearsal:
        return dict(status='NO_PROOF',samples=series.samples,clean_release_observed=True,
                    write_commands=0,write_blocks=0)
    return dict(samples=series.samples, completed_day=len(series.samples)==MINUTES+1 and
                summary is not None and summary['elapsed_proved'], write_commands=0,write_blocks=0)
