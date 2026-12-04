"""M2 per-link receipt collection and read-only revalidation inside a bound owner.

The caller supplies the verified original peer, image, handoff and witness
clock. This module does not acquire a transport, authorize a run or retry one.
"""
import ipaddress

from s22plus_native_records_v3 import SessionError, clock, pin, publish, read, require, verify
import s22plus_installed_lan_observation_v1 as ssh

if __package__:
    from . import m2_wire
    from ..s22plus_installed_network_h0 import lan
else:
    import m2_wire
    import lan


def binding(index, phase, frame, root, manifest, endpoint):
    name, channel = m2_wire.SLOTS[index]
    require(phase['phase'] == m2_wire.PHASE_NAMES[index + 1] and phase['status'] == 'OK'
            and phase['sha256'] == m2_wire.sha(frame).hex(), 'incorrect signed phase for slot')
    net = manifest['network']
    plan = manifest['lan_plan']
    usb = ipaddress.IPv4Interface(net['host_ip'] + '/' + net['netmask'])
    require(ipaddress.IPv4Address(net['device_ip']) in usb.network and
            plan['usb_network'] == str(usb.network) and plan['interface'] != endpoint['interface'] and
            plan['ifindex'] != endpoint['ifindex'] and not ipaddress.IPv4Interface(plan['host']).network.overlaps(usb.network),
            'overlapping M2 endpoints')
    for key in ('known', 'client'):
        receipt = manifest['lan_files'][key]
        require(str(verify(receipt, maximum=16 << 20)) == plan[key], 'unbound SSH identity file')
    facts = dict(root, challenge=m2_wire.challenge(name, frame), listening=True,
                 gateway=phase['gateway'], station=phase['station'])
    if channel == 'usb':
        require(not phase['usb_errno'] and phase['checks'] & m2_wire.CHK['usb_listener'], 'USB listener unproved')
        plan = dict(plan, host=str(usb), interface=endpoint['interface'], ifindex=endpoint['ifindex'])
        facts['station'] = net['device_ip']
    else:
        require(not phase['module_errno'] and phase['checks'] & m2_wire.CHK['lan_listener'], 'LAN listener unproved')
    return name, facts, dict(manifest, lan_plan=plan), lan.direct_route if channel == 'usb' else lan.direct


class SlotExpired(Exception):
    """The attempt clock elapsed. This does not extend the action window."""


def partial_captures(path):
    names = {'lan-route-intent.json', 'lan-connect-intent.json', 'lan-socket.json', 'lan-ssh-intent.json'}
    for command in ('lan-route', 'lan-ssh'):
        names.update(command + suffix for suffix in ('.capture.json', '.stdout.bin', '.stderr.bin'))
    files = sorted(p for p in path.iterdir() if p.name not in ('slot-expired.json', 'disposition.json'))
    require(all(p.name in names for p in files), 'unrecognized partial SSH capture')
    return [pin(p) for p in files]


def slot_outcome(path, facts, bound, direct, link, deadline, receipt_limit):
    expired = path/'slot-expired.json'
    if expired.exists():
        row = read(expired)
        require(row == dict(link=pin(link), challenge=facts['challenge'], deadline_ns=deadline,
                            captured=partial_captures(path), observed_ns=row['observed_ns']) and
                deadline <= row['observed_ns'] < receipt_limit, 'unbound or late M2 expiration')
        return False, expired, row['observed_ns']
    passed = ssh.outcome(path, facts, bound, deadline, direct=direct, link=link, receipt_limit=receipt_limit)
    done = path/'lan-done.json'
    finished = read(done)['finished_ns']
    return passed and finished < deadline, done, finished


def collect(folder, index, phase, frame, root, manifest, endpoint, deadline, owner_deadline, guard):
    name, facts, bound, direct = binding(index, phase, frame, root, manifest, endpoint)
    return collect_bound(folder, name, facts, bound, direct, deadline,
                         min(owner_deadline, deadline + 3_000_000_000), guard)


def collect_bound(folder, name, facts, bound, direct, deadline, receipt_limit, guard):
    path = folder/name
    path.mkdir(mode=0o700)
    link = folder/'link-complete.json'

    guard_failures = []
    def before():
        try:
            guard()
        except Exception as error:
            guard_failures.append(error)
            raise
        if clock() >= deadline:
            raise SlotExpired()

    guard()
    try:
        before()
        ssh.observe(path, facts, bound, deadline, before, direct=direct, link=link, bounded_proxy=True)
        if guard_failures:
            raise guard_failures[0]
    except (SlotExpired, SessionError) as error:
        if guard_failures:
            raise guard_failures[0]
        guard()
        if isinstance(error, SessionError) and str(error) not in ('LAN window expired', 'installed LAN observation expired'):
            raise
        now = clock()
        require(deadline <= now < receipt_limit, 'M2 cutoff outside its receipt window')
        publish(path/'slot-expired.json', dict(link=pin(link), challenge=facts['challenge'], deadline_ns=deadline,
                                              captured=partial_captures(path), observed_ns=now))
    passed, attempt, _ = slot_outcome(path, facts, bound, direct, link, deadline, receipt_limit)
    now = clock()
    require(now < receipt_limit, 'M2 receipt publication expired')
    publish(path/'disposition.json', dict(slot=name, status=2 if passed else 1,
            challenge=facts['challenge'], attempt=pin(attempt), peer_case=None, sealed_ns=now))


