"""Authenticated receipts for one read-only acquisition on the original WLAN."""
import hmac
import ipaddress
import os
import socket
import struct
import time

from s22plus_native_records_v3 import clock, host_boot, publish, read, require
from . import apt_wire as wire
from .apt_release_owner import artifacts, binding, checked_socket

STAGES = ('join-accepted', 'ufs-bound', 'mounted-ro', 'tree-verified', 'fetch-route-ready',
          'release-downloaded', 'release-signature-verified', 'package-downloaded',
          'offline-verification-complete', 'clean-release')
BODY = struct.Struct('>BQ32s')
STATUS = 'AUTHENTICATED_READONLY_APT_STAGES'


def exchange(out, plan, key, task, fields, bounds, start, *, transport=None, guard=None, completed=None):
    """Use one decoder for live and retained data. A missing record ends only offline prefix decoding."""
    live = transport is not None
    names = ('hello', *STAGES)
    prior_time = start['started_ns'] / 1e9
    deadline = start['end_ns'] / 1e9
    network = ipaddress.IPv4Interface(plan['host'])
    seen = set()
    if completed is None:
        completed = []
    boot = address = token = None
    guest_ms = 0
    for ordinal, name in enumerate(names):
        received = out/(name+'-received.json')
        sent = out/(name+'-send-intent.json')
        if live:
            guard()
            remaining = deadline - clock()/1e9
            require(remaining > 0, 'stage observation expired')
            transport.settimeout(remaining)
            packet, peer = transport.recvfrom(wire.LIMIT+1)
            publish(received, dict(raw=packet.hex(), source=peer[0], port=peer[1], at=clock()/1e9))
        elif not received.exists():
            require(not sent.exists(), 'orphan stage ACK')
            break
        row = read(received)
        packet = bytes.fromhex(row['raw'])
        peer = (row['source'], row['port'])
        ip = ipaddress.IPv4Address(peer[0])
        require(ip in network.network and ip not in (network.ip, network.network.network_address,
                network.network.broadcast_address) and 0 < peer[1] < 65536 and
                prior_time <= row['at'] < deadline, 'invalid stage arrival')
        if ordinal == 0:
            verb, boot, nonce, who, body = wire.request(key, packet)
            guest_ms, = wire.HELLO_BODY.unpack(body)
            require(verb == wire.HELLO and who == wire.ALL_ZERO and 0 < guest_ms < 420000, 'invalid HELLO')
            address = peer[0]
            if live:
                epoch = int(time.time())
                token = os.urandom(32)
                payload = wire.JOIN.pack(b'A', epoch, task, token, fields['initial'], fields['initial_tree'])
        else:
            require(len(packet) == wire.HEADER.size + BODY.size + 32 and
                    hmac.compare_digest(hmac.digest(key, packet[:-32], 'sha256'), packet[-32:]), 'invalid stage MAC')
            magic, verb, who_boot, nonce, who_task, size = wire.HEADER.unpack_from(packet)
            stage, ms, challenge = BODY.unpack(packet[wire.HEADER.size:-32])
            require((magic, verb, who_boot, who_task, size) == (wire.REQ, 5, boot, task, BODY.size) and
                    peer[0] == address and stage == ordinal and guest_ms <= ms < 555000 and
                    (ordinal == 1 or ms >= 60000) and challenge == token,
                    'wrong stage, boot, task, lease, time or JOIN challenge')
            guest_ms = ms
            payload = bytes([ordinal])
        require(nonce != wire.ALL_ZERO and nonce not in seen, 'repeated nonce')
        seen.add(nonce)
        prior_time = row['at']
        if ordinal:
            completed.append(name)
        if live:
            guard()
            reply = wire.reply(key, packet, payload)
            publish(sent, dict(response=reply.hex(), at=clock()/1e9, peer=peer[0], port=peer[1]))
        elif not sent.exists():
            break
        rec = read(sent)
        answer = bytes.fromhex(rec['response'])
        require(prior_time <= rec['at'] < deadline and (rec['peer'],rec['port']) == peer and
                wire.reply(key, packet, answer[40:-32]) == answer, 'invalid recorded stage ACK')
        if not ordinal:
            phase, epoch, who, token, block, tree = wire.JOIN.unpack(answer[40:-32])
            require((phase, who, block, tree) == (b'A',task,fields['initial'],fields['initial_tree'])
                    and bounds[0] <= epoch < bounds[1] and any(token), 'wrong JOIN contents')
        else:
            require(answer[40:-32] == payload, 'wrong stage ACK')
        prior_time = rec['at']
        if live:
            guard()
            require(transport.sendto(answer, peer) == len(answer), 'short stage ACK')
    return completed


def observe(adapter, request, value, folder, guard=None, *, prefix=False):
    _, bound = binding(adapter,request,value)
    plan = value['lan_plan']
    key, fields, _ = artifacts(value)
    out = folder/'apt-stages'
    if guard:
        out.mkdir(mode=0o700)
        publish(out/'start.json', dict(bound,started_ns=clock()))
    start = read(out/'start.json')
    require(start == dict(bound,started_ns=start['started_ns']) and
            bound['from_ns'] <= start['started_ns'] < bound['end_ns'], 'foreign stage observation')
    args = (out, plan, key, bytes.fromhex(request['task']['sha256']), fields, value['clock_bounds'], start)
    if guard:
        def current():
            guard()
            require(host_boot()==bound['host_boot'] and bound['from_ns']<=clock()<bound['end_ns'] and
                    socket.if_nametoindex(plan['interface'])==plan['ifindex'], 'stage owner expired')
        with checked_socket(plan) as sock:
            exchange(*args,transport=sock,guard=current)
    if prefix:
        completed = []
        try:
            exchange(*args, completed=completed)
        except (ValueError, OSError, KeyError, TypeError, struct.error):
            # Later malformed traffic cannot certify a new stage or erase an earlier one.
            return completed
        return completed
    verified = exchange(*args)
    require(verified == list(STAGES) and (out/'clean-release-send-intent.json').is_file(), 'incomplete stage sequence')
    return dict(status=STATUS,stages=verified)
