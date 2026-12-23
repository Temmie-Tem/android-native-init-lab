"""Host only. Run from a linked tree with private copies of the resident harness inputs."""
import errno
import hashlib
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]
HOME = HERE.parents[5]/'workspace/private/l2'
sys.path.insert(0, str(SRC/'mainline/s22plus_root_handoff_h0'))
import resident_vm as vm

LOCK = '/tmp/claude-1000/s/771088834033/scratchpad/vm2.lock'
BLOCK = 4096
FIRST, END, SIZE = (n*BLOCK for n in (12115456, 62305024, 62305280))
NONCE = os.urandom(64)
require = vm.require


def pair():
    a = (HOME/'primary-six-proposed.bin').read_bytes()
    b = (HOME/'backup-nine-proposed.bin').read_bytes()
    require(hashlib.sha256(a).hexdigest() == '23c956672132ef42709a7e3c76ebcdb4900c3e9c453dc077c52046409b4327e4'
            and hashlib.sha256(b).hexdigest() == 'cd59cb9e07c3a7c6dd5940f72912d7e36e7ea4b11f1c455d2eed451376c36a4a',
            'P398 GPT pair')
    entries = a[2*BLOCK:2*BLOCK+44*128]
    require(entries == b[:len(entries)] and a[BLOCK+56:BLOCK+72] == b[-BLOCK+56:-BLOCK+72], 'GPT copies')
    for h in (a[BLOCK:BLOCK+92], b[-BLOCK:-BLOCK+92]):
        require(h[:8] == b'EFI PART' and zlib.crc32(h[:16]+bytes(4)+h[20:]) == int.from_bytes(h[16:20], 'little')
                and zlib.crc32(entries) == int.from_bytes(h[88:92], 'little'), 'GPT CRC')
    return a+b


def build(out):
    vm.KERNEL = HOME/'Image'
    require(hashlib.sha256(vm.KERNEL.read_bytes()).hexdigest() ==
            'feb2fb3f88c2f1b0e38363ce73b608104b591364488ff06b2df58e2a8eb0e39d', 'base v2 L1')
    mod = out/'mod'
    mod.mkdir()
    # Compile the original pure extent policy, without its UFS driver half.
    policy = (SRC/'mainline/s22plus_ufs_upstream_h0/g0q_ufs_gate.h').read_text()
    (mod/'policy.h').write_text(policy[:policy.index('#ifdef __KERNEL__')] + '#endif\n')
    for f in ('gate.h', 'virtio.inc'):
        shutil.copyfile(HERE/f, mod/f)
    source = (HOME/'mod/virtio_blk.c').read_text()
    add = 'static int virtblk_add_req('
    submit = 'return virtqueue_add_sgs(vq, sgs, num_out, num_in, vbr, GFP_ATOMIC);'
    done = 'blk_status_t status = virtblk_result(virtblk_vbr_status(vbr));'
    for old, new in [(add, '#include "virtio.inc"\n'+add),
                     (submit, '''int rc = -EIO;
    spin_lock(&l2_lock);
    if (admit(vbr)) {
        rc = virtqueue_add_sgs(vq, sgs, num_out, num_in, vbr, GFP_ATOMIC);
        if (!rc) pending++;
    } else refused++;
    spin_unlock(&l2_lock);
    return rc;'''), (done, done+'\n\tcompleted(status);')]:
        require(source.count(old) == 1, 'virtio source changed')
        source = source.replace(old, new)
    (mod/'virtio_blk.c').write_text(source)
    (mod/'Makefile').write_text('obj-m := virtio_blk.o\n')
    subprocess.run(['make', '-s', '-j2', '-C', HOME/'src', f'O={HOME}/kbuild', f'M={mod}',
                    'ARCH=arm64', 'CROSS_COMPILE=aarch64-linux-gnu-', 'modules'], check=True)
    for src, name in [('vm.c', 'init'), ('check_gate.c', 'policy')]:
        subprocess.run(['aarch64-linux-gnu-gcc', '-static', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-Wno-unused-function', '-DL2_GATE_VM',
                        *(['-Wl,--wrap=mount,--wrap=fsync'] if name == 'init' else []), HERE/src, '-o', out/name], check=True)
    info = subprocess.check_output(['file', out/'init', out/'policy', mod/'virtio_blk.ko'], text=True)
    require(info.count('ARM aarch64') == 3 and info.count('statically linked') == 2, info)
    print(info, flush=True)


