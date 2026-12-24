"""Read-only H0 input to a future server7 builder. Never selects a live kernel."""
import hashlib
import json
from pathlib import Path

MANIFEST='d79150ab18a98587dfde3062d08a1d0586829fc8517704d6f6edfb404a05e6d8'
BOARD_MAP='c9da61a16d2b1df4f9d84fb0a192ba2152f7449301b15953020a0b48cd3e217d'


def checked(root,name,expected):
    path=root/name
    if path.resolve()!=path or not path.is_file():
        raise ValueError(f'check={name} value=missing_or_indirect limit=regular_file')
    data=path.read_bytes()
    got=hashlib.sha256(data).hexdigest()
    if got!=expected:
        raise ValueError(f'check={name} value={got} limit={expected}')
    return data


def verify(root):
    """Verify the entire release unit, including the PCI-only fixtures."""
    hashes=json.loads(checked(root,'pins.json',MANIFEST))
    for name,digest in hashes.items():
        checked(root,name,digest)
    return hashes


def board_inputs(directory):
    """Return Image, DTB, config and exact board archive members as verified bytes."""
    root=Path(directory).absolute()
    hashes=json.loads(checked(root,'pins.json',MANIFEST))
    names=json.loads(checked(root,'server7-map.json',BOARD_MAP))
    files={name:checked(root,name,hashes[name]) for name in ('Image','dtb','.config')}
    files['modules']={key:checked(root,name,hashes[name]) for key,name in names.items()}
    return files


if __name__=='__main__':
    import sys
    root=Path(sys.argv[1]).absolute()
    print('pins',len(verify(root)),'board modules',len(board_inputs(root)['modules']))
