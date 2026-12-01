"""Decode the signed pre-mount partition identity and installed PID 1 report."""
import errno
import hmac
import os
import re
import struct

if __package__:
    from .host_intake import BootWitness, capture_pair, wire
    from .post_wire import decode, return_nonce, FORMAT
else:
    from host_intake import BootWitness, capture_pair, wire
    from post_wire import decode, return_nonce, FORMAT


def derive(module, post, witness, key, identity, binding):
    wire.witness(witness, key, identity, binding.first, binding.late,
                 binding.boot_id, binding.initial_uptime_ms, floor_ms=60000)
    header = wire.HEADER.size
    if (len(module) != wire.result_size(22) or module[:header] != b'G0QDEV01' + witness[8:header]
            or not hmac.compare_digest(module[-32:], wire.tag(key, identity, 20, module[:-32]))):
        raise ValueError('invalid single-mount device report')
    load, read, size = struct.unpack_from('<III', module, header)
    payload = module[header + 12:-32]
    if (size > len(payload) or any(payload[size:]) or max(load, read) > 4095 or load and (size or read)):
        raise ValueError('invalid kernel receipt length or errno')
    proved = decode(post, witness, key, identity, vm=False)
    if not (load or read):
        match = re.fullmatch(rb'([1-9][0-9]{0,3}):(0|[1-9][0-9]{0,6})\n', payload[:size])
        if not match:
            raise ValueError('invalid partition identity')
        major, minor = map(int, match.groups())
        if major >= 4096 or minor >= 1 << 20:
            raise ValueError('partition identity exceeds Linux dev_t')
        if proved['installed_pid1'] and FORMAT.unpack_from(post, header)[3] != os.makedev(major, minor):
            raise ValueError('installed root differs from the kernel partition')
    elif proved['installed_pid1'] or proved['errno'] != errno.ENODEV:
        raise ValueError('unavailable media must refuse handoff before mount')
    return dict(installed_pid1=proved['installed_pid1'], post_errno=proved['errno'],
                post_uptime_ms=proved['boottime_ms'], load_errno=load, read_errno=read,
                storage='UFS_LINK_COMPLETED' if not (load or read) else 'NO_PROOF',
                verdict='INSTALLED_PID1_OBSERVED' if proved['installed_pid1'] else 'NO_PROOF',
                control_nonce=return_nonce(module, post))
