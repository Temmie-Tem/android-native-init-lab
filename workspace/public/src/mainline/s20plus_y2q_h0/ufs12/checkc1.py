"""Replay the C1 VM runs: the guest's layout lines must equal the host build of the same
decoder on the same fixture, and the backend must only have read metadata blocks of sda37.

Usage: checkc1.py PRIVATE_DIR   (needs the fixtures and vm-* directories there)"""
from pathlib import Path
import json
import re
import struct
import subprocess as sp
import sys

REGION = 24121344//8          # first 4 KiB block of sda37
CAPACITY = 59443679
EXPECT = {                    # substring that must appear, besides the common checks
    'sb0-magic': ['layout valid_copies=1 used_copy=1'],
    'sb0-field': ['NOTE check=sb_crc copy=0', 'layout valid_copies=1 used_copy=1'],
    'sb-both': ['layout opaque=1 ciphertext_possible=0'],
    'cipher': ['layout opaque=1 ciphertext_possible=1'],
    'cp-stale': ['NOTE pack=0 check=cp_crc', 'layout selected=1 valid_packs=1'],
    'cp-tail': ['NOTE pack=0 check=cp_crc', 'layout selected=1 valid_packs=1'],
    'cp-both': ['NOTE check=valid_packs_min measured=0 limit=1'],
    'mounted': ['layout compact=1'],
    'aged': ['layout compact=0', 'layout valid_copies=2 used_copy=0'],
    'fresh': ['layout valid_copies=2 used_copy=0'],
}


def native(d):
    exe = d/'tmp/c1-native'
    sp.run(['gcc', '-Wall', '-Wextra', '-Werror', '-O2', '-DC1_FIXTURE', Path(__file__).with_name('c1.c'),
            '-lm', '-l:libcrypto.so.3', '-o', exe], check=True)
    return exe


def fixture_main_first(image):
    with image.open('rb') as f:
        f.seek(1024)
        sb = f.read(4096)
    if struct.unpack_from('<I', sb, 0)[0] != 0xf2f52010:
        f.close()
        with image.open('rb') as f:
            f.seek(4096+1024)
            sb = f.read(4096)
        if struct.unpack_from('<I', sb, 0)[0] != 0xf2f52010:
            return 2          # opaque: only the two superblock blocks may be read
    return struct.unpack_from('<I', sb, 92)[0]


def lines(path):
    out = []
    for line in path.read_text().splitlines():
        m = re.match(r'\s*[\d.]+s (.*)', line)
        if m: out.append(m[1])
    return out


def trace(d, case, exe):
    o = d/('vm-'+case)
    fx = d/'fixtures'/(case if (d/'fixtures'/case).is_file() else 'aged')
    log = (o/'qemu.log').read_text()
    assert 'pwrite' not in log and 'pwritev' not in log.replace('bdrv_co_pwritev','') or \
        'blk_co_pwritev' not in log, case
    assert 'ufs_err_' not in log and 'ufs_exec_task' not in log, case
    rows = [(blk, int(pos), int(n)) for blk, pos, n in re.findall(
        r'blk_co_preadv blk (\S+) .*?offset (\d+) bytes (\d+)', log)]
    lu0 = rows[0][0]
    region = [(p//4096-REGION, n//4096) for b, p, n in rows
              if b == lu0 and REGION*4096 <= p < (REGION+CAPACITY)*4096]
    limit = fixture_main_first(fx)
    # Only the volume's metadata may be read; never the main (data) area.
    assert region and all(0 <= s and s+n <= limit for s, n in region), (case, limit, region)
    transcript, = o.glob('c1-*.log')
    got = lines(transcript)
    assert 'SSH ended rc=0. Last stage C1 28 done' in transcript.read_text().splitlines()[-1], case
    layout = [x for x in got if x.startswith(('layout ', 'NOTE ', 'REFUSE '))
              and not x.startswith(('layout lu=0 slot', 'layout job='))]
    want = sp.run([exe, fx], check=True, stdout=sp.PIPE, text=True).stdout.splitlines()
    want = [x for x in want if x.startswith(('layout ', 'NOTE ', 'REFUSE '))]
    # The only intended difference: the VM partition is far larger than the fixture file.
    drop = lambda rows: [re.sub(r' tail_blocks=\d+', '', x) for x in rows]
    vol = re.search(r' blocks=(\d+) sections=', '\n'.join(layout))
    tail = re.search(r'tail_blocks=(\d+)', '\n'.join(layout))
    if vol:
        assert int(tail[1]) == CAPACITY-int(vol[1]), case
    layout, want = drop(layout), drop(want)
    assert layout == want, (case, [x for x in layout if x not in want][:3], [x for x in want if x not in layout][:3])
    assert not any(x.startswith('REFUSE') for x in got), case
    jobs = re.findall(r'^layout job=(\d) reads=(\d+) rc=0$', '\n'.join(got), re.M)
    assert [j for j, _ in jobs] == ['0', '1', '2'], (case, jobs)
    assert sum(n for _, n in region) == sum(int(r) for _, r in jobs), (case, region, jobs)
    assert {m[1] for x in got if (m := re.fullmatch(r'job=(superblocks|checkpoints|space) rc=0 peak_slots=\d+', x))} == {'superblocks', 'checkpoints', 'space'}, case
    for key in EXPECT.get(case, []):
        assert any(x.startswith(key) for x in got), (case, key)
    assert 'worker=0' in got, case
    # Privacy: only layout numbers and hashes. No label, UUID or path text from the volume.
    for x in got:
        if x.startswith('layout '):
            assert re.fullmatch(r'[a-z0-9_=. -]+', x), (case, x)
    return dict(case=case, reads=sum(n for _, n in region), main_first=limit, lines=len(layout))


if __name__ == '__main__':
    d = Path(sys.argv[1]).resolve(strict=True)
    exe = native(d)
    cases = sys.argv[2:] or sorted(p.name[3:] for p in d.glob('vm-*') if (p/'ssh.out').is_file() and any(p.glob('c1-*.log'))
                   and (d/'fixtures'/p.name[3:]).is_file())
    result = [trace(d, c, exe) for c in cases]
    (d/'c1-checks.json').write_text(json.dumps(result, indent=2)+'\n')
    print('PASS', len(result), 'fixture cases', [r['case'] for r in result])
