"""H0 only. Resident-mode cases on the retained ARM64 QEMU: no observer, host permit or recovery socket.

Each case boots one disposable guest from a fresh initramfs whose PID 1 is resident/guest.c.
The guest uses the actual root_admission, exec_view and pid1_transition helpers and the
installed SysVinit on the read-only virtio model disk. It reports one "RV ..." line per fact
on the serial port. This module bounds, parses and validates those facts and writes one
bounded result.json per case. The signed-exchange control is produced by unchanged main code
(resident_control.py) and only read and checked here. The SMP-reviewed modules (build, vm_trial,
single_mount_vm) are imported, never modified; resident hooks live in this module.
"""
from collections import defaultdict
import concurrent.futures
import errno
import gzip
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import stat
import subprocess
import sys
import time
import uuid

import exec_seal
import root_table
from build import ROOT
from handset_build import replace
from vm_trial import BASE1_QEMU_SHA256, HERE, KERNEL, OUTPUT, QEMU, VIRTIO, sha

RESIDENT_OUT = ROOT/'workspace/private/resident-qemu-out'
FLOOR_KERNEL_SHA256 = '5139aab548d194bc078f1cfdcff5f8273eb7613a674c7e6f0ba6ae42d15c42a5'

# case -> (terminal stage, errno, clean release verdict)
CASES = {
    'normal': ('teardown', 0, True),
    'held-claim': ('mount', errno.EBUSY, False),
    'claim-released': ('teardown', 0, True),
    'wrong-media': ('digest', errno.EBADMSG, False),
    'teardown-busy': ('teardown', errno.EBUSY, False),
    'teardown-clean': ('teardown', 0, True),
    'run-bytes': ('run-bytes', errno.ENOSPC, True),
    'run-inodes': ('run-inodes', errno.ENOSPC, True),
    'log-growth': ('teardown', 0, True),
    'log-full': ('teardown', 0, True),
}
MEDIA_BYTES = 205576470528
VIRTIO_SHA256 = 'd6f030d0f5dcf19a094a3fd39dbe29996267b985c2e2f296fed5a803a1101838'
MODEL = OUTPUT/'s22plus-installed-sysv-handoff-h0-20261202-1/modeled.ext4'
# Frozen from the good model before any substitute disk exists; never from the substitute.
MODEL_FIRST_BLOCK = 'a919ddf3ac2c081316dcc8029758d4044bfa71f16fad0bdb85aaaebb5b5fb4df'
CLAIM_FIXTURES = OUTPUT/'s22plus-ro-pid1-h0-20261202-1/claim-vm'
CLAIM_FILES = ('claimprobe.c', 'run.py', 'result.json')
CONTROL_CASES = ('normal', 'foreign-marker', 'wrong-board')
CONTROL_EXPECT = {'normal': ('installed-proof', 0, True), 'foreign-marker': ('tree', errno.ECANCELED, False),
                  'wrong-board': ('module', errno.ENODEV, False)}
# virtio_blk takes a dynamic block major; on the retained kernels it is the first one (254) and the
# whole disk is minor 0. The same value is carried by the HMAC-authenticated signed-control record,
# which suite() cross-checks. Root and init inodes are read on the host from the image itself.
VIRTIO_BLK_DEV = os.makedev(254, 0)
DEBUGFS = Path('/usr/sbin/debugfs')
CAPTURE_LIMIT = 64 * 1024
OUTPUT_LIMIT = 64 * 1024
LOG_CASES = ('log-growth', 'log-full')
RUN_CASES = ('run-bytes', 'run-inodes')
TEARDOWN_CASES = ('teardown-busy', 'teardown-clean')
RING_CAPACITIES = (8, 16, 32)
RECORD = 1024
CYCLE = 128
# Section 2 writable RAM budget, used as the tmpfs sizes under test: (bytes, inodes).
BUDGET = {'run': (65536, 32), 'service': (131072, 64), 'logs': (65536, 32)}
PID1_FD_TARGETS = {'/run/initctl', '/dev/console', '/dev/null'}
CHILD_MOUNTS = 1 + 5 + 7  # shutdown re-exec bind, five executable views, seven RAM overlays


def require(condition, message):
    if not condition:
        raise ValueError(message)


def evidence(raw):
    """Parse bounded guest serial output into ordered event rows."""
    require(len(raw) <= CAPTURE_LIMIT, 'oversize guest transcript')
    rows = defaultdict(list)
    order = 0
    for line in raw.splitlines():
        if not line.startswith(b'RV '):
            continue
        try:
            event, *fields = line.decode('ascii').split()[1:]
        except (UnicodeDecodeError, ValueError):
            raise ValueError('malformed guest line') from None
        pairs = [field.split('=', 1) for field in fields]
        require(all(len(pair) == 2 and all(pair) for pair in pairs), 'malformed guest fields')
        row = dict(pairs)
        require(len(row) == len(pairs) and 'order' not in row, 'duplicate guest field')
        row['order'] = order
        order += 1
        rows[event].append(row)
    return rows


def one(rows, event):
    require(len(rows[event]) == 1, f'expected one {event} event')
    return rows[event][0]


def none(rows, *events):
    return not any(rows[event] for event in events)


