#!/usr/bin/env python3
"""Run both public CI workflows against a local commit or the staged tree."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[5]
CHECKS = (
    'python3 workspace/public/src/scripts/security/repository_boundary_check.py',
    'python3 -m unittest discover -s tests -p "test_repository_boundary_check.py"',
    'python3 -I -B workspace/public/src/legacy/s22plus_v1/audit.py',
    """clean=$(mktemp -d)
mkdir -p "$clean/workspace/public/src/platform" "$clean/tests"
cp -R workspace/public/src/platform/v2 "$clean/workspace/public/src/platform/"
mkdir -p "$clean/workspace/public/src/platform/targets"
cp -R workspace/public/src/platform/targets/s22plus_fyg8 "$clean/workspace/public/src/platform/targets/"
cp tests/test_s22plus_platform_v2.py tests/test_s22plus_v2_fyg8.py "$clean/tests/"
cd "$clean"
python3 -I -B tests/test_s22plus_platform_v2.py
python3 -I -B tests/test_s22plus_v2_fyg8.py""",
)


def git(*args):
    return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args], cwd=ROOT)


def snapshot(dest, revision, env):
    # Both formats are accepted by update-index. Never touch the caller's index,
    # register a worktree or copy ignored inputs from the operator checkout.
    if revision is None:
        if git('ls-files', '--unmerged'):
            raise ValueError('unmerged index')
        entries = git('ls-files', '--stage', '-z')
        print('Checking staged files', flush=True)
    else:
        commit = git('rev-parse', '--verify', '--end-of-options', revision + '^{commit}').decode().strip()
        entries = git('ls-tree', '-rz', commit)
        print('Checking', commit, flush=True)
    objects = git('rev-parse', '--path-format=absolute', '--git-path', 'objects').decode().strip()
    setup = dict(cwd=dest, check=True, env=dict(env, GIT_ALTERNATE_OBJECT_DIRECTORIES=objects))
    subprocess.run(['git', 'init', '--quiet', '--template='], **setup)
    subprocess.run(['git', 'update-index', '-z', '--index-info'], input=entries, **setup)
    subprocess.run(['git', 'checkout-index', '--all'], **setup)


def run_checks(dest, env):
    failures = []
    for step in CHECKS:
        label = step.splitlines()[-1] if '\n' not in step else 'isolated V2 suites'
        print('+', label, flush=True)
        if subprocess.run(['bash', '-eo', 'pipefail', '-c', step], cwd=dest, env=env).returncode:
            failures.append(label)
    if failures:
        raise SystemExit('Failed checks — ' + ', '.join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--staged', action='store_true')
    group.add_argument('revision', nargs='?', default='HEAD')
    args = parser.parse_args()
    scratch = ROOT / 'workspace/private/scratch'
    if scratch.resolve() != scratch:
        raise ValueError('indirect scratch directory')
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch, prefix='pre-push-') as work:
        dest = Path(work) / 'tree'
        dest.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(('GIT_', 'PYTHON'))}
        env.update(TMPDIR=work, TEMP=work, TMP=work, PYTHONDONTWRITEBYTECODE='1')
        snapshot(dest, None if args.staged else args.revision, env)
        run_checks(dest, env)


if __name__ == '__main__':
    main()
