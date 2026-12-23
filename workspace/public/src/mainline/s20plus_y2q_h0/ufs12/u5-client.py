#!/usr/bin/env python3
"""Host side of the U5 stage gate. Run from the delivery directory:

    python3 u5-client.py [--ssh ./connect.sh]

Starts u5-read on the phone over SSH, shows each numbered stage line with a
host timestamp, and echoes its number back so the next stage may start. If the
echo stops (phone silent), the last printed line names the stage that was
about to run. Keep the ACM capture running in a second terminal."""
import subprocess as sp
import sys
import threading
import time

args = sys.argv[1:]
raw = '--raw' in args  # tests only: no host timestamps
if raw:
    args.remove('--raw')
program, command = './connect.sh', 'u5-read'
while args:
    flag, value, args = args[0], args[1], args[2:]
    if flag == '--ssh':
        program = value
    elif flag == '--cmd':  # tests only: wrap u5-read in a longer remote command
        command = value
    else:
        sys.exit('usage: u5-client.py [--ssh PROGRAM]')
ssh = [program, 'ssh', command]
t0 = time.monotonic()


def say(text):
    print(text if raw else f'{time.monotonic() - t0:7.2f}s {text}', flush=True)


proc = sp.Popen(ssh, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1)
last = ['(nothing yet)']


def watchdog():
    while proc.poll() is None:
        time.sleep(5)
        if not raw:
            say(f'waiting; last stage line: {last[0]}')


threading.Thread(target=watchdog, daemon=True).start()
for line in proc.stdout:
    line = line.rstrip('\n')
    say(line)
    fields = line.split()
    if len(fields) == 3 and fields[0] == 'U5' and fields[1].isdigit():
        last[0] = line
        try:
            proc.stdin.write(fields[1] + '\n')
            proc.stdin.flush()
        except BrokenPipeError:
            break
rc = proc.wait()
say(f'ssh ended rc={rc}; last stage line: {last[0]}')
sys.exit(rc)