def counts(row):
    return tuple(int(row[k]) for k in ('unit', 'blocks', 'free', 'inodes', 'ifree'))


def ordered(*rows):
    return all(a['order'] < b['order'] for a, b in zip(rows, rows[1:]))


def host_truth(disk):
    """Root and installed-init inode numbers read on the host from the image (debugfs, read-only open)."""
    inodes = {}
    for name, path in (('root', '/'), ('init', '/usr/sbin/init')):
        out = subprocess.run([DEBUGFS, '-R', f'stat {path}', disk], check=True, capture_output=True, text=True,
                             timeout=60).stdout
        match = [line.split() for line in out.splitlines() if line.startswith('Inode: ')]
        require(len(match) == 1 and match[0][2:4] == ['Type:', 'directory' if name == 'root' else 'regular'],
                f'host could not read the {name} inode')
        inodes[name] = int(match[0][1])
    return dict(dev=VIRTIO_BLK_DEV, root=inodes['root'], init=inodes['init'], source='debugfs ' + str(DEBUGFS))


def disk_digest(path):
    """SHA-256 over every allocated extent (offset, length, bytes) plus the apparent size."""
    import hashlib
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY)
    try:
        size = os.fstat(fd).st_size
        h.update(size.to_bytes(8, 'little'))
        offset = data = 0
        while offset < size:
            try:
                start = os.lseek(fd, offset, os.SEEK_DATA)
            except OSError as error:
                if error.errno == errno.ENXIO:
                    break
                raise
            end = os.lseek(fd, start, os.SEEK_HOLE)
            h.update(start.to_bytes(8, 'little') + (end - start).to_bytes(8, 'little'))
            os.lseek(fd, start, os.SEEK_SET)
            remaining = end - start
            while remaining:
                chunk = os.read(fd, min(remaining, 1 << 20))
                require(chunk, 'short read while hashing the disk')
                h.update(chunk)
                remaining -= len(chunk)
            data += end - start
            offset = end
    finally:
        os.close(fd)
    return dict(sha256=h.hexdigest(), apparent_bytes=size, data_bytes=data)


def retained_qemu():
    # A linked worktree keeps the outputs link; the retained tools sit beside its target.
    qemu = QEMU if QEMU.is_dir() else OUTPUT.resolve().parent/'tools/qemu-arm64-10.2.1/root'
    require(sha((qemu/'usr/bin/qemu-system-aarch64').read_bytes()).hex() == BASE1_QEMU_SHA256,
            'retained qemu-system-aarch64 differs')
    return qemu


def build_components(output):
    """build.build(model=True) for the resident output root; build.py itself stays pinned."""
    output = output.resolve()
    require(output.is_relative_to(RESIDENT_OUT), 'generated seals contain private paths')
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    marker = hashlib.sha256(bytes(64)).hexdigest()
    (output/'installed-tree.h').write_text(root_table.render(root_table.build(ROOT, vm_marker=marker)))
    (output/'installed-elf-seal.h').write_text(exec_seal.render(ROOT, ssh=False))
    for source in ('root_admission', 'exec_view', 'pid1_transition', 'witness', 'coordinator'):
        exe = output/source
        subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-static', '-s',
                        '-Werror=implicit-function-declaration', '-I', output, HERE/(source + '.c'),
                        '-o', exe], check=True)
        info = subprocess.check_output(['file', exe], text=True)
        require('ARM aarch64' in info and 'statically linked' in info, info)


def first_block(disk):
    with disk.open('rb') as stream:
        block = stream.read(4096)
    require(len(block) == 4096, 'the VM fixture must supply a complete first block')
    return hashlib.sha256(block).hexdigest()


def resident_media(digest):
    """Instrument the existing held-FD path (media.c.inc) without changing the signed producer."""
    block = bytes.fromhex(digest)
    require(len(block) == 32, 'a frozen SHA-256 digest is required')
    media = (HERE/'media.c.inc').read_text()
    media = replace(media, '/sys/module/g0q_ml030/parameters/handoff_partition', '/sys/class/block/vda/dev')
    a = media.index('static const uint8_t block[] = {')
    b = media.index('};', a) + 2
    media = replace(media, media[a:b], 'static const uint8_t block[] = {'+', '.join(map(str, block))+'};')
    media = replace(media, '    if (!e) {\n        if (now_ms()',
                    '    if (!e) {\n        media_stage = "digest";\n'
                    '        event("identity dev=%llu ro=%d logical=%d bytes=%llu",'
                    ' (unsigned long long)dev,ro,logical,bytes);\n        if (now_ms()')
    media = replace(media, '            if (!g_equal(digest,block,32)) e = EBADMSG;',
                    '            report_digest(digest);\n            if (!g_equal(digest,block,32)) e = EBADMSG;')
    media = replace(media, '        char path[64];',
                    '        media_stage = "claim";\n        e = claim_barrier();\n    }\n    if (!e) {\n'
                    '        media_stage = "mount";\n        event("mount_attempt");\n        char path[64];')
    media = replace(media, '    if (!e && (stat(', '    if (!e) media_stage = "mount-check";\n    if (!e && (stat(')
    return media


