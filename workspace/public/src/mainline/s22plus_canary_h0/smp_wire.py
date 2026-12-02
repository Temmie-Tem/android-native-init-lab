"""Decode successor CPU samples from sealed captures, without opening a socket."""
import hashlib
import hmac
import re
import struct
import uuid
from pathlib import Path

from . import verify
from ..s22plus_ufs_link_h0 import link_wire as wire

POLICIES = (0, 4, 7)
ZONES = (
    'cpu0-thermal', 'cpu1-thermal', 'cpu2-thermal', 'cpu3-thermal',
    'cpu4-top-thermal', 'cpu4-bottom-thermal', 'cpu5-top-thermal', 'cpu5-bottom-thermal',
    'cpu6-top-thermal', 'cpu6-bottom-thermal', 'cpu7-top-thermal', 'cpu7-middle-thermal', 'cpu7-bottom-thermal',
    'cpuss0-thermal', 'cpuss1-thermal', 'cpuss3-thermal', 'cpuss4-thermal',
)
POLICY = struct.Struct('<III32sII')
TEMPERATURE = struct.Struct('<Ii')
LATE_BODY = 176 + len(POLICIES)*POLICY.size + len(ZONES)*TEMPERATURE.size
LATE_SIZE = LATE_BODY + 32


def observation(error, value, valid):
    wire.check(0 <= error <= 4095 and (not value if error else valid), 'SMP diagnostic value/errno')
    return dict(errno=error, value=None if error else value)


def diagnostics(data):
    policies, thermal = {}, {}
    offset = 0
    for cpu in POLICIES:
        mask_errno, mask, driver_errno, driver, khz_errno, khz = POLICY.unpack_from(data, offset)
        name = driver.rstrip(b'\0')
        membership = observation(mask_errno, mask, 1 <= mask <= 0xff)
        if membership['value'] is not None:
            membership['cpu_ids'] = [i for i in range(8) if mask & (1<<i)]
        policies[f'policy{cpu}'] = dict(
            related_cpus=membership,
            driver=observation(driver_errno, name.decode('ascii', errors='replace'),
                               re.fullmatch(rb'[a-zA-Z0-9_-]{1,32}', name) is not None),
            current_khz=observation(khz_errno, khz, khz > 0),
        )
        offset += POLICY.size
    for zone in ZONES:
        error, temperature = TEMPERATURE.unpack_from(data, offset)
        thermal[zone] = observation(error, temperature, True)
        offset += TEMPERATURE.size
    return dict(cpufreq=policies, tsens_millidegrees=thermal)


def decode(base, late_witness, late_raw, key, identity, n0, n1):
    wire.check(base.get('runtime_schema') == verify.SMP_SCHEMA and base['download_ready'],
               'SMP base schema/Download readiness')
    boot = uuid.UUID(base['boot_id']).bytes
    t1 = wire.witness(late_witness, key, identity, n0, n1, boot, base['uptime_ms'], floor_ms=wire.FLOOR_MS)
    wire.check(len(late_raw)==LATE_SIZE, 'SMP late record size')
    body = late_raw[:LATE_BODY]
    first_digest = bytes.fromhex(base['smp_base_frame_sha256'])
    wire.check(body[:136]==b'G0QCPU01'+late_witness[8:136] and body[136:168]==first_digest,
               'SMP late phase, challenges, boot or base binding')
    wire.check(hmac.compare_digest(late_raw[LATE_BODY:],wire.tag(key,identity,23,body)), 'SMP late HMAC')
    late = verify.cpu_mask(*struct.unpack_from('<II', body, 168))
    first = base['smp_first']
    stable_eight = first['mask'] == late['mask'] == 0xff
    return dict(first=first, late=late, late_ms=t1, stable_eight=stable_eight,
                cpu_result=('STABLE_EIGHT' if stable_eight else
                            'CHANGED_MASK' if first['mask'] != late['mask'] else 'PARTIAL_MASK'),
                base_frame_sha256=first_digest.hex(), late_sha256=hashlib.sha256(late_raw).hexdigest(),
                diagnostics=diagnostics(body[176:]))


def rederive(base_handle, late_handle, cpu_handle, manifest, n0, n1, *, vm=False):
    """Join the same sealed bytes on either the VM or physical decoding path."""
    import device_action_raw_capture_v1 as capture

    base = (verify.verify_vm_capture if vm else verify.verify_capture)(base_handle, manifest, n0)
    data = []
    for handle, maximum in ((late_handle, wire.HEADER.size+32), (cpu_handle, LATE_SIZE)):
        wire.check(isinstance(handle,capture.RawCaptureHandle), 'SMP requires a sealed raw capture handle')
        capture.require_success(handle)
        data.append(capture.read_stdout(handle, maximum=maximum))
    key = Path(manifest['key_path']).read_bytes()
    return decode(base, *data, key, bytes.fromhex(manifest['candidate_id']), n0, n1)


def return_digest(predecessor_digest, proof):
    wire.check(proof['stable_eight'] and len(predecessor_digest)==32,
               'SMP return requires both full masks and the predecessor digest')
    return hashlib.sha256(predecessor_digest + bytes.fromhex(proof['base_frame_sha256']) +
                          bytes.fromhex(proof['late_sha256'])).digest()
