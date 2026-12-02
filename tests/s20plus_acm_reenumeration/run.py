"""S20+ host-only readback experiment on virtual CDC ACM and diskless QEMU UFS."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT/'workspace/public/src/mainline/s20plus_y2q_h0'), str(ROOT/'tests')]
import verify_acm_nonce_h0 as usb
import verify_ufs_nop_owned_h0 as owned
from ufs_owned_board_wire import request, response
from test_s20plus_owned_nop_return_h0 import ReturnPath

BASE = ROOT/'workspace/private/analysis/s20plus-y2q-ufs-owned-board-h0-20261202-r2'
CASES = {k: owned.CASES[k] for k in ('nop-stop', 'late-stop', 'hce-stuck')}
TRACE = ('ufs_mmio_write', 'ufs_mmio_read', 'ufs_process_uiccmd', 'ufs_process_db',
         'ufs_process_req', 'ufs_exec_nop_cmd', 'ufs_exec_query_cmd', 'ufs_exec_scsi_cmd')


def replace_one(source, old, new):
    if source.count(old) != 1:
        raise ValueError('input source differs')
    return source.replace(old, new)


def initramfs(out, early_cut):
    src = BASE/'candidate'
    # Use only separate H0 binaries. The original init, boot and AP stay immutable.
    header = (src/'nonce-acm.h').read_text()
    query_code = (Path(owned.__file__).parent/'ufs-link/cached-status.h').read_text()
    header = replace_one(header, 'static void respond_once', query_code + '\nstatic void respond_once')
    header = replace_one(header, 'park("REPLY_FAILED", errno);', 'break;')
    validated = 'park("LINK_FRAME_INVALID", 0);'
    finished = 'dprintf(2, "H0_FIRST_WRITE %zu/%d\\n", sent, len);'
    if early_cut:
        header = replace_one(header, validated, validated + '\n    flag("/dev/nop-cached");'
                             '\n    await_flag("/dev/old-tty-removed");')
        finished += '\n    flag("/dev/first-write-finished");'
    header = replace_one(header, 'park(sent == (size_t)len ? "REPLY_COMPLETE" : "REPLY_TIMEOUT", 0);',
                         finished + '\n    cached_status(fd, challenge, status, (int)n, deadline);')
    header = (HERE/'loss-fixture.h').read_text() + '\n' + header
    (out/'nonce-acm.h').write_text(header)
    for name in ('init.c', 'live-acm.h'):
        (out/name).write_bytes((src/name).read_bytes())
    build = hashlib.sha256((out/'init.c').read_bytes() + (out/'live-acm.h').read_bytes()
                           + header.encode()).hexdigest()[:32]
    (out/'build-id.h').write_text(f'#define Y2Q_BUILD_ID "{build}"\n')
    flags = ['aarch64-linux-gnu-gcc', '-static', '-Os', '-Wall', '-Wextra', '-Werror', f'-DCUT_BEFORE_WRITE={int(early_cut)}']
    for binary, source in [('init', out/'init.c'), ('lab-start', HERE/'virtual-host.c')]:
        subprocess.run([*flags, '-o', out/binary, source], check=True)
        info = subprocess.check_output(['file', out/binary])
        assert b'ARM aarch64' in info and b'statically linked' in info
    entries = ['dir /config 0755 0 0', 'dir /dev 0755 0 0', 'nod /dev/console 0600 0 0 c 5 1',
               'dir /sys 0755 0 0', *(f'file /{n} {out/n} 0755 0 0' for n in ('init','lab-start'))]
    manifest = out/'files.list'
    manifest.write_text('\n'.join(entries)+'\n')
    cpio = subprocess.check_output([src/'kernel-build/usr/gen_init_cpio', '-t','0',manifest])
    (out/'test-initrd.gz').write_bytes(gzip.compress(cpio, mtime=0))
    return 'y2q-' + build


def packaged_initramfs(out, board, early_cut, connected=False):
    candidate = board/'candidate'
    pair = json.loads((board/'packaged/pair.json').read_bytes())
    assert pair['target'] == 'SM-G986N/y2q/G986NKSS8IYC2'
    package = (board/'packaged/AP.tar.md5').read_bytes()
    assert hashlib.sha256(package).hexdigest() == pair['archives']['candidate']['ap']['sha256']
    with tarfile.open(fileobj=io.BytesIO(package)) as ap:
        member, = ap.getmembers()
        assert member.isfile() and member.name == 'boot.img.lz4'
        boot = subprocess.check_output(['lz4','-dc'], input=ap.extractfile(member).read())
    _, handoff, rd, _ = usb.split_boot(boot)
    assert handoff == (candidate/'handoff/handoff.bin').read_bytes()
    assert rd == (candidate/'initrd.gz').read_bytes()
    archive = gzip.decompress(rd)
    entries = subprocess.check_output(['cpio','-it','--quiet'],input=archive).splitlines()
    assert sorted(entries) == [b'config', b'dev', b'dev/console', b'init', b'sys']
    pid1 = subprocess.check_output(['cpio','-i','--to-stdout','--quiet','init'],input=archive)
    assert pid1 == (candidate/'ramfs/init').read_bytes()
    assert all(marker not in pid1 for marker in (b'/dev/nop-cached', b'/dev/old-tty-removed',
                                                 b'/dev/first-write-finished', b'H0_'))
    host = out/'lab-start'
    relay = usb.SOURCE/'acm-nonce-vm-host.c' if connected else HERE/'virtual-host.c'
    subprocess.run(['aarch64-linux-gnu-gcc','-static','-Os','-Wall','-Wextra','-Werror',
                    '-DPACKAGED_PID1=1',f'-DCUT_BEFORE_WRITE={int(early_cut)}',
                    '-o',host,relay],check=True)
    assert b'ARM aarch64' in subprocess.check_output(['file',host])
    manifest = out/'relay.list'
    manifest.write_text(f'file /lab-start {host} 0755 0 0\n')
    overlay = subprocess.check_output([candidate/'kernel-build/usr/gen_init_cpio','-t','0',manifest])
    (out/'test-initrd.gz').write_bytes(rd + gzip.compress(overlay,mtime=0))
    (out/'extracted-pid1.sha256').write_text(hashlib.sha256(pid1).hexdigest()+'\n')
    return 'y2q-' + pair['nonce']


def decode(frame, build, operation, challenge):
    if (not all(re.fullmatch(rb'[0-9a-f]{32}', v) for v in (build, operation, challenge))
            or operation == challenge):
        raise ValueError('invalid identity')
    prefix = b' '.join((b'\nY2Q7 S', build, operation, challenge)) + b' '
    if not frame.startswith(prefix):
        raise ValueError('unmatched query receipt')
    outcome = frame[len(prefix):]
    if outcome not in (b'nop-stopped 1\n', b'timeout-hce-off 1\n', b'hold 1\n'):
        raise ValueError('invalid cached outcome')
    return outcome[:-1]


def assert_hold(outcome):
    # Feed the decoded outcome into the existing synthetic journal/rollback fixture.
    # This is a second, host-only check. No Q/S packet becomes live authority.
    fixture = ReturnPath()
    try:
        fixture.setUp()
        fixture.reply(outcome)
        fixture.assert_held()
        assert (fixture.ticket/'owned-return-hold.json').is_file()
        fixture.assert_held()
    finally:
        fixture.doCleanups()


def exchange(cap, case, serial, out, early_cut, packaged):
    build = serial[4:].encode()
    cap.wait(lambda: usb.acm(bytes(cap.rx), serial, serial[4:]) is not None, 30)
    op, action = request(serial)
    cap.send(action[:-1])
    cap.send(action[-1:])
    cap.wait(lambda: b'H0_REATTACHED\n' in cap.log.replace(b'\r', b''), 22)
    assert b'Y2Q7 R ' not in cap.rx
    cut = len(cap.rx)
    paths = re.findall(rb'^H0_PATH (\S+)', cap.log, re.M)
    gens = re.findall(rb'^H0_ATTR devnum=(\d+)', cap.log, re.M)
    assert len(paths) == 2 and paths[0] == paths[1]
    assert len(gens) == 2 and gens[0] != gens[1]
    lines = cap.log.splitlines()
    assert lines.count(b'H0_ATTR speed=480') == 2
    assert lines.count(b'H0_ATTR serial='+serial.encode()) == 2
    assert re.findall(rb'usb 1-1: new high-speed USB device number (\d+)', cap.log) == gens
    assert b'usb 1-1: USB disconnect, device number '+gens[0] in cap.log
    assert cap.log.count(b'H0_TTY_REMOVED') == 1
    challenge = secrets.token_hex(16).encode()
    assert op != challenge
    query = b' '.join((b'Y2Q7 Q', build, op, challenge)) + b'\n'
    # A validly formed query for a different operation, followed by a fragmented correct one.
    wrong = query.replace(op, b'0'*32)
    assert wrong != query
    cap.send(wrong)
    cap.send(query[:40])
    cap.send(query[40:-1])
    assert b'Y2Q7 S ' not in cap.rx
    cap.send(query[-1:])
    cap.wait(lambda: re.search(rb'\nY2Q7 S [^\n]+\n', cap.rx[cut:]) is not None
             and b'stage=QUERY_COMPLETE' in cap.log, 8)
    frame = bytes(cap.rx[cut:])
    outcome = decode(frame, build, op, challenge)
    assert outcome == CASES[case][1].encode()+b' 1'
    for candidate in [frame[:-1], frame+frame, frame.replace(challenge,op), frame.replace(op,challenge)]:
        try:
            decode(candidate, build, op, challenge)
        except ValueError:
            continue
        raise AssertionError('invalid query receipt accepted')
    expected_first = len(b' '.join((b'\nY2Q7 R', build, op, outcome))+b'\n')
    writes = rb'^Y2Q_FIRST_WRITE' if packaged else rb'^H0_FIRST_WRITE'
    if early_cut and packaged:
        assert b'H0_FIRST_WRITE_EIO' in cap.log
    if early_cut:
        assert re.findall(writes + rb' (\d+)/(\d+)',cap.log,re.M) == [(b'0', str(expected_first).encode())]
        assert b'H0_EMPTY_BEFORE_CUT' in cap.log and b'H0_DISCARDED' not in cap.log
    else:
        assert re.findall(writes + rb' (\d+)/(\d+)',cap.log,re.M) == [(str(expected_first).encode(),)*2]
        assert re.findall(rb'^H0_DISCARDED (\d+)',cap.log,re.M) == [str(expected_first).encode()]
    assert cap.log.count(b'pid=1 stage=INIT_ENTERED') == 1 and b'Y2Q7 R ' not in cap.rx
    (out/'requests.bin').write_bytes(action + wrong + query)
    (out/'receipt.bin').write_bytes(frame)
    if case == 'hce-stuck':
        assert_hold(outcome)
    return dict(state=outcome.decode(), devnums=[int(x) for x in gens], first_response_bytes=expected_first,
                first_bytes_at_tty=0 if early_cut else expected_first,
                query_bytes=len(frame), hold_gate_checked=case == 'hce-stuck')


def connected_exchange(cap, serial, out):
    cap.wait(lambda: usb.acm(bytes(cap.rx), serial, serial[4:]) is not None, 30)
    op, action = request(serial)
    cap.send(action)
    cap.wait(lambda: re.search(rb'\nY2Q7 R [^\n]+\n', cap.rx) is not None, 8)
    frame, = re.findall(rb'\nY2Q7 R [^\n]+\n', cap.rx)
    assert response(frame, serial, op) == dict(state='nop-stopped', issued=1)
    build = serial[4:].encode()
    challenge = secrets.token_hex(16).encode()
    query = b' '.join((b'Y2Q7 Q', build, op, challenge)) + b'\n'
    cap.send(query)
    cap.wait(lambda: re.search(rb'\nY2Q7 S [^\n]+\n', cap.rx) is not None
             and b'stage=QUERY_COMPLETE' in cap.log, 8)
    cached, = re.findall(rb'\nY2Q7 S [^\n]+\n', cap.rx)
    assert decode(cached, build, op, challenge) == b'nop-stopped 1'
    assert cap.log.count(b'pid=1 stage=INIT_ENTERED') == 1
    assert cap.log.count(b'usb 1-1: new high-speed USB device') == 1
    assert b'USB disconnect' not in cap.log
    (out/'requests.bin').write_bytes(action+query)
    (out/'first-response.bin').write_bytes(frame)
    (out/'receipt.bin').write_bytes(cached)
    return dict(state='nop-stopped 1', first_response_bytes=len(frame), query_bytes=len(cached))


def run(case, out, serial, early_cut, packaged=False, connected=False):
    out.mkdir()
    trace = out/'ufs.log'
    image = BASE/'usb-model-kernel/arch/arm64/boot/Image'
    cmd = usb.vm.qemu()+['-serial','stdio','-kernel',image,'-dtb', BASE/('vm-'+case)/'virt.dtb',
                         '-initrd',out.parent/'test-initrd.gz','-append',
                         'console=ttyAMA0 rdinit=/lab-start cpuidle.off=1','-device',
                         f'loader,file={usb.REFERENCE/"seed.ram"},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on',
                         '-device','ufs,id=y2qufs,addr=02.0,serial=y2q-h0']
    for event in TRACE:
        cmd.extend(['-trace', 'enable='+event])
    with trace.open('wb') as err, subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                   stderr=err, env=usb.vm.ENV) as guest:
        cap = usb.Capture(guest)
        try:
            if connected:
                result = connected_exchange(cap, serial, out)
            else:
                result = exchange(cap, case, serial, out, early_cut, packaged)
        finally:
            guest.terminate()
            guest.wait(timeout=5)
            (out/'console.log').write_bytes(cap.log)
            (out/'acm-rx.bin').write_bytes(cap.rx)
    events = [s for s in trace.read_text().splitlines() if s.startswith('ufs_')]
    owned.check_writes(case, events)
    owned.check_terminal(case, cap.log)
    names = [s.split()[0] for s in events if not s.startswith('ufs_mmio_')]
    assert names == ['ufs_process_uiccmd', 'ufs_process_db', 'ufs_process_req', 'ufs_exec_nop_cmd']
    result.update(doorbells=names.count('ufs_process_db'), nops=names.count('ufs_exec_nop_cmd'),
                  media_commands=0)
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(case, result, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path, help='fresh private evidence directory')
    p.add_argument('--board-package', type=Path, help='verify an H0 board AP with the virtual relay only')
    args = p.parse_args()
    dest = args.out.resolve()
    if not dest.is_relative_to(ROOT/'workspace/private/analysis'):
        p.error('use a new private analysis directory')
    dest.mkdir()
    for phase, early_cut in [('before-write', True), ('after-delivery', False)]:
        suite = dest/phase
        suite.mkdir()
        if args.board_package:
            serial = packaged_initramfs(suite, args.board_package.resolve(), early_cut)
        else:
            serial = initramfs(suite, early_cut)
        for case in CASES:
            run(case, suite/case, serial, early_cut, bool(args.board_package))
    if args.board_package:
        suite = dest/'connected'
        suite.mkdir()
        serial = packaged_initramfs(suite, args.board_package.resolve(), False, connected=True)
        run('nop-stop', suite/'nop-stop', serial, False, packaged=True, connected=True)