def capacity(rows):
    samples = {}
    for row in rows['capacity']:
        key = (row['phase'], row['pool'])
        require(key not in samples, 'duplicate capacity sample')
        unit, blocks, free, inodes, ifree = samples[key] = counts(row)
        require((unit * blocks, inodes) == BUDGET[row['pool']] and 0 <= free <= blocks and 0 <= ifree <= inodes,
                'tmpfs size or counter outside the section-2 budget')
    return samples


def child_roles(rows):
    roles = defaultdict(list)
    for row in rows['child']:
        roles[row['role']].append(row)
    return roles


def validate_media(rows, case, frozen, actual, truth):
    boot = one(rows, 'boot')
    require(boot['case'] == case and str(uuid.UUID(boot['id'])) == boot['id'], 'boot identity')
    module, identity, digest = one(rows, 'module'), one(rows, 'identity'), one(rows, 'digest')
    terminal = one(rows, 'terminal')
    require(ordered(boot, module, identity, digest, terminal), 'media evidence order')
    require(module['errno'] == '0' and identity['ro'] == '1' and identity['logical'] == '4096' and
            int(identity['dev']) > 0 and int(identity['bytes']) == MEDIA_BYTES, 'failed media prerequisites')
    require(int(identity['dev']) == truth['dev'], 'admitted device number differs from the virtio whole disk')
    baseline = one(rows, 'disk_baseline')
    require(baseline['writes'] == '0' and ordered(module, baseline, identity), 'disk written before the media checks')
    require(digest['sha256'] == actual, 'measured guest digest differs from the attached fixture')
    stage, code, clean = CASES[case]
    require((terminal['stage'], int(terminal['errno']), terminal['clean']) == (stage, code, str(int(clean))),
            'wrong terminal stage, errno or clean-release verdict')
    return boot, identity, digest, terminal


def validate_refusal(rows, case, stage, code):
    refusal = one(rows, 'refusal')
    require((refusal['stage'], int(refusal['errno']), refusal['ext4_mounts']) == (stage, code, '0'),
            'refusal stage, errno or a surviving ext4 mount')
    require(none(rows, 'mount', 'transition', 'join', 'service', 'work', 'shutdown_actor', 'unmount', 'release'),
            'a refusal reached installed proof or service start')
    return refusal


def validate_positive(rows, case, identity, digest, terminal, truth):
    attempt = one(rows, 'mount_attempt')
    require([row['phase'] for row in rows['mount']] == ['mounted', 'prepared', 'installed'], 'mount progression')
    mounted, prepared, installed = rows['mount']
    roles = child_roles(rows)
    tree, view = one(roles, 'tree'), one(roles, 'exec-view')
    require(tree['status'] == view['status'] == '0', 'tree or executable-view checker failed')
    require(ordered(digest, attempt, mounted, tree, view, prepared, installed), 'checker order')
    require(all(mounted[k] == prepared[k] == installed[k] for k in ('dev', 'root', 'init', 'id')) and
            installed['dev'] == identity['dev'] and installed['root'] == '2' and int(installed['init']) > 2 and
            mounted['exec_id'] == mounted['id'] and prepared['exec_id'] == installed['exec_id'] != installed['id'],
            'mounted root/exe does not join installed PID 1')
    require((int(installed['dev']), int(installed['root']), int(installed['init'])) ==
            (truth['dev'], truth['root'], truth['init']), 'installed root/init differ from the host-read image')
    transition = one(rows, 'transition')
    require(transition['ext4_mounts'] == '6' and transition['writes'] == '0' and transition['order'] < installed['order'],
            'more than one ext4 mount plus five executable views before exec')
    join = one(rows, 'join')
    require((join['dev'], join['root'], join['init'], join['flags']) ==
            (installed['dev'], installed['root'], installed['init'], '15'), 'post_result tuple')
    views = one(rows, 'views')
    require((views['roots'], views['binds'], views['flags']) == ('1', '5', '15'), 'unexpected ext4 views')
    audit = one(rows, 'audit')
    require(all(audit[k] == '0' for k in ('unexpected', 'sockets', 'ram_maps', 'old_holders', 'kernel_ram_root',
                                          'not_installed')) and
            int(audit['users']) >= 2, 'reference audit')
    require(rows['pid1_fd'] and {row['target'] for row in rows['pid1_fd']} <= PID1_FD_TARGETS, 'PID 1 fd audit')
    service = one(rows, 'service')
    work, reaped = one(rows, 'work'), one(rows, 'service_reaped')
    state, actor = one(rows, 'shutdown_state'), one(rows, 'shutdown_actor')
    writes, mounts, unmount = one(rows, 'disk_writes'), one(rows, 'child_mounts'), one(rows, 'unmount')
    require(service['parent'] == '1' and reaped['pid'] == service['pid'] and reaped['by'] == 'installed-init' and
            reaped['stopped'] == '1', 'service not parented, stopped and reaped by installed init')
    require(ordered(installed, join, views, audit, service, work, reaped, state, actor, writes, mounts, unmount,
                    terminal), 'ownership order')
    require(state['usable'] == '1' and state['writes'] == '0' and writes['count'] == '0' and writes['baseline'] == '0',
            'shutdown reserve or spill')
    require(actor['installed_maps'] == '0' and actor['killed'] == '0' and actor['installed_dev'] == identity['dev']
            and actor['ram_dev'] != actor['installed_dev'], 'RAM shutdown actor still references the installed root')
    require(mounts['removed'] == str(CHILD_MOUNTS) and mounts['ext4_views'] == '1', 'child mounts remain')
    busy = case == 'teardown-busy'
    require(int(unmount['errno']) == (errno.EBUSY if busy else 0), 'ordinary unmount result')
    holders = rows['holder']
    if case in TEARDOWN_CASES:
        held = one(rows, 'teardown_holder')
        done = one(roles, 'teardown-holder')
        require(held['pid'] == done['pid'] and done['status'] == '0' and held['dev'] == identity['dev'] and
                ordered(mounts, held, unmount), 'teardown holder placement')
        if busy:
            report = one(rows, 'busy')
            require({(h['pid'], h['ref']) for h in holders} == {(held['pid'], 'cwd'), (held['pid'], 'fd' + held['fd'])}
                    and len(holders) == 2 and unmount['holders_before'] == '2' and
                    (report['holders'], report['identified'], report['still_mounted'], report['lazy_detach']) ==
                    ('2', '2', '1', '0') and ordered(unmount, report, done, terminal) and not rows['release'],
                    'busy unmount without identified holder, or a clean verdict')
        else:
            require(ordered(held, done, unmount), 'holder not released and reaped before unmount')
    if not busy:
        require(not holders and unmount['holders_before'] == '0', 'unexpected holder of the installed root')
        release = one(rows, 'release')
        require((release['ext4_mounts'], release['exclusive_reopen_errno']) == ('0', '0') and
                ordered(unmount, release, terminal), 'no verified release')
    return dict(mounted=mounted, prepared=prepared, installed=installed, join=join, views=views, audit=audit,
                pid1_fds=rows['pid1_fd'], service=service, work=work, reaped=reaped, actor=actor,
                child_mounts=mounts, unmount=unmount, holders=holders)


