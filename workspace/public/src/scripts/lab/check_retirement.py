"""Read-only pre-removal check against a private dependency snapshot.

Run from the lab checkout at low priority. A clean result still needs a human
check for new owners, computed paths and files the audit could not read.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

INPUTS = ('.py', '.sh', '.bash', '.rs', '.c', '.h', '.json', '.jsonl', '.ndjson',
          '.receipt', '.journal', '.manifest', '.yaml', '.yml', '.toml', '.env',
          '.paths', '.mk', '.ini', '.conf')


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', *args])


def require(ok, reason):
    if not ok:
        raise SystemExit('HOLD ' + reason)


def status(row, root):
    tip = row['tip at start']
    branch = row['branch']
    require(git('-C', root, 'rev-parse', 'HEAD').decode().strip() == tip, 'changed HEAD')
    require(git('-C', root, 'symbolic-ref', '--short', 'HEAD').decode().strip() == branch,
            'changed branch')
    git('merge-base', '--is-ancestor', tip, 'main')
    raw = git('-C', root, 'status', '--porcelain=v1', '--ignored=traditional',
              '--untracked-files=all', '-z')
    for item in raw.split(b'\0'):
        if item:
            require(item.startswith(b'!! ') and item.endswith(b'.pyc') and b'__pycache__/' in item,
                    'unreviewed working or ignored file')
    print('Checked tip, ancestry and working files for', branch, flush=True)


def mentions(path, names):
    with open(path, 'rb') as stream:
        tail = b''
        while data := stream.read(1048576):
            block = tail + data
            if any(name in block for name in names):
                return True
            tail = block[-max(map(len, names)):]
    return False


def inbound(trees, targets, audit):
    skipped = set(trees) | {str(audit), str(audit.parents[1] / 'process-tmp')}
    errors = set()
    hits = 0
    for tree in trees:
        # A tracked alias wholly inside its own checkout leaves with that checkout.
        others = targets - {Path(tree)}
        if not others:
            continue
        foreign_names = [os.fsencode(root.name) for root in others]
        stack = [tree]
        while stack:
            base = stack.pop()
            try:
                with os.scandir(base) as scan:
                    for item in scan:
                        if item.name == '.git' or item.path in skipped:
                            continue
                        try:
                            if item.is_symlink():
                                dest = Path(os.path.abspath(os.path.join(base, os.readlink(item.path))))
                                hits += any(dest.is_relative_to(root) for root in others)
                            elif item.is_dir(follow_symlinks=False):
                                stack.append(item.path)
                            elif item.is_file(follow_symlinks=False) and item.name.endswith(INPUTS):
                                if 'grant' in item.name.lower() or 'session.json' in item.name:
                                    continue
                                hits += mentions(item.path, foreign_names)
                        except OSError:
                            errors.add(item.path)
            except OSError:
                errors.add(base)
    known = {p for _, p, _ in json.loads((audit / 'unreadable.json').read_bytes())}
    require(not errors - known, 'new unreadable paths')
    require(not hits, f'{hits} incoming references to review privately')
    print('No matching inbound links or literal build and record names')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('snapshot', type=Path)
    cli.add_argument('branch', nargs='*', help='candidate branch names, default all candidates')
    cli.add_argument('--git-only', action='store_true')
    args = cli.parse_args()
    audit = args.snapshot.resolve(strict=True)
    with (audit / 'worktrees.csv').open() as stream:
        roots = {r['alias']: Path(r['folder']) for r in csv.DictReader(stream)}
    with (audit / 'removal.csv').open() as stream:
        rows = [r for r in csv.DictReader(stream) if r['verdict'] == 'candidate'
                and (not args.branch or r['branch'] in args.branch)]
    require(rows and set(args.branch) <= {r['branch'] for r in rows}, 'not a candidate')
    for row in rows:
        status(row, roots[row['tree']])
    if args.git_only:
        print('Git only. Inbound checks still required.')
        return
    require(os.nice(0) >= 10, 'run at reduced priority')
    trees = [os.fsdecode(x[9:]) for x in git('worktree', 'list', '--porcelain', '-z').split(b'\0')
             if x.startswith(b'worktree ')]
    targets = {roots[r['tree']] for r in rows}
    require(all(str(root) in trees for root in targets), 'worktree list changed')
    inbound(trees, targets, audit)
    for row in rows:
        status(row, roots[row['tree']])
    print('Confirm no active owners or unrecorded dependencies before removal.')


if __name__ == '__main__':
    main()
