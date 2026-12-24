"""Optional pinned SSH observations during one lean call. Never owns recovery."""
from ipaddress import IPv4Interface, IPv4Address
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from s22plus_native_records_v3 import canonical, clock, digest, host_boot, private_path, publish, read, require, verify

READS = {'uptime': 'cat /proc/uptime', 'memory': 'cat /proc/meminfo',
         'panel': 'cat /sys/kernel/y2q_panel', 'version': 'cat /proc/version', 'status': 'status', 'storage': 'cat /sys/kernel/y2q_ufs'}


def validate(plan, target, ap):
    fields = {'target', 'ap_sha256', 'steps', 'port', 'alias', 'key', 'known_hosts'}
    if target == 's20plus':
        fields |= {'host_mac', 'host_ip', 'device_ip'}
        require(re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', plan['host_mac']), 'bad MAC')
        host = IPv4Interface(plan['host_ip'] + '/30')
        peer = IPv4Address(plan['device_ip'])
        require({host.ip, peer} == set(host.network.hosts()) and host.is_private
                and not host.is_loopback and not host.is_link_local, 'expected a private USB pair')
    require(set(plan) == fields and plan['target'] == target and plan['ap_sha256'] == ap,
            'wrong client delivery')
    require(type(plan['port']) is int and 0 < plan['port'] < 65536
            and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9.-]{0,62}', plan['alias']), 'bad SSH settings')
    steps = plan['steps']
    require(isinstance(steps, list) and 0 < len(steps) <= 24, 'bad step count')
    for i, step in enumerate(steps):
        if step == 'heartbeat':
            require(target == 's20plus' and i == len(steps)-1, 'S20+ pulse must be last')
        else:
            require(step in READS, 'unsupported observation')


def locked_here(directory):
    """The lean lock must belong to this process, even if another launch races us."""
    for fd in Path('/proc/self/fd').iterdir():
        try:
            if fd.samefile(directory):
                info = (Path('/proc/self/fdinfo') / fd.name).read_text()
                if re.search(r'^lock:.*FLOCK\s+ADVISORY\s+WRITE\s+' + str(os.getpid()) + ' ', info, re.M):
                    return True
        except FileNotFoundError:
            continue
    return False


def binding(module, task):
    root = module.ROOT
    s20 = 'pair' in task
    owner = module.OWNER if s20 else root / module.registry.F1_OWNER
    if not owner.exists() or not locked_here(root / module.RUNS):
        return None
    record = read(owner)
    run = private_path(root, Path(record['run_dir']))
    require(run.parent == root / module.RUNS, 'foreign owner')
    saved = read(run / 'download.json')
    if s20:
        require(module._owned(run, saved) == record and saved['task'] == task, 'wrong S20+ owner')
    else:
        module.registry.require_f1_owner(root, run, digest(canonical(saved)))
        require(read(run / 'task.json') == task and saved['candidate_ap'] == task['ap'], 'wrong S22+ owner')
    if not (run / 'candidate/odin.capture.json').exists():
        return None
    if s20:
        require(module._completed(run / 'candidate', task['ap']), 'uncertain candidate')
        port = module._connector().usb2.node.name
        serial = 'y2q-' + task['nonce']
    else:
        # Only the lean runner enters station.collect after its full AP/USB transcript check.
        permit = run / 'station/consumed.json'
        if not permit.exists():
            return None
        station = read(permit)
        require(station['virtual'] is False and station['owner']['run'] == run.name
                and station['owner']['host_boot'] == host_boot(), 'foreign station')
        require(not os.path.lexists(run / 'station/STOP'), 'station stopped')
        port = module.target.lane.CANDIDATE_TOPOLOGY.removeprefix('usb:')
        serial = task['acm_serial']
    return owner, record, run, port, serial


def interface(port, serial, mac):
    matches = []
    for entry in Path('/sys/class/net').iterdir():
        try:
            device = (entry / 'device').resolve(strict=True)
            if (device.parent.name == port and (device / 'driver').resolve(strict=True).name == 'cdc_ncm'
                    and (device.parent / 'serial').read_text().strip() == serial
                    and (entry / 'address').read_text().strip() == mac):
                matches.append((entry.name, entry.stat().st_ino, device.parent.stat().st_ino))
        except FileNotFoundError:
            continue
    require(len(matches) < 2, 'ambiguous guest')
    return matches[0] if matches else None


def nm(*args):
    subprocess.run(['/usr/bin/nmcli', 'connection', *args], timeout=25, check=True,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def hold_profile(profile, removed, done, log):
    """A refusal, SSH error or expired observation budget says nothing about USB departure."""
    if not profile:
        return
    while not removed():
        if done.wait(1):
            if not removed():
                log('profile retained pending physical departure')
                return
    nm('delete', 'uuid', profile)
    log('profile removed after USB departure')


def panel_state(output):
    panels = [line.split() for line in output.splitlines() if line.startswith('panel=')]
    extensions = [line for line in output.splitlines() if line.startswith('extension=')]
    require(len(panels) == len(extensions) == 1, 'unknown panel state')
    fields = panels[0]
    if 'admitted=0' in fields:
        return 'waiting'
    require('admitted=1' in fields and 'confirmed=1' in fields and 'guest=running' in fields,
            'no confirmed dark guest')
    if extensions == ['extension=cooling']:
        return 'cooling'
    require(extensions == ['extension=allowed-if-admitted'] and 'eligible=1' in fields,
            'guest vetoed longer stay')
    return 'ready'


def pulse(call, active, pause):
    accepted = False
    while active():
        code, panel = call('panel')
        require(code == 0, 'unknown guest health')
        state = panel_state(panel)
        if state != 'ready':
            require(not accepted or state == 'cooling', 'lost admission')
            pause(2)
            continue
        code, _ = call('heartbeat')
        if code == 0:
            accepted = True
            pause(9)
        elif code == 1:
            # A refusal can race the preceding status sample. Never repeat an uncertain pulse.
            code, panel = call('panel')
            require(code == 0 and panel_state(panel) == 'cooling', 'unexplained refusal')
            pause(2)
        else:
            raise ValueError('heartbeat outcome unknown')
    return accepted


def ssh(plan, device, iface, folder, log, active, pause):
    base = ['/usr/bin/ssh', '-F', '/dev/null', '-oIdentityAgent=none', '-oIdentitiesOnly=yes',
            '-oBatchMode=yes', '-oStrictHostKeyChecking=yes', '-oGlobalKnownHostsFile=/dev/null',
            '-oUpdateHostKeys=no', '-oConnectTimeout=4', '-oHostKeyAlias=' + plan['alias'],
            '-oUserKnownHostsFile=' + str(verify(plan['known_hosts'])), '-i', str(verify(plan['key'])),
            '-B', iface, '-p', str(plan['port']), 'lab@' + str(IPv4Address(device))]

    with (folder / 'client.log').open('xb') as output:
        def call(step):
            command = 'heartbeat' if step == 'heartbeat' else READS[step]
            output.write(f'\n{step}\n'.encode())
            output.flush()
            if step == 'heartbeat':
                os.fsync(output.fileno())
            require(active(), 'guest no longer bound')
            result = subprocess.run([*base, command], stdin=subprocess.DEVNULL, capture_output=True, timeout=8)
            output.write(result.stdout + result.stderr)
            output.flush()
            log(f'{step} rc={result.returncode}')
            return result.returncode, result.stdout.decode(errors='replace')
        for _ in range(20):
            if call('uptime')[0] == 0:
                break
            time.sleep(1)
        else:
            raise ValueError('guest SSH unavailable')
        for step in plan['steps']:
            if step == 'heartbeat':
                require(pulse(call, active, pause), 'no heartbeat accepted')
            else:
                require(call(step)[0] == 0, 'observation failed')


def observe(module, task, session, plan, folder, done, log):
    s20 = 'pair' in task
    net = plan if s20 else read(verify(task['station']))['network']
    # The last sample before transfer completion precedes the runner's return timer.
    # Keep time for the SSH timeout, the 30 s pulse lease and return to Download.
    before = clock()
    limit = before + (task['return_seconds'] + 600) * 10**9
    bound = None
    while not done.wait(0.5) and clock() < limit:
        if not bound:
            sample = clock()
            bound = binding(module, task)
            if not bound:
                before = sample
                continue
            owner, record, run, port, serial = bound
            log('candidate bound')
        found = interface(port, serial, net['host_mac'])
        if found:
            break
    else:
        raise ValueError('no bound guest')

    reserve = 8 + 30 + 60 if 'heartbeat' in plan['steps'] else 8
    deadline = before + (task['return_seconds'] - reserve) * 10**9

    def active():
        return (not done.is_set() and clock() < deadline and owner.exists()
                and time.time() + reserve < session['end_unix']
                and module._grant(module.ROOT / module.SESSION) == session
                and read(owner) == record and locked_here(run.parent)
                and not os.path.lexists(run / 'station/STOP')
                and not (run / 'restore/intent.json').exists()
                and interface(port, serial, net['host_mac']) == found)

    def removed():
        try:
            return (Path('/sys/bus/usb/devices') / port).stat().st_ino != found[2]
        except FileNotFoundError:
            return True

    profile = None
    try:
        if s20:
            identity = str(uuid.uuid4())
            publish(folder / 'profile.json', dict(uuid=identity, interface=found[0]))
            require(active(), 'guest changed')
            nm('add', 'save', 'no', 'type', 'ethernet', 'con-name', 'lab-' + identity,
               'connection.uuid', identity, 'ifname', found[0], 'autoconnect', 'no',
               '802-3-ethernet.mac-address', net['host_mac'], 'ipv4.method', 'manual',
               'ipv4.addresses', net['host_ip'] + '/30', 'ipv4.never-default', 'yes', 'ipv6.method', 'disabled')
            profile = identity
            require(active(), 'guest changed')
            nm('up', 'uuid', profile, 'ifname', found[0])
        # S22+ station owns its own network profile throughout.
        ssh(plan, net['device_ip'], found[0], folder, log, active, done.wait)
        return 'DONE'
    finally:
        hold_profile(profile, removed, done, log)
