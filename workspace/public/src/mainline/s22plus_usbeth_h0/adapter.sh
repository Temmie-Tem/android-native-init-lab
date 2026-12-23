#!/bin/sh
# Read the local sysfs tree, or an offline copy. Never emit paths or netdev names.
cd "${1:-/sys}" || exit 1

field() {
    if IFS= read -r value 2>/dev/null < "$1"; then
        printf '%s' "$value"
    else
        printf '?'
    fi
}

for dev in bus/usb/devices/[0-9]*-*; do
    case "$dev" in *:*) continue ;; esac
    [ -d "$dev" ] || continue
    printf 'USB %s:%s bcdDevice=%s USB_Mbps=%s\n' \
        "$(field "$dev/idVendor")" "$(field "$dev/idProduct")" \
        "$(field "$dev/bcdDevice")" "$(field "$dev/speed")"
    for iface in "$dev"/"${dev##*/}":*; do
        [ -d "$iface" ] || continue
        driver=$(readlink "$iface/driver" 2>/dev/null) || driver='?'
        printf '  interface=%s/%s/%s driver=%s\n' \
            "$(field "$iface/bInterfaceClass")" "$(field "$iface/bInterfaceSubClass")" \
            "$(field "$iface/bInterfaceProtocol")" "${driver##*/}"
        for entry in "$iface"/net/*; do
            [ -d "$entry" ] || continue
            link=class/net/${entry##*/}
            printf '    carrier=%s link_Mbps=%s duplex=%s\n' \
                "$(field "$link/carrier")" "$(field "$link/speed")" "$(field "$link/duplex")"
        done
    done
done