def validate_capacity(rows, case, samples):
    pools = tuple(BUDGET)
    phases = ('startup', 'refused', 'after', 'shutdown') if case in RUN_CASES else ('startup', 'ready', 'peak', 'shutdown')
    for phase in phases:
        for pool in pools:
            require((phase, pool) in samples, f'missing capacity sample {phase}/{pool}')
    extra = {key for key in samples if key[0] not in phases}
    expected_extra = {(f'ring{cap}-{p}', 'logs') for cap in RING_CAPACITIES for p in ('ready', 'peak', 'released')}
    require(extra == (expected_extra if case in LOG_CASES else set()), 'unexpected capacity samples')
    require(all(samples[phase, 'run'][2] > 0 and samples[phase, 'run'][4] > 0 for phase in phases),
            'shutdown allocation exhausted')


def validate_run(rows, case, samples):
    work, exhaustion = one(rows, 'work'), one(rows, 'exhaustion')
    roles = child_roles(rows)
    filler, listener = one(roles, 'filler'), one(roles, 'listener')
    _, blocks, free, inodes, ifree = samples['refused', 'service']
    if case == 'run-bytes':
        require((exhaustion['kind'], exhaustion['errno']) == ('bytes', str(errno.ENOSPC)) and
                int(exhaustion['objects']) == blocks, 'one file did not fill exactly the byte budget')
        require(free == 0 < ifree, 'blocks not exhausted or no inode left')
        step = 'state-write'
    else:
        require((exhaustion['kind'], exhaustion['errno']) == ('inodes', str(errno.ENOSPC)) and
                int(exhaustion['objects']) == inodes - 1, 'empty files did not consume exactly the inode budget')
        require(ifree == 0 < free, 'inodes not exhausted or no block left')
        step = 'mkdir'
    require((work['stage'], work['errno'], work['ready'], work['bound'], work['failed_step']) ==
            (case, str(errno.ENOSPC), '0', '0', step), 'listener reported ready or failed at another step')
    require(filler['status'] == '0' and int(listener['status']) == errno.ENOSPC << 8 and
            ordered(exhaustion, listener, work), 'failed start not reaped with its errno')
    return dict(exhaustion=exhaustion, refused_service=dict(free_blocks=free, free_inodes=ifree))


