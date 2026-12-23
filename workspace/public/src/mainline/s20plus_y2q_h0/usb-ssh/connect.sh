#!/usr/bin/env bash
# Run as the key owner. sudo is used only for the namespace and temporary udev rule.
set -euo pipefail
[[ $EUID != 0 ]] || { echo 'Run as the key owner, without sudo.' >&2; exit 2; }
D=$(cd "$(dirname "$0")/../../../../../private/analysis/s20plus-y2q-usb-ssh-20261223" && pwd -P)
pair=$D/packaged/pair.json
. "$D/link.env"
tag=$(sha256sum "$pair")
ns=y2q-${tag:0:12}
rule=/run/udev/rules.d/79-$ns.rules
line="SUBSYSTEM==\"net\", ATTR{address}==\"$HOST_MAC\", ENV{NM_UNMANAGED}=\"1\", ENV{ID_NET_MANAGED_BY}=\"lab.y2q\""
in_ns=(sudo ip netns exec "$ns" setpriv --reuid "$UID" --regid "$(id -g)" --init-groups --)

# Match the device, not a transient interface name. Do not print its identity.
peer() {
    "$@" python3 - "$pair" "$HOST_MAC" <<'PY'
import json, pathlib, sys
expected = "y2q-" + json.load(open(sys.argv[1]))["nonce"]
attr = lambda p, k: (p/k).read_text().strip()
try:
    found = [n for n in pathlib.Path("/sys/class/net").iterdir() if attr(n,"address") == sys.argv[2]]
    if not found:
        sys.exit(1)
    n, = found
    i = (n/"device").resolve(strict=True)
    if ((i/"driver").resolve(strict=True).name != "cdc_ncm" or attr(i,"bInterfaceNumber") != "02"
        or [attr(i.parent,k) for k in ("idVendor","idProduct","product","serial","speed")]
        != ["1d6b","0104","S20+ y2q mainline witness",expected,"480"]):
        sys.exit(2)
    print(n.name)
except (OSError, ValueError):
    sys.exit(2)
PY
}

down() {
    if [[ -e $rule ]]; then
        [[ $(cat "$rule") == "$line" ]] || { echo 'Unexpected udev rule, leaving it alone.' >&2; return 1; }
    fi
    if [[ -e /run/netns/$ns ]]; then
        users=$(sudo ip netns pids "$ns")
        [[ -z $users ]] || { echo 'Close the SSH session first.' >&2; return 1; }
        if dev=$(peer "${in_ns[@]}"); then
            sudo ip -n "$ns" link set dev "$dev" down
            sudo ip -n "$ns" -4 addr flush dev "$dev"
        else
            [[ $? == 1 ]] || return 1
        fi
        sudo ip netns delete "$ns"
        sudo udevadm settle --timeout=5
    fi
    if [[ -e $rule ]]; then
        sudo unlink "$rule"
        sudo udevadm control --reload
    fi
}

case "${1:-}" in
up)
    [[ ! -e $rule && ! -e /run/netns/$ns ]] || { echo 'Run down first.' >&2; exit 1; }
    sudo ip netns add "$ns"
    trap down EXIT
    sudo ip netns exec "$ns" sysctl -qw net.ipv6.conf.all.disable_ipv6=1 net.ipv6.conf.default.disable_ipv6=1
    [[ -d /run/udev/rules.d ]] || sudo install -d -m 0755 /run/udev/rules.d
    printf '%s\n' "$line" | sudo sh -C -c 'cat > "$1"' sh "$rule"
    sudo udevadm control --reload
    echo 'Ready. Waiting up to 180 s for the matching NCM peer.' >&2
    end=$((SECONDS+180))
    until dev=$(peer); do
        [[ $? == 1 && $SECONDS -lt $end ]] || { echo 'Missing or mismatched peer.' >&2; exit 1; }
        sleep 1
    done
    sudo udevadm settle --timeout=5
    dev=$(peer)
    sudo ip link set dev "$dev" netns "$ns"
    dev=$(peer "${in_ns[@]}")
    sudo ip -n "$ns" addr add "$HOST_IP/30" dev "$dev"
    sudo ip -n "$ns" link set dev "$dev" up
    routes=$(sudo ip -n "$ns" route show default)
    [[ -z $routes ]]
    trap - EXIT
    echo 'NCM ready.'
    ;;
ssh)
    shift
    peer "${in_ns[@]}" >/dev/null
    exec "${in_ns[@]}" ssh -F /dev/null -o IdentityAgent=none -o IdentitiesOnly=yes \
        -o BatchMode=yes -o PreferredAuthentications=publickey -o ClearAllForwardings=yes \
        -o StrictHostKeyChecking=yes -o HostKeyAlias=y2q-ram -o UpdateHostKeys=no \
        -o UserKnownHostsFile="$D/keys/known_hosts" -o GlobalKnownHostsFile=/dev/null \
        -o ConnectTimeout=10 -i "$D/keys/client" "lab@$DEVICE_IP" "$@"
    ;;
down) down ;;
*) echo 'Usage: connect.sh up | ssh [command ...] | down' >&2; exit 2 ;;
esac
