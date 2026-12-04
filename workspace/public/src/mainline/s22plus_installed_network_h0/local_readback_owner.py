"""One LAN observation for the fixed read-only S22+ service. No transfer or grant entry point."""
import ipaddress
import secrets
import socket

import device_action_raw_capture_v1 as raw
import s22plus_installed_lan_observation_v1 as installed
from s22plus_native_records_v3 import clock, host_boot, pin, publish, read, require, verify
from . import lan, service_readback
from ..s22plus_root_handoff_h0 import m4_readback

SECOND = 1_000_000_000


def _inputs(root, value):
    previous = m4_readback.predecessor(root)
    plan = value['lan_plan']
    require(plan['client'] == value['client']['path'] and plan['known'] == value['known']['path'],
            'LAN SSH keys differ from delivery')
    return plan, dict(key=verify(value['notice_key']).read_bytes(), host_cidr=plan['host'],
                      earlier_boot=previous.old_boot.decode()), previous


def _deadline(adapter, request):
    from s22plus_native_session_v3 import Step
    grant = read(verify(request['grant']))
    launch = adapter.recover_transfer_result(Step('install-native-first','transfer','N'), request)['launch']
    end = min(read(verify(launch))['boottime_ns'] + 675 * SECOND, grant['deadline_ns'] - 785 * SECOND)
    require(grant['task'] == request['task'], 'foreign LAN grant')
    return launch, end, grant['host_boot']


def _socket(plan):
    iface = plan['interface']
    require(socket.if_nametoindex(iface) == plan['ifindex'], 'LAN interface changed')
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, iface.encode() + b'\0')
        sock.bind((str(ipaddress.IPv4Interface(plan['host']).ip), 47650))
        return sock
    except BaseException:
        sock.close()
        raise


def preflight_socket(plan):
    with _socket(plan):
        pass


def _packet(sock, folder, name, guard, end):
    guard()
    sock.settimeout(max(0.001, (end - clock()) / SECOND))
    data, sender = sock.recvfrom(169)  # exact accepted lengths: 84 for notice, 168 for release
    stamp = clock()
    require(stamp < end, 'LAN packet arrived after deadline')
    return publish(folder/name, dict(data=data.hex(), source=sender[0], port=sender[1], at_ns=stamp))


def collect(adapter, request, value, folder, guard):
    plan, check, prior = _inputs(adapter.root, value)
    launch, end, epoch = _deadline(adapter, request)
    def live():
        guard()
        for field in ('client', 'known', 'notice_key', 'ssh_tool', 'ip_tool', 'python_tool'):
            verify(value[field], maximum=32 << 20)
        require(host_boot() == epoch and clock() < end and socket.if_nametoindex(plan['interface']) == plan['ifindex'],
                'LAN owner epoch, deadline or interface changed')
    live()
    intent = publish(folder/'lan-start.json', dict(task=request['task'], grant=request['grant'],
                     operation=pin(adapter.directory/'operation.json'), launch=launch, deadline=end,
                     epoch=epoch, opened_ns=clock(), challenge=secrets.token_hex(32)))
    with _socket(plan) as udp:
        first = _packet(udp, folder, 'notice.json', live, end)
        packet = read(verify(first))
        notice = service_readback.verify_lease_notice(bytes.fromhex(packet['data']), packet['source'], **check)
        facts = dict(notice, listening=True, challenge=read(verify(intent))['challenge'])
        route = raw.acquire_command(installed.route_argv(facts), folder, 'lan-route', timeout=3,
                                    stdout_maximum=4096, stderr_maximum=1024, before_spawn=live,
                                    boottime_deadline_ns=end)
        require(installed.checked_route(facts, plan, route, direct=lan.direct_route), 'wrong WLAN route')
        args = lan.command(facts, plan)
        publish(folder/'connect-intent.json', dict(start=intent, notice=first, route=pin(route.receipt_path), args=args))
        live()
        tcp, details = installed.bound_tcp(facts, plan, end)
        with tcp:
            publish(folder/'connected.json', dict(details=details, at_ns=clock()))
            capture, passed = installed.ssh_over_socket(tcp, facts['challenge'], args, folder, end, live, bounded_proxy=True)
        require(passed, 'LAN descriptor handoff unproved')
        raw.require_success(capture)
        service_readback.verify_reply(raw.read_stdout(capture,maximum=2048), challenge=facts['challenge'],
            earlier_boot=prior.old_boot.decode(), expected_sha256=m4_readback.wire.sha(prior.value).hex(),
            device=value['device'], init_inode=value['init_inode'], plan=plan, notice=notice, source_port=details['local'][1])
        publish(folder/'lan-ssh-complete.json',dict(capture=pin(capture.receipt_path), finished_ns=clock()))
        _packet(udp, folder, 'release.json', live, end)
    return rederive(adapter,request,value,folder)


def rederive(adapter, request, value, folder):
    plan, check, prior = _inputs(adapter.root, value)
    launch, end, epoch = _deadline(adapter, request)
    start = pin(folder/'lan-start.json')
    record = read(verify(start))
    require(record['operation'] == pin(adapter.directory/'operation.json') and record['task'] == request['task'] and
            record['grant'] == request['grant'] and record['launch'] == launch and
            record['epoch'] == epoch and record['deadline'] == end, 'LAN observation has a different owner')
    first = pin(folder/'notice.json')
    packet = read(verify(first))
    notice = service_readback.verify_lease_notice(bytes.fromhex(packet['data']), packet['source'], **check)
    facts = dict(notice, listening=True, challenge=record['challenge'])
    intent = read(folder/'connect-intent.json')
    route = raw.load_handle(folder/'lan-route.capture.json')
    require(intent == dict(start=start, notice=first, route=pin(route.receipt_path), args=lan.command(facts,plan)) and
            installed.checked_route(facts,plan,route,direct=lan.direct_route), 'wrong retained LAN route or intent')
    connected = read(folder/'connected.json')
    details = connected['details']
    source_port = details['local'][1]
    require(type(source_port) is int and 0 < source_port <= 65535 and
            details == dict(interface=plan['interface'], ifindex=plan['ifindex'],
                            local=[str(ipaddress.IPv4Interface(plan['host']).ip),source_port],
                            peer=[notice['station'],2222],dont_route=True), 'wrong retained SSH socket')
    complete = read(folder/'lan-ssh-complete.json')
    capture = raw.load_handle(folder/'lan-ssh.capture.json')
    require(complete['capture'] == pin(capture.receipt_path), 'wrong SSH command receipt')
    raw.require_success(capture)
    proof = service_readback.verify_reply(raw.read_stdout(capture,maximum=2048), challenge=facts['challenge'],
                earlier_boot=prior.old_boot.decode(), expected_sha256=m4_readback.wire.sha(prior.value).hex(),
                device=value['device'], init_inode=value['init_inode'], plan=plan, notice=notice, source_port=source_port)
    after = read(folder/'release.json')
    require(record['opened_ns'] <= packet['at_ns'] <= connected['at_ns'] <= complete['finished_ns'] <= after['at_ns'] < end,
            'out-of-order or expired LAN records')
    released = service_readback.verify_release(bytes.fromhex(after['data']),after['source'],**check,
                  notice=notice,service=proof,post_block_sha256=prior.block.hex())
    return dict(status='AUTHENTICATED_INSTALLED_LOCAL_SERVICE_LAN_READBACK', **released)
