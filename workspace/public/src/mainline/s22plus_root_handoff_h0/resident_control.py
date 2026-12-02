"""H0 only. Produce and check the signed-exchange VM control with unchanged main code.

main's vm_trial.exercise() confines its disk, station driver and output below its own
workspace/private/outputs and compares resolved paths, so it cannot run from a linked worktree
whose outputs is a link, nor write below resident-qemu-out, without edits. produce() therefore runs
the main CLI from a separate scratch checkout of main. That checkout gets a private input shadow:
outputs is a real directory of links to the retained inputs, except the model disk (a sparse copy,
extent-hashed equal to the model before and after) and the station virtio driver (a copy, hash
pinned). The finished run directory is copied below resident-qemu-out and the scratch run removed.

verify() rederives the outcome from the authenticated records the run kept (key, late witness,
module and post records) and the serial transcript; it trusts nothing in main's result.json.
"""
import errno
import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

from resident_vm import (CONTROL_CASES, MODEL, RESIDENT_OUT, disk_digest, require, retained_qemu, sha)
from vm_trial import OUTPUT, decode, wire  # vm_trial sets the module path; its imports are reused
from post_wire import FORMAT

HANDOFF = 'workspace/public/src/mainline/s22plus_root_handoff_h0'
MODEL_DIR = MODEL.parent.name
CONTROL_DIR = 's22plus-single-mount-h0-20261202-1'
HANDSET = f'{CONTROL_DIR}/pid1'
STATION_VIRTIO = f'{CONTROL_DIR}/station-virtio/virtio_blk.ko'
STATION_KERNEL = 'analysis/s22plus-wifi-20261129'
STATION_KERNEL_SHA256 = '14f7d7588bcdd3cc35554d7d081ee08b2274f82679131296156e5684a7521b9c'
TIMEOUT = 900


def git(checkout, *args):
    return subprocess.run(['git', '-C', checkout, *args], check=True, capture_output=True, text=True).stdout.strip()


def stage(checkout):
    """Create the scratch checkout's private input shadow once. Returns the pinned main commit."""
    checkout = checkout.resolve(strict=True)
    private = OUTPUT.resolve(strict=True).parent
    require(not checkout.is_relative_to(private.parents[1]) and not private.is_relative_to(checkout),
            'the producer must be a separate scratch checkout of main')
    commit = git(checkout, 'rev-parse', 'HEAD')
    require(commit == git(Path(__file__).parent, 'rev-parse', 'main') and not git(checkout, 'status', '--porcelain'),
            'the scratch checkout must be a clean checkout of main')
    shadow = checkout/'workspace/private'
    outputs = shadow/'outputs'
    if not outputs.exists():
        outputs.mkdir(mode=0o700, parents=True)
        (shadow/'tools').symlink_to(private/'tools')
        (shadow/'analysis').mkdir(mode=0o700)
        (shadow/STATION_KERNEL).symlink_to(private/STATION_KERNEL)
        source = OUTPUT.resolve(strict=True)
        for entry in source.iterdir():
            if entry.name not in (MODEL_DIR, CONTROL_DIR):
                (outputs/entry.name).symlink_to(entry)
        for name in (MODEL_DIR, CONTROL_DIR):
            (outputs/name).mkdir(mode=0o700)
            for entry in (source/name).iterdir():
                if entry.name not in ('modeled.ext4', 'station-virtio'):
                    (outputs/name/entry.name).symlink_to(entry)
        subprocess.run(['cp', '--sparse=always', MODEL.resolve(strict=True), outputs/MODEL_DIR/'modeled.ext4'],
                       check=True)
        (outputs/CONTROL_DIR/'station-virtio').mkdir(mode=0o700)
        shutil.copyfile(source/STATION_VIRTIO, outputs/STATION_VIRTIO)
    require(sha((outputs/STATION_VIRTIO).read_bytes()) == sha((OUTPUT/STATION_VIRTIO).read_bytes()),
            'station virtio copy differs')
    return commit