def rederive(folder, frames, phases, root, manifest, endpoint, witness_dispatch, late_ms, owner_deadline):
    """Derive all three dispositions from raw captures and the independently decoded phases."""
    require(0 < len(frames) == len(phases) <= 3 and
            all(p['status'] == 'OK' for p in phases[:-1]) and
            (len(frames) == 3 or phases[-1]['status'] != 'OK'), 'incomplete M2 phase chain')
    receipts = []
    previous = read(folder/'link-complete.json')['finished_ns']
    for i, (name, _) in enumerate(m2_wire.SLOTS):
        path = folder/name
        absent = folder/f'unattempted-{i}.json'
        if i < len(phases) and phases[i]['status'] == 'OK':
            frame, phase = frames[i], phases[i]
            _, facts, bound, direct = binding(i, phase, frame, root, manifest, endpoint)
            deadline = m2_wire.slot_deadline(owner_deadline, witness_dispatch, late_ms, phase['guest_ms'])
            receipt = path/'disposition.json'
            record = read(receipt)
            receipt_limit = min(owner_deadline, deadline + 3_000_000_000)
            passed, attempt, finished = slot_outcome(path, facts, bound, direct, folder/'link-complete.json',
                                                    deadline, receipt_limit)
            status = 2 if passed else 1
            start = path/'lan-route-intent.json'
            opened = read(start)['opened_ns'] if start.exists() else finished
            require(not absent.exists() and record == dict(slot=name, status=status, challenge=facts['challenge'],
                    attempt=pin(attempt), peer_case=None, sealed_ns=record['sealed_ns']) and
                    previous <= opened <= finished <= record['sealed_ns'] < receipt_limit,
                    'M2 receipt ownership, ordering or outcome differs')
        else:
            receipt = absent
            record = read(receipt)
            status = 0
            require(not path.exists() and record == dict(slot=name, status=0, sealed_ns=record['sealed_ns'])
                    and previous <= record['sealed_ns'] < owner_deadline, 'activity after a stopped M2 phase')
        previous = record['sealed_ns']
        receipts.append((status, bytes.fromhex(pin(receipt)['sha256'])))
    return receipts


def rederive_exchange(folder, frames, finish, final, module, post, witness, key, identity, boot_witness,
                      manifest, endpoint, witness_dispatch, late_ms, owner_deadline, cpu_proof):
    """Recompute the M2 result and early-return nonce without opening a connection."""
    import uuid
    from mainline.s22plus_root_handoff_h0 import post_wire, single_mount_intake
    from mainline.s22plus_canary_h0 import smp_wire

    handoff = single_mount_intake.derive(module, post, witness, key, identity, boot_witness)
    require(handoff['installed_pid1'] and handoff['load_errno'] == handoff['read_errno'] == 0
            and cpu_proof['stable_eight'], 'M2 lacks its admitted root or CPU witness')
    _, _, _, dev, inode, exe, _ = post_wire.FORMAT.unpack_from(post, 136)
    root = dict(boot=str(uuid.UUID(bytes=boot_witness.boot_id)), device=dev, inode=inode, exe=exe)
    require(0 < len(frames) <= len(m2_wire.SLOTS), 'unexpected M2 phase count')
    chain = handoff['control_nonce']
    after = handoff['post_uptime_ms']
    phases = []
    for i, frame in enumerate(frames, 1):
        phase = m2_wire.phase_frame(frame, witness, key, identity, predecessor=chain, expected=i, after_ms=after)
        chain = phase.pop('chain')
        after = phase['guest_ms']
        phases.append(phase)
    receipts = rederive(folder, frames, phases, root, manifest, endpoint, witness_dispatch, late_ms, owner_deadline)
    require(finish == m2_wire.finish_frame(frames[-1], receipts, key, identity),
            'M2 finish does not match independently verified slot captures')
    result = m2_wire.final_record(final, finish, frames[-1], witness, key, identity, phases)
    for phase, slot, cutoff in zip(phases, result['slots'], ('lan1', 'usb', 'lan2')):
        if slot['opened']:
            require(phase['guest_ms'] <= slot['open_ms'] <= slot['close_ms'] <= phase['guest_ms'] + 15000
                    and slot['close_ms'] < m2_wire.DEADLINES[cutoff], 'M2 slot outside its phase window')
    if len(phases) == 3 and phases[2]['status'] == 'OK' and result['slots'][1]['opened']:
        require(result['slots'][1]['close_ms'] <= phases[2]['reassoc_ms'], 'WLAN reconnect overlaps USB outage slot')
    chain = m2_wire.chain(m2_wire.chain(chain, finish), final)
    return result, smp_wire.return_digest(chain, cpu_proof)


