#!/bin/bash
set -eu
while [[ ! -f /run/server7/warn ]]; do sleep 1; done
for tty in /dev/pts/[0-9]*; do
    [[ -c $tty ]] || continue
    timeout 1 bash -c 'printf "\r\nServer7 is closing. Save work and log out now.\r\n" > "$1"' _ "$tty" || :
done