def validate_log(rows, case, samples):
    work = one(rows, 'work')
    require((work['errno'], work['ready'], work['bound']) == ('0', '1', '1'), 'listener never ready')
    expected = [('usb-start', '198.18.10.1', '1'), ('lan-start', '198.18.11.10', '1'),
                ('lan-stale', '198.18.11.10', '0'), ('usb-disconnect', '198.18.10.1', '1'),
                ('lan-rebind', '198.18.11.17', '1'), ('usb-rebind', '198.18.10.1', '1')]
    rings, summary = defaultdict(list), {}
    for row in rows['ring']:
        rings[int(row['cap'])].append(row)
    full = case == 'log-full'
    startup = samples['startup', 'logs']
    require(sorted(rings) == list(RING_CAPACITIES), 'missing ring capacity')
    for cap in RING_CAPACITIES:
        sessions = [(r['phase'], r['address'], r['connected']) for r in rows['session'] if r['cap'] == str(cap)]
        require(sessions == expected, f'ring {cap}: missing USB availability, stale-LAN refusal or fresh LAN session')
        ring = rings[cap]
        require([r['phase'] for r in ring] == ['start', 'disconnect', 'rebind'] and
                all(int(r['payload']) == cap * RECORD <= 32768 for r in ring), f'ring {cap}: phases or payload')
        dropped = [int(r['dropped']) for r in ring]
        require(all(a < b for a, b in zip(dropped, dropped[1:])) and dropped[0] > 0,
                f'ring {cap}: dropped count did not increase')
        for k, r in enumerate(ring, 1):
            records, over, lost = int(r['records']), int(r['overwritten']), int(r['producer_dropped'])
            require(over == max(0, records - cap) and records + lost == CYCLE * k and
                    int(r['dropped']) == over + lost, f'ring {cap}: record accounting')
            require(int(r['spill_refused']) == (k if full else 0), f'ring {cap}: spill accounting')
        if full:
            require(int(ring[1]['producer_dropped']) > int(ring[0]['producer_dropped']) and
                    int(ring[0]['producer_dropped']) == 0, f'ring {cap}: stalled sink did not drop at the producer')
            pressure = [r for r in rows['log_pressure'] if r['cap'] == str(cap)]
            require(len(pressure) == 1 and pressure[0]['errno'] == str(errno.ENOSPC),
                    f'ring {cap}: log pool was not filled')
        else:
            require(all(r['producer_dropped'] == '0' for r in ring), f'ring {cap}: producer blocked or dropped')
        ready, peak, released = (samples[f'ring{cap}-{p}', 'logs'] for p in ('ready', 'peak', 'released'))
        unit, blocks, free, inodes, ifree = ready
        require(ready == peak, f'ring {cap}: allocated log bytes or inodes changed under load')
        require(released == startup, f'ring {cap}: log pool did not return to its startup footprint')
        used_blocks, used_inodes = blocks - free, inodes - ifree
        ring_blocks = cap * RECORD // unit + 1  # ring + fixed counter page
        if full:
            require(free == 0 and used_inodes == 4, f'ring {cap}: sink not full')
        else:
            require(used_blocks == ring_blocks and used_inodes == 3, f'ring {cap}: footprint beyond ring+counters')
        summary[cap] = dict(dropped=dropped, used_blocks=used_blocks, used_inodes=used_inodes,
                            producer_dropped=[int(r['producer_dropped']) for r in ring])
    require(samples['peak', 'logs'] == samples[f'ring{RING_CAPACITIES[-1]}-peak', 'logs'],
            'global peak not sampled at the largest ring before release')
    if not full:
        require(not rows['log_pressure'], 'unexpected log pressure')
    roles = child_roles(rows)
    require(len(roles['producer']) == len(roles['logger']) == 3 * len(RING_CAPACITIES) and
            all(r['status'] == '0' for r in roles['logger']) and
            all((int(r['status']) & 0x7f) == 0 for r in roles['producer']), 'producer/logger not reaped cleanly')
    return summary


def validate(rows, case, frozen, actual, truth):
    """Raise ValueError unless every fact required for this case holds. Return a bounded summary."""
    require(not rows['unexpected'], 'guest invariant failed: ' + ' '.join(
        f"{r.get('stage')}/{r.get('errno')}" for r in rows['unexpected'][:4]))
    require(frozen == MODEL_FIRST_BLOCK, 'expected digest was not frozen from the good model')
    boot, identity, digest, terminal = validate_media(rows, case, frozen, actual, truth)
    roles = child_roles(rows)
    summary = dict(boot=boot['id'], identity=identity, digest=digest['sha256'], terminal=terminal)
    if case == 'wrong-media':
        require(actual != frozen and none(rows, 'mount_attempt', 'claim', 'child'), 'wrong media reached the mount')
        summary['refusal'] = validate_refusal(rows, case, 'digest', errno.EBADMSG)
        return summary
    require(actual == frozen, 'accepted digest differs from the frozen good model')
    attempt = one(rows, 'mount_attempt')
    if case in ('held-claim', 'claim-released'):
        claim, done = one(rows, 'claim'), one(roles, 'claim')
        require(claim['pid'] == done['pid'] and int(claim['fd']) > 2 and done['status'] == '0' and
                claim['second_exclusive_errno'] == str(errno.EBUSY), 'claim was not an acknowledged exclusive hold')
        if case == 'held-claim':
            through = one(rows, 'claim_held_through')
            require((through['stage'], through['errno']) == ('mount', str(errno.EBUSY)) and
                    ordered(digest, claim, attempt, through, done, terminal), 'claim not held through the mount')
            require(set(roles) == {'claim'}, 'held claim started another child')
            summary.update(claim=claim, refusal=validate_refusal(rows, case, 'mount', errno.EBUSY))
            return summary
        require(ordered(digest, claim, done, attempt) and not rows['claim_held_through'],
                'claim not released and reaped before the mount')
        summary['claim'] = claim
    require(not rows['refusal'], 'positive case refused')
    summary.update(validate_positive(rows, case, identity, digest, terminal, truth))
    samples = capacity(rows)
    validate_capacity(rows, case, samples)
    if case in RUN_CASES:
        summary.update(validate_run(rows, case, samples))
    elif case in LOG_CASES:
        summary['rings'] = validate_log(rows, case, samples)
    else:
        work = summary['work']
        require((work['stage'], work['errno'], work['ready'], work['bound']) == ('service', '0', '1', '1'),
                'service did not become ready')
    expected_roles = {'tree', 'exec-view', 'listener'} | (
        {'claim'} if case == 'claim-released' else {'teardown-holder'} if case in TEARDOWN_CASES else
        {'filler'} if case in RUN_CASES else {'network-peer', 'session', 'producer', 'logger'} if case in LOG_CASES
        else set())
    require(set(roles) == expected_roles, 'unexpected child roles')
    require(all(r['status'] == '0' for role, items in roles.items() for r in items
                if role not in ('listener', 'producer')), 'a child failed')
    return summary


