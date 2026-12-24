"""Compare the C1 decoder with the local fsck.f2fs on copies of the fixtures.

Usage: c1_reference_test.py FIXTURE_DIR. Checks superblock features, the selected
checkpoint's valid block count, free segment count and node/inode counts."""
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
fx = Path(sys.argv[1]).resolve(strict=True)
with tempfile.TemporaryDirectory() as t:
    exe = Path(t)/'c1'
    sp.run(['gcc', '-Wall', '-Wextra', '-Werror', '-O2', '-DC1_FIXTURE', here/'c1.c', '-lm',
            '-l:libcrypto.so.3', '-o', exe], check=True)
    for name in ('fresh', 'aged', 'mounted'):
        img = Path(t)/name
        sp.run(['cp', '--sparse=always', fx/name, img], check=True)
        out = sp.run([exe, fx/name], check=True, stdout=sp.PIPE, text=True).stdout
        fsck = sp.run(['fsck.f2fs', '-f', img], stdout=sp.PIPE, stderr=sp.STDOUT, text=True).stdout
        sel = int(re.search(r'selected=(\d)', out)[1])
        pack = re.findall(r'pack=\d generation=\d+ .*', out)[sel]
        free_c1 = int(re.search(r'free_segments=(\d+)', pack)[1])
        valid_c1 = int(re.search(r'valid_blocks=(\d+)', pack)[1])
        nodes_c1 = int(re.search(r'nodes=(\d+)', pack)[1])
        inodes_c1 = int(re.search(r'inodes=(\d+)', pack)[1])
        feat_c1 = int(re.search(r'features=(\d+)', out)[1])
        hexes = lambda key: int(re.search(key+r'.*\[0x([0-9a-f]+)\]', fsck)[1], 16)
        assert int(re.search(r'superblock features = ([0-9a-f]+)', fsck)[1], 16) == feat_c1, name
        assert hexes('free segment_count matched with CP') == free_c1, name
        assert hexes('valid_block_count matching with CP') == valid_c1, name
        assert hexes(r'valid_node_count matching with CP \(de lookup\)') == nodes_c1, name
        assert hexes('valid_inode_count matched with CP') == inodes_c1, name
        # The decoder's own SIT-derived idle count equals the checkpoint's free count.
        assert 'free_count_matches=1' in out, name
        print(name, 'features', feat_c1, 'free', free_c1, 'valid', valid_c1, 'nodes', nodes_c1, 'inodes', inodes_c1, 'agree')
        img.unlink()