def sparse(fd, start, end):
    """Return every non-hole byte at its offset. SEEK_DATA may overreport zeroes."""
    while start < end:
        try:
            pos = os.lseek(fd, start, os.SEEK_DATA)
        except OSError as e:
            if e.errno != errno.ENXIO:
                raise
            break
        if pos >= end:
            break
        start = min(end, os.lseek(fd, pos, os.SEEK_HOLE))
        while pos < start:
            data = os.pread(fd, min(start-pos, 1 << 20), pos)
            require(data, 'short read')
            yield pos, data
            pos += len(data)


def extent_copy(src, dst, start, end, base):
    with src.open('rb') as f, dst.open('r+b') as g:
        for offset, data in sparse(f.fileno(), start, end):
            require(os.pwrite(g.fileno(), data, base+offset-start) == len(data), 'short fixture copy')


def compare(before, after, whole):
    # Both directions cover the union of allocated regions. All remaining
    # bytes are zero on both files. Include PMBR, gaps, every decoy and tail.
    for a, b in ((before, after), (after, before)):
        require(a.stat().st_size == SIZE, 'disk resized')
        with a.open('rb') as x, b.open('rb') as y:
            for lo, hi in ([(0, SIZE)] if whole else [(0, FIRST), (END, SIZE)]):
                for off, data in sparse(x.fileno(), lo, hi):
                    require(os.pread(y.fileno(), len(data), off) == data, f'changed range near {off}')


def clone(src, dst):
    with dst.open('xb') as f:
        f.truncate(src.stat().st_size)
    extent_copy(src, dst, 0, src.stat().st_size, 0)


def debug(fs, request, write=False):
    return subprocess.check_output(['debugfs', *(['-w'] if write else []), '-R', request, fs],
                                   stderr=subprocess.STDOUT, text=True)