def produce(checkout, root, case):
    """Run main's CLI for one signed control and copy the run to root/control-<case>."""
    require(case in CONTROL_CASES, 'unknown signed control')
    checkout, root = checkout.resolve(strict=True), root.resolve()
    require(root.is_relative_to(RESIDENT_OUT) and root != RESIDENT_OUT, 'resident-qemu-out output required')
    dest = root/f'control-{case}'
    require(not dest.exists(), 'new control directory required')
    commit = stage(checkout)
    outputs = checkout/'workspace/private/outputs'
    disk = outputs/MODEL_DIR/'modeled.ext4'
    run = outputs/'resident-control'/case
    run.parent.mkdir(mode=0o700, exist_ok=True)
    model = disk_digest(MODEL.resolve(strict=True))
    before = disk_digest(disk)
    kernel = checkout/'workspace/private'/STATION_KERNEL/'followup/station-pool-reserve/build/extracted/Image'
    require(sha(kernel.read_bytes()).hex() == STATION_KERNEL_SHA256, 'station kernel differs')
    qemu = retained_qemu()
    cmd = [sys.executable, checkout/HANDOFF/'vm_trial.py', disk, run, '--case', case,
           '--single-mount-handset', outputs/HANDSET, '--station-virtio', outputs/STATION_VIRTIO]
    start = time.monotonic()
    proc = subprocess.run(list(map(str, cmd)), cwd=checkout/HANDOFF, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=TIMEOUT)
    wall = round(time.monotonic() - start, 1)
    after = disk_digest(disk)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copytree(run, dest, symlinks=True)
    shutil.rmtree(run)
    receipt = dict(case=case, commit=commit, producer='main vm_trial.py CLI, unchanged, scratch checkout',
                   command=[str(c).replace(str(checkout), '<main-checkout>') for c in cmd], exit=proc.returncode,
                   stderr_tail=proc.stderr[-2000:].decode(errors='replace'), wall_seconds=wall,
                   model=model, before=before, after=after, station_kernel_sha256=STATION_KERNEL_SHA256,
                   qemu_sha256=sha((qemu/'usr/bin/qemu-system-aarch64').read_bytes()).hex())
    (dest/'producer.json').write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
    require(proc.returncode == 0, f'main harness failed for {case}')
    return receipt


def verify(run, case):
    """Rederive the control outcome from its authenticated records and the serial transcript."""
    key = (run/'key.bin').read_bytes()
    require(len(key) == 32, 'control key missing')
    identity = sha(b'S22PLUS-H0-VIRTIO-ONLY' + key)
    witness, module, post = ((run/name).read_bytes() for name in ('late.bin', 'module.bin', 'post.bin'))
    header = wire.HEADER.size
    require(len(module) == wire.result_size(22) and module[:header] == b'G0QDEV01' + witness[8:header] and
            hmac.compare_digest(module[-32:], wire.tag(key, identity, 20, module[:-32])),
            'unauthenticated module record')
    load, read, _ = struct.unpack_from('<III', module, header)
    proved = decode(post, witness, key, identity, vm=False)  # raises on any unauthenticated post record
    _, error, proof, device, root, init, flags = FORMAT.unpack_from(post, header)
    serial = (run/'serial.log').read_text(errors='replace')
    refused = any(line.startswith('G0Q_ROOT_REFUSED row=') for line in serial.splitlines())
    if case == 'normal':
        require(proved['installed_pid1'] and error == load == read == 0 and not refused, 'no installed proof')
        stage = 'installed-proof'
    elif case == 'wrong-board':
        require(not proof and load == error == errno.ENODEV, 'wrong board not refused at the module with ENODEV')
        stage = 'module'
    else:
        require(not proof and load == read == 0 and error == errno.ECANCELED and refused,
                'foreign tree not refused by the tree checker with ECANCELED')
        stage = 'tree'
    return dict(stage=stage, errno=error, load_errno=load, read_errno=read, installed_pid1=bool(proof),
                root_refused_on_serial=refused,
                mount_identity=dict(device=device, root_inode=root, init_inode=init, flags=flags) if proof else None)


if __name__ == '__main__':
    import argparse
    import concurrent.futures
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('checkout', type=Path, help='clean scratch checkout of main (git worktree add ... main)')
    cli.add_argument('root', type=Path, help='directory below workspace/private/resident-qemu-out')
    cli.add_argument('--case', action='append', choices=CONTROL_CASES)
    args = cli.parse_args()
    stage(args.checkout)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(produce, args.checkout, args.root, case) for case in args.case or CONTROL_CASES]
        print(json.dumps([job.result()['exit'] for job in jobs]))
