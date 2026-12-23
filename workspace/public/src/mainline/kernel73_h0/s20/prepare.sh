#!/bin/bash
source "$(dirname "$0")/../env.sh"
mkdir -p "$A"/{stock,tmp}
ln -s "$Y/input" "$A/input"
cp "$A/input/dtbo" "$A/stock/"
job python3 -B "$B/base_v1/ramdisk.py" "$A"
file "$A"/candidate/ramfs/{init,memlat}
python3 "$C/stage.py" s20 "$A"