def check_fs(fs):
    subprocess.run(['e2fsck', '-fn', fs], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def fixture(out, full=False):
    name = 'full' if full else 'clean'
    fs = out/(name+'.ext4')
    tree = out/name
    (tree/'var/lib').mkdir(parents=True)
    (tree/'filler').touch()
    subprocess.run(['mke2fs', '-qF', '-t', 'ext4', '-b', '4096', '-m', '0', '-L', 'S22DEBIAN',
                    '-i', '65536', '-I', '256', '-e', 'remount-ro', '-O',
                    '^orphan_file,^metadata_csum_seed,^resize_inode', '-E',
                    'lazy_itable_init=1,lazy_journal_init=1,nodiscard', '-d', tree, fs, '50189568'], check=True)
    for path in ('/var', '/var/lib'):
        debug(fs, f'set_inode_field {path} uid 0', True)
        debug(fs, f'set_inode_field {path} mode 040755', True)
    ino = int(re.search(r'Inode: (\d+)', debug(fs, 'stat /var/lib'))[1])
    journal = int(debug(fs, 'bmap <8> 0').splitlines()[-1])
    if full:
        # Unwritten extents consume real allocation bitmap space, no 191 GiB host payload.
        free = int(re.search(r'Free blocks:\s+(\d+)', debug(fs, 'stats'))[1])
        debug(fs, f'fallocate /filler 0 {free-1}', True)
        require(re.search(r'Free blocks:\s+0\b', debug(fs, 'stats')), 'nonempty free pool')
    check_fs(fs)
    itable = int(re.search(r'located at block (\d+), offset 0x0700', debug(fs, 'imap <8>'))[1])
    leaf = int(re.search(r'\(ETB0\):(\d+)', debug(fs, 'stat <8>'))[1])
    table = pair()
    disk = out/(name+'.raw')
    with disk.open('xb') as f, fs.open('rb') as src:
        head = src.read(BLOCK)
        inode8 = os.pread(src.fileno(), 256, itable*BLOCK+0x700)
        extents = os.pread(src.fileno(), BLOCK, leaf*BLOCK)
        f.truncate(SIZE)
        f.write(table[:6*BLOCK])
        f.seek(SIZE-9*BLOCK)
        f.write(table[6*BLOCK:])
        # Plausible decoy superblocks in the real non-target GPT extents.
        for i in range(40):
            start, last = struct.unpack_from('<QQ', table, 2*BLOCK+i*128+32)
            if start:
                require(6 <= start <= last < FIRST//BLOCK, 'decoy range')
                f.seek(start*BLOCK)
                f.write(head)
                f.seek(last*BLOCK)
                f.write(os.urandom(BLOCK))
        f.seek(END)
        f.write(os.urandom(SIZE-END-9*BLOCK))
    extent_copy(fs, disk, 0, END-FIRST, FIRST)
    return disk, dict(pair=table, first=head, uuid=head[1128:1144], journal=struct.pack('<Q', journal),
                      itable=struct.pack('<Q', itable), inode8=inode8, leaf=extents,
                      dir=struct.pack('<Q', ino), nonce=NONCE)


def boot(out, name, orig, pins, mode='W', expect=0, cut=0):
    disk = out/(name+'.raw')
    clone(orig, disk)
    files = [(n, stat.S_IFDIR|0o755, b'', 0, 0) for n in ('dev', 'sys', 'proc', 'l2')]
    files.append(('dev/console', stat.S_IFCHR|0o600, b'', 5, 1))
    blobs = dict(pins, mode=mode.encode(), args=f'cut={cut}'.encode().ljust(23, b'\0'),
                 init=(out/'init').read_bytes(), **{'disk.ko': (out/'mod/virtio_blk.ko').read_bytes()})
    if mode == 'G':
        files.append(('dev/ttyAMA0', stat.S_IFCHR|0o600, b'', 204, 64))
        blobs = dict(init=(out/'policy').read_bytes())
    files.extend((n, stat.S_IFREG|0o500, b, 0, 0) for n, b in blobs.items())
    image = out/'vm.cpio.gz'
    image.write_bytes(vm.archive(files))
    qemu = vm.retained_qemu()
    cmd = vm.command(qemu, image, disk, 'normal')
    i = cmd.index('-drive')+1
    cmd[i] = cmd[i].replace('readonly=on', 'cache=writeback')
    cmd.extend(['-nodefaults', '-audio', 'none', '-trace', 'enable=arm_psci_call'])
    log = out/(name+'.log')
    lib = qemu/'usr/lib/x86_64-linux-gnu'
    env = dict(QEMU_MODULE_DIR=str(lib/'qemu'), LD_LIBRARY_PATH=str(lib), LANG='C')
    parked = mode in 'HXK'
    limit = '9' if parked else '120'
    with log.open('xb') as f, subprocess.Popen(['flock', '-w', '3600', LOCK,
            'timeout', '--foreground', '-k', '3', limit, *cmd], env=env, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT) as proc:
        try:
            status = proc.wait(timeout=3730)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
    raw = log.read_text(errors='replace')
    print(name, re.findall('L2 .*', raw), flush=True)
    require(status == (124 if parked else 0) and 'L2 FAIL' not in raw, str(log))
    writes = mode in 'MHTCXK' or expect == errno.ENOSPC or (not expect and mode == 'W')
    compare(orig, disk, whole=not cut and not writes)
    if parked:
        row, = re.findall(r'^L2 parked (.*)$', raw, re.M)
        rc, held, events, blocks, flushes, refused, pending, failed = map(int, row.split())
        require(rc == expect and held == (mode == 'H') and events and not pending and not failed
                and (blocks == 16384 if mode == 'K' else blocks < 16384)
                and (mode == 'H' or refused) and not re.search('x0=0x0*8400000[89] ', raw), str(log))
        return disk
    if mode == 'M':
        require('L2 final flush 1' in raw, 'missing flush after failed mount')
    if cut:
        tag = f'x0=0x0000000084000009 x1=0x{cut:016x} x2=0x0+(8a|91) x3=0x0+4c32 '
        require('L2 start W' in raw and 'L2 done' not in raw and re.search(tag, raw), 'no tagged cut')
    elif mode == 'B' and not re.search('x0=0x0*84000009 ', raw):
        raise ValueError('missing clean reset')
    elif mode == 'G':
        require('L2 POLICY' in raw, 'command policy')
    elif mode == '0':
        require('L2 OFF' in raw, 'default')
    else:
        row, = re.findall(r'^L2 done (.*)$', raw, re.M)
        rc, events, blocks, flushes, refused, pending, failed = map(int, row.split())
        require(rc == expect and refused == pending == failed == 0, str(log))
        if writes:
            require(0 < blocks <= 16384 and 0 < flushes < events, 'write/flush')
        else:
            require(events == blocks == flushes == 0, 'unexpected writes')
    return disk


def first(disk):
    with disk.open('rb') as f:
        return os.pread(f.fileno(), BLOCK, FIRST)


def edit_table(disk, change):
    # Keep both GPTs internally consistent except for the explicit CRC case.
    with disk.open('r+b') as f:
        for pos, head in [(2*BLOCK, BLOCK), (SIZE-9*BLOCK, SIZE-BLOCK)]:
            entries = bytearray(os.pread(f.fileno(), 44*128, pos))
            h = bytearray(os.pread(f.fileno(), 92, head))
            e = memoryview(entries)[40*128:41*128]
            if change == 'moved':
                struct.pack_into('<QQ', e, 32, FIRST//BLOCK+1, END//BLOCK)
            elif change == 'smaller':
                struct.pack_into('<Q', e, 40, END//BLOCK-2)
            elif change == 'name':
                e[56] ^= 1
            elif change == 'guid':
                e[16] ^= 1
            elif change == 'disk-guid':
                h[56] ^= 1
            elif change == 'decoy':
                entries[16] ^= 1
            elif change == 'backup-crc' and head > BLOCK:
                h[16] ^= 1
                os.pwrite(f.fileno(), h, head)
                continue
            struct.pack_into('<I', h, 88, zlib.crc32(entries))
            h[16:20] = bytes(4)
            struct.pack_into('<I', h, 16, zlib.crc32(h))
            os.pwrite(f.fileno(), entries, pos)
            os.pwrite(f.fileno(), h, head)


def extracted(out, disk):
    fs = out/(disk.stem+'.ext4')
    with fs.open('xb') as f:
        f.truncate(END-FIRST)
    extent_copy(disk, fs, FIRST, END, 0)
    check_fs(fs)
    return fs


def aliases(out, saved, fs, pins):
    target = '/var/lib/.s22-l2-nonce'
    for name, expected, edits in [
        ('symlink', errno.ELOOP, [f'rm {target}', f'symlink {target} /filler']),
        ('hardlink', errno.EIO, [f'ln {target} /alias', f'set_inode_field {target} links_count 2']),
    ]:
        bad = out/(name+'-input.raw')
        volume = out/(name+'.ext4')
        clone(saved, bad)
        clone(fs, volume)
        for edit in edits:
            debug(volume, edit, True)
        check_fs(volume)
        extent_copy(volume, bad, 0, END-FIRST, FIRST)
        boot(out, name, bad, dict(pins, first=first(bad)), 'V', expected)


def remap(out, base, pins):
    # Swap only the last two blocks. Even e2fsck, the first block, inode 8
    # and the journal header still match. Only its external leaf changes.
    fs = out/'remap.ext4'
    clone(out/'clean.ext4', fs)
    last = struct.unpack_from('<I', pins['inode8'], 4)[0]//BLOCK-1
    a, b = [int(debug(fs, f'bmap <8> {n}').splitlines()[-1]) for n in (last-1, last)]
    debug(fs, f'bmap <8> {last-1} {b}', True)
    debug(fs, f'bmap <8> {last} {a}', True)
    check_fs(fs)
    require(int(debug(fs, f'bmap <8> {last}').splitlines()[-1]) == a != b, 'journal swap')
    bad = out/'remap-input.raw'
    clone(base, bad)
    offset = struct.unpack_from('<I', pins['inode8'], 56)[0]*BLOCK
    extent_copy(fs, bad, offset, offset+BLOCK, FIRST+offset)
    boot(out, 'remap', bad, pins, 'R', errno.EUCLEAN)


FAULTS = [('late', 'M', errno.EIO), ('held', 'H', errno.EBUSY),
          ('time-reserve', 'T', errno.EAGAIN), ('cap-reserve', 'C', errno.EAGAIN),
          ('expired', 'X', errno.EUCLEAN), ('capped', 'K', errno.EUCLEAN)]


def suite(out):
    base, pins = fixture(out)
    remap(out, base, pins)
    for name, mode, expect in FAULTS:
        disk = boot(out, name, base, pins, mode, expect)
        if mode in 'MTC':
            fs = extracted(out, disk)
            require('File not found' in debug(fs, 'stat /var/lib/.s22-l2-nonce'), 'nonce created')
    boot(out, 'policy', base, pins, 'G')
    boot(out, 'off', base, pins, '0')
    boot(out, 'ro', base, pins, 'R')
    boot(out, 'fallback', base, pins, 'F', errno.EROFS)
    boot(out, 'wrong-part', base, pins, 'D', errno.ESTALE)
    for change in ('guid', 'disk-guid', 'name', 'moved', 'smaller', 'decoy', 'backup-crc'):
        bad = out/(change+'-input.raw')
        clone(base, bad)
        edit_table(bad, change)
        boot(out, change, bad, pins, expect=errno.ESTALE)
    for name, offset in [('super', 1024+0x3fc), ('journal', int.from_bytes(pins['journal'], 'little')*BLOCK+31)]:
        bad = out/(name+'-input.raw')
        clone(base, bad)
        with bad.open('r+b') as f:
            pos = FIRST+offset
            os.pwrite(f.fileno(), bytes([os.pread(f.fileno(), 1, pos)[0]^1]), pos)
        boot(out, name, bad, dict(pins, first=first(bad)), expect=errno.EUCLEAN)
    boot(out, 'uuid', base, dict(pins, uuid=bytes(16)), expect=errno.EUCLEAN)

    full, fullpins = fixture(out, True)
    extracted(out, boot(out, 'enospc', full, fullpins, expect=errno.ENOSPC))
    saved = boot(out, 'write', base, pins)
    fs = extracted(out, saved)
    require(debug(fs, 'stat /var/lib/.s22-l2-nonce').find('Size: 64') >= 0, 'nonce size')
    post = dict(pins, first=first(saved))
    aliases(out, saved, fs, post)
    boot(out, 'stale', saved, pins, expect=errno.EUCLEAN)
    boot(out, 'exists', saved, post, expect=errno.EEXIST)
    boot(out, 'wrong-nonce', saved, dict(post, nonce=bytes(64)), 'V', errno.EIO)
    for i in range(4):
        saved = boot(out, f'readback-{i}', saved, post, 'B' if i < 3 else 'V')

    # Model a torn superblock with only the first sector from the new generation.
    torn = out/'torn-input.raw'
    clone(base, torn)
    with torn.open('r+b') as f:
        os.pwrite(f.fileno(), post['first'][1024:1536], FIRST+1024)
    require(first(torn) not in (pins['first'], post['first']), 'no torn generation')
    boot(out, 'torn', torn, dict(pins, first=first(torn)), expect=errno.EUCLEAN)
    events = int(re.search(r'^L2 done 0 (\d+) ', (out/'write.log').read_text(), re.M)[1])
    for n in range(1, events+1):
        cut = boot(out, f'cut-{n}', base, pins, cut=n)
        # No new post-write pin, no RW resume and no automatic fsck.
        rc = 0 if first(cut) == pins['first'] else errno.EUCLEAN
        boot(out, f'cold-{n}', cut, pins, 'R', rc)
    print('PASS', len(list(out.glob('*.log'))), 'VM boots')


def main():
    os.umask(0o077)
    out = Path(tempfile.mkdtemp(dir=HOME, prefix='run-'))
    print(out, flush=True)
    os.environ['TMPDIR'] = str(out)
    build(out)
    suite(out)


if __name__ == '__main__':
    main()