def archive(files):
    data = bytearray()
    for inode, (name, mode, content, major, minor) in enumerate((*files, ('TRAILER!!!', 0, b'', 0, 0)), 1):
        path = name.encode() + b'\0'
        fields = (inode, mode, 0, 0, 1, 0, len(content), 0, 0, major, minor, len(path), 0)
        data.extend(b'070701' + ''.join(f'{n:08x}' for n in fields).encode() + path)
        data.extend(b'\0' * (-len(data) % 4))
        data.extend(content)
        data.extend(b'\0' * (-len(data) % 4))
    return gzip.compress(bytes(data), mtime=0)


def copy_claim_fixtures(out):
    """Copy (never edit) the retained claim-VM source, launcher and result; pin both sides."""
    dest = out/'retained-claim-vm'
    dest.mkdir()
    pins = {}
    for name in CLAIM_FILES:
        original = CLAIM_FIXTURES/name
        before = sha(original.read_bytes()).hex()
        shutil.copyfile(original, dest/name)
        require(sha((dest/name).read_bytes()).hex() == before == sha(original.read_bytes()).hex(),
                'retained claim fixture changed during copy')
        pins[name] = before
    return pins


def case_header(case):
    names = ', '.join(name.upper().replace('-', '_') for name in CASES)
    return (f'enum {{ {names} }};\n#define RESIDENT_CASE {case.upper().replace("-", "_")}\n'
            f'#define RESIDENT_CASE_NAME "{case}"\n')


def prepare_case(disk, out, case):
    require(disk == MODEL.resolve(strict=True) and disk.stat().st_size == MEDIA_BYTES, 'retained good model required')
    # Freeze the good identity before selecting or creating any replacement media.
    frozen = first_block(disk)
    require(frozen == MODEL_FIRST_BLOCK, 'retained good model first block changed')
    pins = {'expected_first_block': frozen, 'model_bytes': disk.stat().st_size}
    (out/'expected-media.json').write_text(json.dumps(pins, indent=2)+'\n')
    if case == 'wrong-media':
        replacement = out/'wrong-model.ext4'
        subprocess.run(['cp', '--reflink=auto', '--sparse=always', disk, replacement], check=True, timeout=120)
        with replacement.open('r+b') as stream:
            byte = stream.read(1)
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
        require(replacement.stat().st_size == MEDIA_BYTES and first_block(replacement) != frozen, 'wrong-media fixture')
        pins['substitute'] = dict(derivation='good model copy with byte 0 xor 0x01 (ext4 boot area); same size',
                                  first_block=first_block(replacement), bytes=replacement.stat().st_size)
        disk = replacement
    if case in ('held-claim', 'claim-released'):
        pins['copied_retained_claim_fixtures'] = copy_claim_fixtures(out)

    components = out/'components'
    build_components(components)
    (components/'resident-media.inc').write_text(resident_media(frozen))
    (components/'case.h').write_text(case_header(case))
    exe = components/'resident-init'
    subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-static', '-s', '-Wall', '-Werror',
                    '-I', components, HERE/'resident/guest.c', '-o', exe], check=True)
    info = subprocess.check_output(['file', exe, VIRTIO], text=True)
    (out/'file.txt').write_text(info)
    require('statically linked' in info.splitlines()[0] and info.count('ARM aarch64') == 2,
            'ARM64 guest binaries required')
    require(sha(VIRTIO.read_bytes()).hex() == VIRTIO_SHA256, 'retained virtio driver differs')
    files = [(name, stat.S_IFDIR | 0o755, b'', 0, 0) for name in ('dev', 'proc', 'sys', 'newroot')]
    files.append(('dev/console', stat.S_IFCHR | 0o600, b'', 5, 1))
    files.append(('dev/ttyAMA0', stat.S_IFCHR | 0o600, b'', 204, 64))
    paths = {'init': exe, 'disk.ko': VIRTIO}
    paths.update({name: components/name for name in ('root_admission', 'exec_view', 'pid1_transition')})
    files.extend((name, stat.S_IFREG | 0o500, path.read_bytes(), 0, 0) for name, path in paths.items())
    image = out/'resident.cpio.gz'
    image.write_bytes(archive(files))
    return disk, image, pins