def finish_once(client, folder, finish, receipts, deadline, guard):
    """On the original stream, durably consume one finish before sending it."""
    import device_action_raw_capture_v1 as raw
    from s22plus_mainline_ufs_access_v1 import capture_frame
    require(len(finish) == m2_wire.FINISH and len(receipts) == len(m2_wire.SLOTS), 'invalid M2 finish')
    guard()
    now = clock()
    require(now < deadline and all(read(verify(r))['sealed_ns'] <= now for r in receipts), 'M2 finish ordering')
    intent = publish(folder/'m2-finish-intent.json', dict(link=pin(folder/'link-complete.json'),
                     receipts=receipts, sha256=m2_wire.sha(finish).hex(), opened_ns=now, deadline_ns=deadline))
    raw.publish_captured_bytes(folder, 'm2-finish', stdout=finish)
    guard()
    remaining = (deadline - clock()) / 1e9
    require(remaining > 0, 'M2 finish dispatch expired')
    client.settimeout(min(remaining, 1))
    client.sendall(finish)
    sent = publish(folder/'m2-finish-sent.json', dict(intent=intent, sent_ns=clock()))
    handle = capture_frame(client, folder, 'm2-final', m2_wire.FINAL, deadline)
    publish(folder/'m2-finish-complete.json', dict(sent=sent, final=pin(handle.receipt_path), finished_ns=clock()))
    return read_finished(folder, finish, receipts, deadline)


def read_finished(folder, finish, receipts, deadline):
    """A missing send, partial frame or uncertain control never permits replay."""
    from s22plus_mainline_ufs_access_v1 import bytes_for
    intent = read(folder/'m2-finish-intent.json')
    sent = read(folder/'m2-finish-sent.json')
    complete = read(folder/'m2-finish-complete.json')
    require(intent == dict(link=pin(folder/'link-complete.json'), receipts=receipts,
                           sha256=m2_wire.sha(finish).hex(), opened_ns=intent['opened_ns'], deadline_ns=deadline)
            and all(read(verify(r))['sealed_ns'] <= intent['opened_ns'] for r in receipts)
            and sent == dict(intent=pin(folder/'m2-finish-intent.json'), sent_ns=sent['sent_ns'])
            and complete == dict(sent=pin(folder/'m2-finish-sent.json'), final=pin(folder/'m2-final.capture.json'),
                                 finished_ns=complete['finished_ns'])
            and intent['opened_ns'] <= sent['sent_ns'] <= complete['finished_ns'] < deadline
            and bytes_for(folder, 'm2-finish', m2_wire.FINISH) == finish, 'M2 finish chain incomplete')
    return bytes_for(folder, 'm2-final', m2_wire.FINAL)


