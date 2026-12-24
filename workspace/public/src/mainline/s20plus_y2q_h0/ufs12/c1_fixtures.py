"""Build small F2FS fixtures for C1 with the local mkfs.f2fs and damage copies of them.

Usage: c1_fixtures.py OUTDIR. Writes sparse raw images, each a few hundred MiB,
that the VM places at the start of the sda37 partition. No phone data."""
from pathlib import Path
import os
import random
import shutil
import subprocess as sp
import sys

SECTORS = 1048576  # 512 MiB volume; the VM partition is much larger (tail blocks)


def mkfs(img, extra):
    img.write_bytes(b'')
    with img.open('r+b') as f:
        f.truncate(SECTORS*512)
    sp.run(['mkfs.f2fs', '-q', '-f', '-g', 'android', '-O', 'sb_checksum,inode_checksum,flexible_inline_xattr,inode_crtime,lost_found'+extra,
            '-r', '-T', '0', '-U', '00000000-0000-0000-0000-000000000000', '-t', '0', img],
           check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def populate(img, tmp):
    rnd = random.Random(7)
    root = tmp/'tree'
    shutil.rmtree(root, ignore_errors=True)
    for i in range(60):
        d = root/f'd{i%6}'
        d.mkdir(parents=True, exist_ok=True)
        (d/f'f{i}').write_bytes(rnd.randbytes(rnd.choice([1, 3, 40, 300, 2000, 9000])*1024))
    r = sp.run(['sload.f2fs', '-f', root, img], stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    if 'Done:' not in r.stdout: print(r.stdout[-600:]); sys.exit(1)  # its closing fsck may flag a cosmetic item


def patch(src, dst, edits):
    shutil.copyfile(src, dst, follow_symlinks=False)
    with dst.open('r+b') as f:
        for off, data in edits:
            f.seek(off)
            f.write(data)


def block(img, n):
    with img.open('rb') as f:
        f.seek(n*4096)
        return f.read(4096)


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out/'tmp'
    tmp.mkdir(exist_ok=True)
    fresh = out/'fresh'
    mkfs(fresh, '')
    aged = out/'aged'
    mkfs(aged, '')
    populate(aged, tmp)
    cp = {i: 512+512*i for i in range(2)}  # cp_blkaddr for this geometry, checked by the tool
    # Damaged superblock copy 0 (magic), copy 0 field with checksum, both copies.
    patch(aged, out/'sb0-magic', [(1024, b'\0\0\0\0')])
    patch(aged, out/'sb0-field', [(1024+24, b'\x02')])
    patch(aged, out/'sb-both', [(1024, b'\0\0\0\0'), (4096+1024, b'\0\0\0\0')])
    # Stale checkpoint: a newer pack that fails its checksum, then both.
    newer = max(range(2), key=lambda i: int.from_bytes(block(aged, cp[i])[:8], 'little'))
    older = 1-newer
    patch(aged, out/'cp-stale', [(cp[newer]*4096+300, b'\xff')])
    patch(aged, out/'cp-both', [(cp[0]*4096+300, b'\xff'), (cp[1]*4096+300, b'\xff')])
    # A pack whose second block carries another generation.
    patch(aged, out/'cp-tail', [(cp[newer]*4096+4096*0+100, bytes([block(aged, cp[newer])[100]^1]))])
    # Ciphertext-like start, as with metadata encryption.
    rnd = random.Random(11)
    patch(aged, out/'cipher', [(0, rnd.randbytes(64*4096))])
    shutil.rmtree(tmp)
    print(sorted(p.name for p in out.iterdir()))


if __name__ == '__main__':
    main(sys.argv[1])
