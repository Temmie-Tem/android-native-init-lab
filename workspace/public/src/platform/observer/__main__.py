"""H0 only. There is no handset backend in this command."""
import argparse
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import study
from common import HERE, read, publish, label


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    for name in ('plan','start','verify','status'):
        p = sub.add_parser(name)
        if name!='plan':
            p.add_argument('name',type=label)
        if name in ('start','plan'):
            p.add_argument('--recipe',type=Path,default=HERE/'matrix.json')
    args = parser.parse_args()
    if args.command=='plan':
        return study.describe(read(args.recipe.resolve()))
    if args.command=='start':
        root = study.start(args.name,read(args.recipe.resolve()))
    else:
        root = study.STORE/args.name
    from verify import verify, status
    if args.command=='status':
        return status(root)
    report = verify(root)
    if args.command=='start':
        publish(root/'verified.json',report)
    return report


if __name__=='__main__':
    print(json.dumps(main(),indent=2))
