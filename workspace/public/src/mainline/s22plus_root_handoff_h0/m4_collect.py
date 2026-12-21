"""M4 two-generation NCM collector for the prospective original owner.

The enclosing runner supplies an already verified task, predecessor, grant,
candidate delivery, original BOOT and target binding. No entry point here
starts a task, transfers an image, or resumes an interrupted effect.
"""
import socket
import threading
import time

from s22plus_boot_only_f1_transport import ODIN_TIMEOUT_SECONDS
from s22plus_native_records_v3 import clock, host_boot, publish, require
import s22plus_mainline_access_v1 as access
from . import m4_control

SECOND = 1_000_000_000
ANDROID_RESERVE = 680 * SECOND
GUEST_FALLBACK = 555 * SECOND
USB_WINDOW = 120 * SECOND
# Retained 825 s fallback -> 930 s host return observation allowance.
DOWNLOAD_OBSERVATION = 105 * SECOND


def check_budget(deadline, kind, now, boot_seen=None, *, ten_minutes=False, thirty_minutes=False, service_minutes=None, bv2_feature=False):
    """A proved current boot retains its original fallback; a reboot starts a new budget."""
    require(not (ten_minutes and thirty_minutes), 'ambiguous guest budget')
    if service_minutes is None:
        service_minutes = 30 if thirty_minutes else (10 if ten_minutes else 3)
    if bv2_feature:
        require(service_minutes == 30, 'wrong BV2 feature reserve')
    if service_minutes == 720 or bv2_feature:
        require(kind=='departure' and not ten_minutes and not thirty_minutes and boot_seen is None,
                'SK02 is a single guest departure')
        # One late bite plus the refused short re-entry. Keep one minute
        # beyond the full original-owner Download and health allowance.
        span = int(ODIN_TIMEOUT_SECONDS*SECOND) + USB_WINDOW + (service_minutes*60+225+32+120+825+60)*SECOND
        require(now + span + ANDROID_RESERVE + DOWNLOAD_OBSERVATION <= deadline,
                'insufficient SK02 late-reset reserve')
        return
    require(service_minutes in (3,10,30,60) and (not ten_minutes or service_minutes==10) and
            (not thirty_minutes or service_minutes==30), 'invalid guest budget')
    fallback = {3:GUEST_FALLBACK,10:825*SECOND,30:2025*SECOND,60:3825*SECOND}[service_minutes]
    cutoff = deadline - ANDROID_RESERVE - DOWNLOAD_OBSERVATION
    if kind in ('departure', 'reboot'):
        latest = now + USB_WINDOW + fallback
        if kind == 'departure':
            latest += int(ODIN_TIMEOUT_SECONDS * SECOND)
    elif kind in ('protected-media', 'one-write', 'read-only-mount', 'readback'):
        require(boot_seen is not None and boot_seen <= now, 'missing M4 boot observation')
        latest = max(now, boot_seen + fallback)
    else:
        require(kind == 'return', 'unrecognized M4 effect')
        latest = now
    require(latest < cutoff, 'insufficient M4 recovery reserve')


def usb_generation(found):
    return found['topology'], found['fields']['busnum'], found['fields']['devnum']


def wait_endpoint(folder, manifest, deadline, guard, previous=None):
    for ordinal in range(120):
        guard()
        require(clock() < deadline, 'M4 NCM admission deadline')
        found = access.endpoint(access.capture_endpoint(folder, f'usb-{ordinal:03}'), manifest)
        if found and (previous is None or usb_generation(found) != usb_generation(previous)):
            return found
        time.sleep(min(1, max(0, (deadline - clock()) / SECOND)))
    raise ValueError('new M4 NCM generation not observed')


