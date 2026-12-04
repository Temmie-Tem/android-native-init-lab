"""Read a file created by the closed M4 owner, on a separately bound cold boot."""
from dataclasses import dataclass
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes

import s22plus_mainline_m4_v1 as original
from s22plus_native_records_v3 import pin, read, require, verify
from . import m4_control as wire

CLOSED_SHA = 'e3ec226f5ef90b76f3a0a786911bf56641d301dbc22d4afc5287e7850f8ca84c'


@dataclass(frozen=True)
class Expected:
    task: bytes
    peer: bytes
    identity: bytes
    fs_uuid: bytes
    old_boot: bytes
    value: bytes
    block: bytes

    def fields(self):
        require(len(self.identity) == len(self.block) == 32 and len(self.value) == 102 and
                self.value[33:69] == wire.boot_id(self.old_boot) and
                self.value[70:] == self.fs_uuid.hex().encode(), 'M4 readback binding shape')
        return b'B' + self.identity + self.block + self.value

    def header(self):
        fields = self.fields()
        return ('static const unsigned char m4_readback_fields[167] = {' +
                ','.join(map(str, fields)) + '};\n')


def predecessor(root):
    folder = Path(root)/original.OWNER/'task-1'
    receipt = pin(folder/'closed.json')
    require(receipt['sha256'] == CLOSED_SHA, 'different M4 closure')
    closed = read(verify(receipt))
    op = folder/'operation-0001'
    require(closed['operation'] == pin(op/'operation.json') and closed['task'] == pin(folder/'task.json')
            and closed['current_android_terminal'] == pin(op/'terminal.json')
            and closed['original_A_transfers_total'] == closed['original_N_transfers_total'] == 1 and
            closed['terminal_state'] == 'ANDROID_CLOSED_HEALTHY', 'different M4 operation')
    request = read(verify(closed['operation']))
    require(request['task'] == closed['task'] and request['grant'] == closed['grant'], 'different M4 owner')
    _, delivery = original.delivery(root)
    original.binding(root, request['N'])
    cert = x509.load_pem_x509_certificate(verify(delivery['credentials']['server.crt']).read_bytes())
    args = original.owner_binding(request, delivery)
    boot, value, block = wire.prior_boot(op/'io-mainline-evidence/m4', cert, **args)
    return Expected(args['task'], cert.fingerprint(hashes.SHA256()), args['identity'], args['fs_uuid'],
                    boot, value, block)


def exchange(conn, cert, folder, task, expected, admit_effect):
    expected.fields()
    require(task != expected.task and cert.fingerprint(hashes.SHA256()) != expected.peer,
            'cold readback needs its own task and TLS identity')
    return wire._exchange(conn, cert, folder, task, expected.identity, expected.block, expected.fs_uuid,
                          b'B', admit_effect, (expected.old_boot, expected.value, expected.block))


def result(folder, cert, task, expected):
    expected.fields()
    require(task != expected.task and cert.fingerprint(hashes.SHA256()) != expected.peer,
            'retained readback belongs to the old task or peer')
    boot, value, block = wire._retained_phase(folder, cert, task, expected.identity, expected.block,
                                               expected.fs_uuid, (expected.old_boot, expected.value, expected.block))
    return dict(status='AUTHENTICATED_COLD_SERVICE_FILE_READBACK', file_sha256=wire.sha(value).hex(),
                post_block_sha256=block.hex(), read_boot=boot.decode(), read_boot_writes=0)
