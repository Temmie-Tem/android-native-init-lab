#!/bin/bash
source "$(dirname "$0")/../env.sh"
patch --fuzz=0 -o s22/ncm.py "$R/tests/s22plus_ncm_notify.py" "$C/s22/ncm-test.patch"
job python3 -IBu s22/ncm.py