def exchange_boot(folder, journal, phase, previous, manifest, plan, ctx, cert, binding, grant, guard, deadline, *, readback=None):
    """Called once for each permitted boot with a separate private capture directory.

    The owner must clean the exact recorded NM profile after A and on every
    exit before using that same profile UUID for another USB generation.
    """
    def live():
        guard()
        require(host_boot() == grant['host_boot'] and clock() < deadline, 'M4 observation expired')

    def check_endpoint(label):
        live()
        current = access.endpoint(access.capture_endpoint(folder, 'usb-'+label), manifest)
        require(current == found, 'M4 NCM binding changed')

    arrival = min(deadline, clock() + USB_WINDOW)
    found = wait_endpoint(folder, manifest, arrival, live, previous)
    boot_seen = clock()
    found = access.configure(plan, manifest, found, folder, live, deadline_ns=arrival)
    # Attach no later than the phone's separately bounded listener. Every
    # subsequent effect rechecks the same USB generation and the original grant.
    def effect(kind, boot):
        check_endpoint(kind)
        check_budget(grant['deadline_ns'], kind, clock(), boot_seen)
        publish(folder/('admitted-'+kind+'.json'), dict(boot=boot.decode(), at_ns=clock(),
                                                      generation=list(usb_generation(found))))

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp:
        tcp.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, found['interface'].encode()+b'\0')
        tcp.bind((manifest['network']['host_ip'], 0))
        check_endpoint('before-connect')
        tcp.settimeout(5)
        tcp.connect((manifest['network']['device_ip'], manifest['port']))
        with ctx.wrap_socket(tcp) as tls:
            check_endpoint('after-connect')
            tls.settimeout(125)

            def expire():
                try:
                    tls.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

            timer = threading.Timer(max(0, (deadline-clock())/SECOND), expire)
            timer.daemon = True
            timer.start()
            try:
                if readback is not None:
                    from . import m4_readback
                    require(phase == b'B' and previous is None, 'cold readback admits one boot')
                    result = m4_readback.exchange(tls, cert, journal, binding['task'], readback, effect)
                else:
                    result = m4_control.exchange(tls, cert, journal, binding['task'], binding['identity'],
                                                 binding['initial'], binding['fs_uuid'], phase, effect)
            finally:
                timer.cancel()
    return found, result


class _PhaseNetwork:
    """Use the existing owner's exact-profile cleanup on the phase that created it."""
    m4_phase_network = True

    def __init__(self, adapter, folder):
        self.configuration = adapter.configuration
        self.directory = folder
    def folder(self, selection):
        require(selection == access.profile.SELECTION, 'wrong M4 network cleanup scope')
        return self.directory


def cleanup_network(adapter, request, root):
    results = {}
    # W: the watchdog owner's single NCM phase (mainline/s22plus_wdt_h0/watchdog_owner.py).
    for phase in ('B', 'A', 'W'):
        folder = root/('network-'+phase)
        if folder.is_dir():
            results[phase] = access.cleanup(_PhaseNetwork(adapter, folder), request)
    return results


def collect(adapter, request, manifest, delivery, binding, grant, guard, deadline):
    """One new capture only. The caller owns transfer, Download observation and original-A recovery."""
    from s22plus_mainline_backup_v1 import tls_context
    require(request['N']['ap']['sha256'] == manifest['candidate_id'] == delivery['ap']['sha256'] and
            manifest['port'] == 47649, 'M4 carrier identity')
    require(deadline <= grant['deadline_ns'] - ANDROID_RESERVE and host_boot() == grant['host_boot'],
            'M4 observer lacks reserved recovery')
    guard()
    ctx, cert = tls_context(delivery)
    plan = adapter.configuration(request)['mainline_access']
    root = adapter.folder(access.profile.SELECTION)
    journal = root/'m4'
    journal.mkdir(mode=0o700)  # A restarted collector cannot re-enter this owner.
    from s22plus_mainline_m4_v1 import COLD, release
    readback = None
    if release(request['N']) == COLD:
        from . import m4_readback
        readback = m4_readback.predecessor(adapter.root)
    previous = None
    for phase in ((b'B',) if readback is not None else (b'A', b'B')):
        folder = root/('network-'+phase.decode())
        folder.mkdir(mode=0o700)
        try:
            previous, _ = exchange_boot(folder, journal, phase, previous, manifest, plan, ctx, cert,
                                        binding, grant, guard, deadline, readback=readback)
        finally:
            result = access.cleanup(_PhaseNetwork(adapter, folder), request)
        if phase == b'A':
            require(result['status'] in ('REMOVED', 'ALREADY_ABSENT'), 'first boot network profile not released')
    if readback is not None:
        return m4_readback.result(journal, cert, binding['task'], readback)
    return m4_control.retained_result(journal, cert, binding['task'], binding['identity'],
                                      binding['initial'], binding['fs_uuid'])
