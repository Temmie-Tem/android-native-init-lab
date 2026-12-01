"""Receive or rederive both handoff reports on the established owner connection.

This component opens no endpoint and has no device control, grant, or launch
entry. The caller supplies its original authenticated challenges and deadline.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 's22plus_ufs_link_h0'))
import link_wire as wire
if __package__:
    from .post_wire import decode, return_nonce
else:
    from post_wire import decode, return_nonce


@dataclass(frozen=True)
class BootWitness:
    first: bytes
    late: bytes
    boot_id: bytes
    initial_uptime_ms: int


def derive(module, post, witness, key, identity, binding):
    """Binding fields come from the verified initial owner and its late intent."""
    late_ms = wire.witness(witness, key, identity, binding.first, binding.late,
                 binding.boot_id, binding.initial_uptime_ms, floor_ms=60000)
    storage = wire.result(module, witness, key, identity, report_version=22)
    proof = decode(post, witness, key, identity, vm=False)
    if not wire.return_allowed(storage):
        raise ValueError('module result disallows same-connection return')
    if proof['installed_pid1']:
        census = storage.get('census', {})
        required = dict(errno=0, inspected=9007, missing=0, changed=3,
                        critical_mismatches=0, unlisted_names=69)
        if (storage.get('status') != 'UFS_LINK_COMPLETED' or
                any(census.get(k) != v for k, v in required.items())):
            raise ValueError('execution proof disagrees with the kernel receipt')
        if not late_ms <= storage['start_ms'] <= storage['start_ms'] + storage['settle_ms'] <= proof['boottime_ms']:
            raise ValueError('installed execution precedes the admitted media')
        paths = census['paths']
        observed = [sorted((r['row'], r['missing']) for r in paths['differing']),
                    sorted((r['parent'], r['path_sha256_prefix']) for r in paths['unlisted'])]
        digest = hashlib.sha256(json.dumps(observed,separators=(',',':')).encode()).hexdigest()
        # Aggregate over all row IDs and parent/path tags of the fully resolved V22
        # handset census. Directory traversal order is immaterial.
        if not paths['complete'] or digest != '207a43cf861dcc78a0a138937d51b1cde3307fe84bb65987c3e27c26ecb539c7':
            raise ValueError('kernel path census disagrees with the qualified installed tree')
    return dict(installed_pid1=proof['installed_pid1'], post_errno=proof['errno'],
                post_uptime_ms=proof['boottime_ms'], storage=storage['status'],
                verdict='INSTALLED_PID1_OBSERVED' if proof['installed_pid1'] else 'NO_PROOF',
                control_nonce=return_nonce(module,post))


def capture_pair(client, folder, deadline, capture_frame):
    """Use the caller's existing bounded raw capture primitive before parsing."""
    module = capture_frame(client,folder,'link',wire.result_size(22),deadline)
    post = capture_frame(client,folder,'pid1',216,deadline)
    return module, post
