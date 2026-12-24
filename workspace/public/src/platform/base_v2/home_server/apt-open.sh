#!/bin/sh
if ! test -r /run/server7/allow; then
    echo "check=apt_window measured=closed limit=open. Save work and log out." >&2
    exit 1
fi