def original_stream(client, folder, module, post, witness, key, identity, boot_witness, manifest, endpoint,
                    witness_dispatch, late_ms, owner_deadline, cpu_proof, guard, *, before_finish=None):
    """Post-permit operation on the existing stream. The caller owns return and recovery."""
    import uuid
    from mainline.s22plus_root_handoff_h0 import post_wire, single_mount_intake
    from s22plus_mainline_ufs_access_v1 import capture_frame, bytes_for
    handoff = single_mount_intake.derive(module, post, witness, key, identity, boot_witness)
    require(handoff['installed_pid1'] and handoff['load_errno'] == handoff['read_errno'] == 0
            and cpu_proof['stable_eight'] and late_ms == cpu_proof['late_ms'], 'M2 handoff not admitted')
    guard()
    start = publish(folder/'m2-exchange-start.json', dict(link=pin(folder/'link-complete.json'),
                    module=m2_wire.sha(module).hex(), post=m2_wire.sha(post).hex(), witness=m2_wire.sha(witness).hex(),
                    opened_ns=clock(), deadline_ns=owner_deadline))
    _, _, _, dev, inode, exe, _ = post_wire.FORMAT.unpack_from(post, 136)
    root = dict(boot=str(uuid.UUID(bytes=boot_witness.boot_id)), device=dev, inode=inode, exe=exe)
    chain, after = handoff['control_nonce'], handoff['post_uptime_ms']
    frames, phases, receipt_paths = [], [], []
    phase_limit = min(owner_deadline, witness_dispatch + (m2_wire.DEADLINES['done'] - late_ms) * 1_000_000)
    finish_limit = min(owner_deadline, witness_dispatch + (m2_wire.DEADLINES['final'] - late_ms) * 1_000_000)
    offered = True
    for i, (name, _) in enumerate(m2_wire.SLOTS):
        if offered:
            guard()
            label = f'm2-phase-{i + 1}'
            capture_frame(client, folder, label, m2_wire.PHASE, phase_limit)
            frame = bytes_for(folder, label, m2_wire.PHASE)
            phase = m2_wire.phase_frame(frame, witness, key, identity, predecessor=chain,
                                        expected=i + 1, after_ms=after)
            chain, after = phase.pop('chain'), phase['guest_ms']
            frames.append(frame)
            phases.append(phase)
            offered = phase['status'] == 'OK'
        if offered:
            deadline = m2_wire.slot_deadline(owner_deadline, witness_dispatch, late_ms, phase['guest_ms'])
            collect(folder, i, phase, frame, root, manifest, endpoint, deadline, owner_deadline, guard)
            receipt_paths.append(pin(folder/name/'disposition.json'))
        else:
            receipt_paths.append(publish(folder/f'unattempted-{i}.json', dict(slot=name, status=0, sealed_ns=clock())))
    receipts = rederive(folder, frames, phases, root, manifest, endpoint, witness_dispatch, late_ms, owner_deadline)
    finish = m2_wire.finish_frame(frames[-1], receipts, key, identity)
    if before_finish is not None:
        before_finish()
    final = finish_once(client, folder, finish, receipt_paths, finish_limit, guard)
    proof, nonce = rederive_exchange(folder, frames, finish, final, module, post, witness, key, identity,
                                     boot_witness, manifest, endpoint, witness_dispatch, late_ms, owner_deadline, cpu_proof)
    publish(folder/'m2-exchange-complete.json', dict(start=start, phases=[pin(folder/f'm2-phase-{i+1}.capture.json')
            for i in range(len(frames))], finish=pin(folder/'m2-finish-complete.json'), finished_ns=clock()))
    return proof, nonce


def read_original_stream(folder, module, post, witness, key, identity, boot_witness, manifest, endpoint,
                         witness_dispatch, late_ms, owner_deadline, cpu_proof):
    """Reopen only the original operation's completed exchange. Never dispatch."""
    from s22plus_mainline_ufs_access_v1 import bytes_for
    from mainline.s22plus_root_handoff_h0 import single_mount_intake
    start = read(folder/'m2-exchange-start.json')
    completed = read(folder/'m2-exchange-complete.json')
    count = len(completed['phases'])
    require(0 < count <= 3 and completed == dict(start=pin(folder/'m2-exchange-start.json'),
            phases=[pin(folder/f'm2-phase-{i+1}.capture.json') for i in range(count)],
            finish=pin(folder/'m2-finish-complete.json'), finished_ns=completed['finished_ns'])
            and start == dict(link=pin(folder/'link-complete.json'), module=m2_wire.sha(module).hex(),
                              post=m2_wire.sha(post).hex(), witness=m2_wire.sha(witness).hex(),
                              opened_ns=start['opened_ns'], deadline_ns=owner_deadline)
            and read(verify(start['link']))['finished_ns'] <= start['opened_ns'] <= completed['finished_ns'] < owner_deadline
            and all(not (folder/f'm2-phase-{i+1}.capture.json').exists() for i in range(count, 3)),
            'M2 exchange is incomplete or belongs to another operation')
    frames = [bytes_for(folder, f'm2-phase-{i+1}', m2_wire.PHASE) for i in range(count)]
    handoff = single_mount_intake.derive(module, post, witness, key, identity, boot_witness)
    chain, after = handoff['control_nonce'], handoff['post_uptime_ms']
    receipt_paths = []
    for i, (name, _) in enumerate(m2_wire.SLOTS):
        offered = False
        if i < count:
            phase = m2_wire.phase_frame(frames[i], witness, key, identity, predecessor=chain, expected=i+1, after_ms=after)
            offered = phase['status'] == 'OK'
            chain, after = phase['chain'], phase['guest_ms']
        receipt_paths.append(pin(folder/name/'disposition.json' if offered else folder/f'unattempted-{i}.json'))
    finish = bytes_for(folder, 'm2-finish', m2_wire.FINISH)
    limit = min(owner_deadline, witness_dispatch + (m2_wire.DEADLINES['final'] - late_ms) * 1_000_000)
    final = read_finished(folder, finish, receipt_paths, limit)
    require(read(folder/'m2-finish-complete.json')['finished_ns'] <= completed['finished_ns'],
            'M2 result published out of order')
    return rederive_exchange(folder, frames, finish, final, module, post, witness, key, identity,
                             boot_witness, manifest, endpoint, witness_dispatch, late_ms, owner_deadline, cpu_proof)
