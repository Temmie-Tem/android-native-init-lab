"""Compare closed FYG8 BOOT images with the proposed server tree. No AP output."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]
sys.path[:0] = [str(HERE.parent/'perf'), str(SRC/'scripts/revalidation')]
import build_dt
from prepare import RDX_NODE, audit_candidate, digest, memreserve, nodes
from s22plus_boot_verify import parse_boot_v4


def compare(headers, live, intact, boots, work):
    # Apply the same bandwidth overlay to the intact A tree, as in server4's first step.
    build_dt.build(headers, intact, live, work)
    proposed = work/'g0q-bwmon.dtb'
    audit_candidate(live, proposed)
    # Reverse the single edit on a throwaway copy and compare actual loader bytes.
    released = work/'comparison.dtb'
    shutil.copyfile(proposed, released)
    subprocess.run(['fdtput', '-r', released, RDX_NODE], check=True)
    expected = nodes(released)
    expected[RDX_NODE] = nodes(intact)[RDX_NODE]
    print('proposed_dtb_sha256', digest(proposed), 'comparison_dtb_sha256', digest(released))
    print('only_rdx', nodes(proposed) == expected,
          'reserve_map_equal', memreserve(proposed) == memreserve(released) == memreserve(intact))
    before, after = released.read_bytes(), proposed.read_bytes()
    for index, path in enumerate(boots, 1):
        payload = parse_boot_v4(path.read_bytes()).kernel
        # Zero for both means neither exact tree matched. Never infer eligibility.
        print('input', index, 'released_matches', payload.count(before), 'restored_matches', payload.count(after))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('headers', type=Path, help='Linux headers root containing include/dt-bindings')
    parser.add_argument('live', type=Path, help='archived FYG8 stock FDT')
    parser.add_argument('intact', type=Path, help='intact DTB from the A comparison')
    parser.add_argument('boots', type=Path, nargs='+', help='retained boot.img files in comparison order')
    args = parser.parse_args()
    scratch = SRC.parents[1]/'private/scratch'
    scratch.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        os.environ['TMPDIR'] = tmp
        compare(args.headers, args.live, args.intact, args.boots, Path(tmp))
