#!/usr/bin/env python3
"""Echo each U6 receipt on one SSH connection. Preserve the private transcript."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import threading
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--ssh', default='./connect.sh')
# VM-only peer wraps the same guest program with status and second-arm checks.
parser.add_argument('--raw', action='store_true', help=argparse.SUPPRESS)
parser.add_argument('--cmd', default='u6-read', help=argparse.SUPPRESS)
args = parser.parse_args()
os.umask(0o077)
path = Path('u6-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ') + '.log')
start = time.monotonic()
last = '(none)'
number = 0
stage = re.compile(r'U6 ([1-9][0-9]?) [a-z0-9-]+')
summary = ('sequence=', 'warm_stopped=', 'stopped=', 'warm_rc=', 'read_rc=', 'worker=',
           'unconfirmed=', 'descriptors=', 'gpt_', 'lu=', 'pa_', 'a=', 'pre_eol=',
           'items_failed=')


def waiting():
    while proc.poll() is None:
        time.sleep(5)
        if proc.poll() is None:
            print(f'Waiting for SSH. Last stage {last}', flush=True)


with path.open('x', buffering=1) as log:
    if not args.raw:
        print(f'Private transcript {path}', flush=True)
    with subprocess.Popen([args.ssh, 'ssh', args.cmd], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors='replace', bufsize=1) as proc:
        if not args.raw:
            threading.Thread(target=waiting, daemon=True).start()
        for line in proc.stdout:
            line = line.rstrip('\n')
            record = f'{time.monotonic()-start:7.2f}s {line}'
            print(record, file=log)
            match = stage.fullmatch(line)
            if args.raw or match or line.startswith(summary):
                print(line if args.raw else record, flush=True)
            if match:
                number += 1
                if int(match[1]) != number or number > 64:
                    proc.stdin.close()
                    raise SystemExit('Out-of-order receipt. No further acknowledgments.')
                last = line
                try:
                    proc.stdin.write(match[1]+'\n')
                    proc.stdin.flush()
                except BrokenPipeError:
                    break
        rc = proc.wait()
    end = f'SSH ended rc={rc}. Last stage {last}'
    print(end, file=log)
    print(end, flush=True)
raise SystemExit(rc)
