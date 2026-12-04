"""Boot installed SysVinit twice on a private disposable copy of a restored ext4."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import select
import stat
import subprocess
import tempfile
import time
import uuid

import resident_vm as vm
import root_table


def head(disk):
    with disk.open('rb') as stream:
        return stream.read(4096)


def entries(disk):
    out = subprocess.run([vm.DEBUGFS, '-R', 'ls -p /home/lab', disk], check=True, capture_output=True,
                         text=True).stdout
    return {line.split('/')[5]: line for line in out.splitlines() if line.startswith('/')}


def admission_binaries(out):
    table = root_table.build(vm.ROOT)
    binaries = []
    for after in (False, True):
        name = 'admit-after' if after else 'admit-before'
        build = out/(name+'-inputs')
        build.mkdir()
        scanner = vm.HERE/'root_admission.c'
        if after:
            key = 'home/lab/.s22-service-state-v1'
            vm.require(key not in table, 'service name present in baseline')
            # Fixed wire value is hex nonce, hyphen, boot UUID, hyphen and hex filesystem UUID.
            size = 32 + 1 + 36 + 1 + 32
            table[key] = root_table.Entry(stat.S_IFREG | 0o600, 1000, 1000, size, size,
                                          digest='M4_SERVICE_DIGEST', links=1)
            scanner = vm.HERE/'resident/file_service_admission.c'
        rendered = root_table.render(table)
        if after:
            vm.require(rendered.count('"M4_SERVICE_DIGEST"') == 1, 'unique dynamic service digest')
            rendered = rendered.replace('"M4_SERVICE_DIGEST"', 'service_digest')
        (build/'installed-tree.h').write_text(rendered)
        binary = out/name
        subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-static', '-s',
                        '-Werror=implicit-function-declaration', '-I', build, scanner, '-o', binary], check=True)
        vm.require('ARM aarch64' in subprocess.check_output(['file', binary], text=True), 'ARM64 scanner')
        binaries.append((name, stat.S_IFREG | 0o500, binary.read_bytes(), 0, 0))
    return binaries


def capture(cmd, env, output, disk, baseline, init_inode, *, reject=None):
    nonce = secrets.token_hex(16)
    boot_ids = []
    services = []
    trees = []
    releases = []
    value = None
    post_write = None
    pending = b''
    total = 0
    deadline = time.monotonic() + 100
    with output.open('xb') as log, subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                     stderr=subprocess.STDOUT, env=env) as guest:
        try:
            while time.monotonic() < deadline:
                if not select.select([guest.stdout], [], [], 1)[0]:
                    continue
                chunk = os.read(guest.stdout.fileno(), 8192)
                if not chunk:
                    break
                log.write(chunk)
                log.flush()
                total += len(chunk)
                vm.require(total <= 256 * 1024, 'serial output bound')
                pending += chunk
                while b'\n' in pending:
                    line, pending = pending.split(b'\n', 1)
                    words = line.decode(errors='replace').strip().split()
                    if words[:2] == ['M4', 'FAIL']:
                        raise ValueError(' '.join(words))
                    if words[:2] == ['M4', 'HELLO']:
                        _, _, boot, fsid = words
                        vm.require(str(uuid.UUID(boot)) == boot and boot not in boot_ids and len(boot_ids) < 2 and
                                   fsid == baseline[1128:1144].hex(), 'boot/volume identity')
                        phase = 'R' if boot_ids else 'W'
                        if phase == 'W':
                            vm.require(head(disk) == baseline, 'initial first block')
                            value = f'{nonce}-{boot}-{fsid}'
                        else:
                            vm.require(post_write is not None and head(disk) == post_write, 'clean post-write receipt')
                        boot_ids.append(boot)
                        expected = hashlib.sha256(baseline if phase == 'W' else post_write).hexdigest()
                        if reject:
                            phase = 'R'
                            if reject == 'first-block-ro-before-mount':
                                expected = ('1' if expected[0] == '0' else '0') + expected[1:]
                        guest.stdin.write(f'{phase} {boot} {value} {expected}\n'.encode())
                        guest.stdin.flush()
                    if words[:2] == ['M4', 'REFUSED']:
                        vm.require(reject and words[2:] == [reject] and
                                   len(boot_ids) == 1 and not services and not releases, 'unexpected refusal')
                        vm.require(guest.wait(timeout=10) == 0 and head(disk) == baseline, 'refusal shutdown')
                        return {'refused': reject}
                    if words[:2] == ['M4', 'TREE']:
                        vm.require(not reject and len(trees) < 2 and len(boot_ids) == len(trees) + 1 and
                                   words[2:] == [['W', 'R'][len(trees)]], 'protected tree admission')
                        trees.append(words[2])
                    if words[:2] == ['M4', 'SERVICE']:
                        phase = ['W', 'R'][len(services)]
                        vm.require(len(trees) == len(boot_ids) == len(services) + 1 and len(releases) == len(services) and
                                   words[2:] == [phase, value, str(init_inode)], 'installed service evidence')
                        services.append(phase)
                    if words[:2] == ['M4', 'CLOSED']:
                        phase = ['W', 'R'][len(releases)]
                        vm.require(len(services) == len(releases) + 1 and words[2] == phase, 'service before release')
                        writes, sectors = map(int, words[3:5])
                        vm.require(words[5:] == [hashlib.sha256(head(disk)).hexdigest()], 'guest release digest')
                        if phase == 'W':
                            vm.require(writes > 0 and sectors > 0, 'missing disk write')
                            post_write = head(disk)
                            vm.require(post_write != baseline and post_write[1082:1084] == b'\x01\x00' and
                                       not post_write[1120] & 4, 'post-write ext4 state')
                            # Persist the closed-state evidence before releasing the one reboot.
                            with (output.parent/'boot-a-closed.json').open('x') as receipt:
                                json.dump(dict(boot=boot_ids[0], disk_sha256=words[5],
                                               file_sha256=hashlib.sha256(value.encode()).hexdigest()), receipt)
                                receipt.flush()
                                os.fsync(receipt.fileno())
                            directory = os.open(output.parent, os.O_DIRECTORY | os.O_RDONLY)
                            try:
                                os.fsync(directory)
                            finally:
                                os.close(directory)
                            guest.stdin.write(f'NEXT {value} {words[5]}\n'.encode())
                            guest.stdin.flush()
                        else:
                            vm.require(writes == sectors == 0 and head(disk) == post_write, 'read-only boot changed')
                        releases.append({'phase': phase, 'writes': writes, 'sectors': sectors})
            vm.require(guest.wait(timeout=3) == 0 and services == ['W', 'R'] and len(releases) == 2,
                       'incomplete two-boot evidence')
        finally:
            if guest.poll() is None:
                guest.kill()
                guest.wait()
    return dict(admitted_trees=trees, releases=releases, value_sha256=hashlib.sha256(value.encode()).hexdigest(),
                closed_first_block_sha256=hashlib.sha256(post_write).hexdigest())


def qualify(receipt):
    evidence = json.loads(receipt.read_bytes())
    source = Path(evidence['root']).resolve(strict=True)
    vm.require(evidence['status'] == 'RESTORABLE_FILE_COPY_VERIFIED' and source.is_file() and
               source.is_relative_to(receipt.resolve().parent), 'expected private restored root')
    out = Path(tempfile.mkdtemp(prefix='s22plus-m4-sysv-', dir=vm.ROOT/'workspace/private/outputs'))
    print(out, flush=True)
    disk = out/'working.ext4'
    initial = vm.disk_digest(source)
    baseline = head(source)
    truth = vm.host_truth(source)
    previous = entries(source)
    name = '.s22-service-state-v1'
    vm.require(previous and name not in previous, 'initial service directory')
    subprocess.run(['cp', '--reflink=auto', '--sparse=always', source, disk], check=True)
    vm.require(not source.samefile(disk), 'independent disk')
    exe = out/'m4'
    subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-static',
                    '-s', vm.HERE/'resident/file_service_vm.c', '-o', exe], check=True)
    info = subprocess.check_output(['file', exe], text=True)
    vm.require('ARM aarch64' in info and 'statically linked' in info, 'ARM64 helper')
    files = [(d, stat.S_IFDIR | 0o755, b'', 0, 0) for d in ('newroot', 'proc', 'sys', 'dev')]
    files.extend([('dev/console', stat.S_IFCHR | 0o600, b'', 5, 1),
                  ('init', stat.S_IFREG | 0o500, exe.read_bytes(), 0, 0),
                  ('disk.ko', stat.S_IFREG | 0o400, vm.VIRTIO.read_bytes(), 0, 0)])
    files.extend(admission_binaries(out))
    image = out/'init.cpio.gz'
    image.write_bytes(vm.archive(files))
    qemu = vm.retained_qemu()
    cmd = vm.command(qemu, image, disk, 'normal')
    cmd.remove('-no-reboot')
    index = cmd.index('-drive') + 1
    vm.require(cmd[index] == f'if=none,id=d,file={disk},format=raw,readonly=on', 'disposable drive binding')
    cmd[index] = f'if=none,id=d,file={disk},format=raw,readonly=off'
    env = dict(os.environ, LD_LIBRARY_PATH=str(qemu/'usr/lib/x86_64-linux-gnu'))
    result = capture(cmd, env, out/'serial.log', disk, baseline, truth['init'])
    # A separate cold boot can only read this disk. Send a deliberately stale receipt.
    cmd[index] = f'if=none,id=d,file={disk},format=raw,readonly=on'
    result['refusals'] = []
    for reason in ('first-block-ro-before-mount', 'protected-tree-before-init'):
        # The second control has the right block digest but a new, wrong service value.
        negative = capture(cmd, env, out/(reason+'.log'), disk, head(disk), truth['init'], reject=reason)
        vm.require(negative.get('refused') == reason, 'unexpected negative control')
        result['refusals'].append(reason)
    now = entries(disk)
    vm.require(now.pop(name, None) and now == previous, 'unexpected directory change')
    with (out/'fsck.log').open('xb') as log:
        subprocess.run(['e2fsck', '-fn', disk], check=True, stdout=log, stderr=subprocess.STDOUT)
    vm.require(vm.disk_digest(source) == initial, 'restored source changed')
    result.update(status='PASS_H0_INSTALLED_SYSV_FILE_RETENTION', source_digest=initial,
                  service_uid=1000, parent_delta=1, boots=2)
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path)
    qualify(parser.parse_args().receipt)
