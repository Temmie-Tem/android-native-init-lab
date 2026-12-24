#!/bin/bash
# Exact comparison checks against the original samples. Only clock and printk are modeled.
source "$(dirname "$0")/../env.sh"
replay=$(mktemp -d "$TMPDIR/extend-XXXXXX")
trap 'rm -rf "$replay"' EXIT
mkdir "$replay/tests"
cp -r "$B/base_v1/init" "$replay"
cp "$B"/base_v1/tests/replay.{py,c} "$replay/tests/"
patch -s --batch --forward --fuzz=0 -d "$replay" -p1 < "$C/s20/52-compare30.patch"
sed -i -e 's/3552/1800/g' -e '/^#include "conditions.h"/i #define pr_info(...) fprintf(stderr, __VA_ARGS__)' "$replay/tests/replay.c"
job python3 "$replay/tests/replay.py" "$M/workspace/private/raw-logs" /tmp/claude-1000/s/771088834033/scratchpad/runs