def resident_links():
    """Two VM-internal link pairs on separate QEMU hubs. No TAP, user-mode network or host socket."""
    args = []
    for index in range(4):
        args.extend(('-netdev', f'hubport,id=rv{index},hubid={index // 2}',
                     '-device', f'virtio-net-device,netdev=rv{index},mac=02:00:00:00:00:{index + 1:02x}'))
    return args


def command(qemu, image, disk, case):
    cmd = [qemu/'usr/bin/qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76',
           '-m', '512', '-smp', '1', '-no-reboot', '-display', 'none', '-monitor', 'none',
           '-serial', 'stdio', '-kernel', KERNEL.resolve(strict=True), '-initrd', image,
           '-drive', f'if=none,id=d,file={disk},format=raw,readonly=on',
           '-device', 'virtio-blk-device,drive=d,logical_block_size=4096,physical_block_size=4096']
    return cmd + (resident_links() if case in LOG_CASES else ['-nic', 'none'])


def capture(cmd, env, path, *, timeout=150):
    """Run QEMU with a wall-clock bound and a byte bound on the serial transcript."""
    with path.open('xb') as log, subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                  stderr=subprocess.DEVNULL) as vm, \
            selectors.DefaultSelector() as selector:
        try:
            selector.register(vm.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + timeout
            size = 0
            while True:
                require(selector.select(max(0, deadline-time.monotonic())), 'guest runtime expired')
                data = os.read(vm.stdout.fileno(), min(8192, CAPTURE_LIMIT+1-size))
                if not data:
                    break
                log.write(data[:CAPTURE_LIMIT-size])
                size += len(data)
                require(size <= CAPTURE_LIMIT, 'guest log exceeded capture limit')
            require(vm.wait(timeout=max(0, deadline-time.monotonic())) == 0, 'QEMU exited unsuccessfully')
        finally:
            if vm.poll() is None:
                vm.kill()
                vm.wait()


def bounded(value, limit=24):
    if isinstance(value, list):
        return [bounded(v, limit) for v in value[:limit]]
    if isinstance(value, dict):
        return {k: bounded(v, limit) for k, v in value.items() if k != 'order'}
    return value


def qualify(disk, out, case, *, timeout=150):
    require(case in CASES, 'unknown resident VM case')
    out = out.resolve()
    require(out.is_relative_to(RESIDENT_OUT) and out != RESIDENT_OUT, 'new worktree-private output required')
    disk = disk.resolve(strict=True)
    out.mkdir(mode=0o700, parents=False)
    stage, code, clean = CASES[case]
    result = dict(case=case, result='FAIL', expected=dict(stage=stage, errno=code, clean_release=clean),
                  mode='resident: no observer, host permit or recovery socket', physical_device_actions=0)
    substitute = None
    try:
        disk, image, pins = prepare_case(disk, out, case)
        substitute = disk if case == 'wrong-media' else None
        expected = pins['expected_first_block']
        actual = first_block(disk)
        qemu = retained_qemu()
        require(sha(KERNEL.read_bytes()).hex() == FLOOR_KERNEL_SHA256, 'retained VM kernel differs')
        cmd = command(qemu, image, disk, case)
        require(sum(f'file={disk},format=raw,readonly=on' in str(a) for a in cmd) == 1,
                'the disk must be attached read-only at the QEMU level')
        (out/'command.json').write_text(json.dumps(list(map(str, cmd)))+'\n')
        truth = host_truth(disk)
        attached = sorted({disk, MODEL.resolve(strict=True)})
        before = {str(path): disk_digest(path) for path in attached}
        result.update(host_truth=dict(truth), qemu_drive='readonly=on', disk_before=before)
        result.update(pins, attached_first_block=actual, kernel_sha256=FLOOR_KERNEL_SHA256,
                      virtio_sha256=VIRTIO_SHA256, qemu_sha256=BASE1_QEMU_SHA256,
                      initramfs_sha256=sha(image.read_bytes()).hex(),
                      guest_sha256=sha((out/'components/resident-init').read_bytes()).hex())
        started = time.monotonic()
        try:
            capture(cmd, os.environ | {'LD_LIBRARY_PATH': str(qemu/'usr/lib/x86_64-linux-gnu')}, out/'serial.log',
                    timeout=timeout)
        finally:
            result['wall_seconds'] = round(time.monotonic() - started, 1)
            rows = evidence((out/'serial.log').read_bytes())
            terminal = rows['terminal'][-1] if rows['terminal'] else {}
            result.update(stage=terminal.get('stage'), errno=int(terminal['errno']) if 'errno' in terminal else None,
                          clean_release=terminal.get('clean') == '1',
                          boot_identity=rows['boot'][0]['id'] if rows['boot'] else None,
                          installed_proof=bool(rows['join']) and bool(rows['service']),
                          mount_identity=bounded(rows['mount'] + rows['join']),
                          child_status=bounded([{k: r[k] for k in ('role', 'pid', 'status')} for r in rows['child']],
                                               80),
                          capacity_samples=bounded([[r['phase'], r['pool'], *counts(r)] for r in rows['capacity']], 40),
                          unexpected=bounded(rows['unexpected']))
        after = {str(path): disk_digest(path) for path in attached}
        result['disk_after'] = after
        require(after == before, 'a disk image changed during the guest run')
        summary = validate(rows, case, expected, actual, truth)
        result['checks'] = bounded({k: v for k, v in summary.items() if k not in ('terminal', 'identity')})
        require(first_block(disk) == actual, 'disposable guest changed first block')
        result['result'] = 'PASS'
    except (ValueError, OSError, subprocess.SubprocessError, KeyError) as error:
        result['error'] = str(error)[:2000]
        raise
    finally:
        if substitute is not None and substitute.exists():
            substitute.unlink()  # 192 GiB sparse; its derivation and first block stay in result.json
            result['substitute_removed'] = True
        encoded = json.dumps(result, indent=2, sort_keys=True)+'\n'
        if len(encoded) >= OUTPUT_LIMIT:
            result = {k: result[k] for k in ('case', 'result', 'stage', 'errno', 'error') if k in result}
            result['truncated'] = True
            encoded = json.dumps(result, indent=2, sort_keys=True)+'\n'
        (out/'result.json').write_text(encoded)
    return result


def control(run, case):
    """Read and check one signed control produced by unchanged main code (resident_control.produce)."""
    from resident_control import verify
    stage, code, proof = CONTROL_EXPECT[case]
    facts = verify(run, case)
    require((facts['stage'], facts['errno'], facts['installed_pid1']) == (stage, code, proof),
            f'signed control {case} outcome')
    receipt = json.loads((run/'producer.json').read_text())
    require(receipt['before'] == receipt['after'] == receipt['model'], 'model or its copy changed in the control')
    if proof:
        truth = host_truth(MODEL.resolve(strict=True))
        identity = facts['mount_identity']
        require((identity['device'], identity['root_inode'], identity['init_inode'], identity['flags']) ==
                (truth['dev'], truth['root'], truth['init'], 15), 'signed control identity differs from the image')
    verdict = dict(case=case, result='PASS', **facts, main_commit=receipt['commit'],
                   result_sha256=sha((run/'result.json').read_bytes()).hex())
    (run/'verdict.json').write_text(json.dumps(verdict, indent=2, sort_keys=True)+'\n')
    return verdict


def suite(root, *, workers=4, cases=tuple(CASES), controls=CONTROL_CASES):
    """Run every resident case into new directories below root and check the signed controls that
    resident_control.produce already wrote there as control-<case>."""
    root = root.resolve()
    require(root.is_relative_to(RESIDENT_OUT), 'suite output must stay below resident-qemu-out')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(all(not (root/case).exists() for case in cases) and
            all((root/f'control-{case}'/'producer.json').is_file() for case in controls),
            'new case directories and produced signed controls required')
    outcomes = {}

    def resident(case):
        try:
            return qualify(MODEL, root/case, case)
        except Exception as error:  # recorded, never converted into a pass
            return dict(case=case, result='FAIL', error=str(error)[:500])

    def signed(case):
        try:
            return control(root/f'control-{case}', case)
        except Exception as error:
            return dict(case=case, result='FAIL', error=f'{type(error).__name__}: {error}'[:500])

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(resident, case): case for case in cases}
        jobs.update({pool.submit(signed, case): f'control-{case}' for case in controls})
        for job in concurrent.futures.as_completed(jobs):
            outcomes[jobs[job]] = job.result()
    summary = {}
    for name in sorted(outcomes):
        path = root/name/'result.json'
        digest = sha(path.read_bytes()).hex() if path.exists() else None
        r = outcomes[name]
        summary[name] = dict(result=r.get('result', 'FAIL'), stage=r.get('stage'),
                             errno=r.get('errno'), clean_release=r.get('clean_release'),
                             result_sha256=digest, error=r.get('error'))
    # Independent comparison: the resident join tuple against the signed control's post_result tuple.
    resident, signed_normal = outcomes.get('normal', {}), outcomes.get('control-normal', {})
    join = resident.get('checks', {}).get('join')
    control_id = signed_normal.get('mount_identity')
    if join and control_id:
        summary['join_matches_signed_control'] = dict(
            resident=[int(join[k]) for k in ('dev', 'root', 'init', 'flags')],
            signed=[control_id[k] for k in ('device', 'root_inode', 'init_inode', 'flags')])
        summary['join_matches_signed_control']['equal'] = (
            summary['join_matches_signed_control']['resident'] == summary['join_matches_signed_control']['signed'])
    elif 'control-normal' in outcomes:
        summary['join_matches_signed_control'] = dict(equal=False, error='resident or signed join missing')
    join_ok = summary.get('join_matches_signed_control', {}).get('equal', 'control-normal' not in outcomes)
    summary['verdict'] = 'PASS' if join_ok and all(
        v['result'] == 'PASS' for k, v in summary.items() if isinstance(v, dict) and 'result' in v) else 'FAIL'
    (root/'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True)+'\n')
    return summary


if __name__ == '__main__':
    import argparse
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path, help='new directory below workspace/private/resident-qemu-out')
    cli.add_argument('--case', action='append', choices=tuple(CASES))
    cli.add_argument('--no-controls', action='store_true')
    cli.add_argument('--workers', type=int, default=4)
    args = cli.parse_args()
    print(json.dumps(suite(args.root, workers=args.workers, cases=tuple(args.case or CASES),
                           controls=() if args.no_controls else CONTROL_CASES), indent=2))
