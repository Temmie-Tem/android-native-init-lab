"""Check WREG2's independent release literal, even when vermagic is correct."""
import re
import sys
from pathlib import Path


def check(module, release):
    literals = re.findall(rb'(?:^|\0)([0-9][-.+a-zA-Z0-9]+-g0q-ram-h0)\0', module.read_bytes())
    got = [s.decode('ascii') for s in literals]
    print(f'check=WREG2_release image={module.parent.name} value={got} limit={[release]}')
    if got != [release]:
        raise SystemExit(1)


if __name__ == '__main__':
    for path in sys.argv[2:]:
        check(Path(path), sys.argv[1])
