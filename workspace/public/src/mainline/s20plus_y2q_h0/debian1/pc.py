"""Render a separate client next to the image keys. Never invoke it here."""
from pathlib import Path
import hashlib
import ipaddress
import os
import re
import subprocess as sp
import sys

os.umask(0o077)
here = Path(__file__).resolve().parent
d = Path(sys.argv[1]).resolve(strict=True)
assert d.parent == here.parents[4]/'private/analysis'
source = (here.parent/'usb-ssh/connect.sh').read_bytes()
assert hashlib.sha256(source).hexdigest() == 'cf986b983c66a3a9bb9da79bfae69332df63dfd542530a8e20d44a68e1f86269'
wifi = re.search(r'WIFI_PC (\d+)U', (d/'candidate/peers.h').read_text())
pc = ipaddress.IPv4Address(int(wifi[1]))
text = source.decode()
text = text[:text.index('D=$(cd')] + '''D=$(cd "$(dirname "$0")" && pwd -P)
''' + text[text.index('pair=$D'):]
i,j = text.index('ssh)\n'), text.index('down) down')
opts = text[text.index('ssh -F /dev/null'):text.index('"lab@$DEVICE_IP"')]
opts = opts.replace('ssh -F','ssh -q -p 2222 -F')
text = text[:i] + '''ssh|web|wlan-ssh|wlan-web)
    mode=$1
    shift
    peer "${in_ns[@]}" >/dev/null
    run=("${in_ns[@]}")
    target=$DEVICE_IP
    bind=()
    if [[ $mode == wlan-* ]]; then
        target=$("$D/connect.sh" ssh 'ip -4 addr show dev wlan0' |
            awk '$1 == "inet" {split($2,a,"/"); print a[1]}')
        [[ $target =~ ^[0-9]+(\\.[0-9]+){3}$ ]] || exit 1
        run=()
        bind=(-b "BOUND_HOST")
    fi
    if [[ $mode == *web ]]; then
        if [[ $mode == wlan-web ]]; then bind=(--interface "BOUND_HOST"); fi
        exec "${run[@]}" curl -qfs --noproxy '*' --max-time 8 "${bind[@]}" "http://$target:8081/"
    fi
    exec "${run[@]}" ''' + opts + '''"${bind[@]}" "lab@$target" "$@"
    ;;
''' + text[j:]
text = text.replace('BOUND_HOST',str(pc)).replace('up | ssh [command ...] | down','up | ssh | web | wlan-ssh | wlan-web | down')
out = d/'connect.sh'
out.write_text(text)
out.chmod(0o700)
sp.run(['bash','-n',out],check=True)
