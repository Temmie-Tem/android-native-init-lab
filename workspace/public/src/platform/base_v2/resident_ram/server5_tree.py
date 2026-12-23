#!/usr/bin/python3 -I
"""Small directory listing for the RAM guest. Never follow directory symlinks."""
from pathlib import Path
import sys


def show(path,depth):
    try:
        names=sorted(path.iterdir())
    except OSError:
        print('    '*depth+'[unreadable]')
        return
    for node in names:
        print('    '*depth+'|-- '+''.join(c if c.isprintable() else '?' for c in node.name))
        if depth<32 and not node.is_symlink() and node.is_dir():
            show(node,depth+1)


if __name__=='__main__':
    if len(sys.argv)>2:
        raise SystemExit('tree [directory]')
    show(Path(sys.argv[1] if sys.argv[1:] else '.'),0)
