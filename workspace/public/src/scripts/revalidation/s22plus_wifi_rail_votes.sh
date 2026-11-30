# Fixed FYG8 RC0 regulator observation. The regulator class ordinals vary by boot.
export LC_ALL=C
[ "$(/system/bin/id -u)" = 0 ] || exit 1
class=/sys/class/regulator
tree=/sys/firmware/devicetree/base/soc
rc=/sys/bus/platform/devices/1c00000.qcom,pcie
canon() { /system/bin/readlink -f "$1" 2>/dev/null; }
rc_path=$(canon "$rc") || exit 1
[ -n "$rc_path" ] && [ -d "$tree/qcom,pcie@1c00000" ] && [ "$(canon "$rc/of_node")" = "$tree/qcom,pcie@1c00000" ] || exit 1

rail_valid() {
    [ -L "$1" ] && [ -d "$1" ] && [ -L "$1/of_node" ] && [ -d "$1/of_node" ] &&
    [ -L "$rc/of_node" ] && [ -d "$rc/of_node" ] && [ -d "$rc" ] &&
    [ -L "$1/1c00000.qcom,pcie-$3" ] && [ -d "$1/1c00000.qcom,pcie-$3" ] &&
    [ "$(canon "$1/of_node")" = "$tree/rsc@17a00000/rpmh-regulator-ldob$2/regulator-pm8350-l$2" ] &&
    [ "$(canon "$rc/of_node")" = "$tree/qcom,pcie@1c00000" ] &&
    [ "$(canon "$1/1c00000.qcom,pcie-$3")" = "$rc_path" ]
}
l5= l6= seen=0
for row in "$class"/regulator.*; do
    [ -L "$row" ] || continue
    case "${row##*.}" in ''|*[!0-9]*) exit 1;; esac
    seen=$((seen+1)); [ "$seen" -le 384 ] || exit 1
    if [ -L "$row/1c00000.qcom,pcie-vreg-0p9" ]; then
        [ -z "$l5" ] && rail_valid "$row" 5 vreg-0p9 || exit 1
        l5=$row
    fi
    if [ -L "$row/1c00000.qcom,pcie-vreg-1p8" ]; then
        [ -z "$l6" ] && rail_valid "$row" 6 vreg-1p8 || exit 1
        l6=$row
    fi
done
[ -n "$l5" ] && [ -n "$l6" ] && [ "$l5" != "$l6" ] || exit 1

attribute() {
    local value
    if [ -f "$1/$2" ] && [ ! -L "$1/$2" ] && IFS= read -r value <"$1/$2"; then
        case "$2" in
            state) case "$value" in enabled|disabled) printf '%s' "$value"; return;; esac ;;
            *) case "$value" in ''|*[!0-9]*) ;; *)
                [ "${#value}" -le 9 ] && { printf '%s' "$value"; return; } ;;
               esac ;;
        esac
    fi
    printf 'unobserved'
}
sample() {
    rail_valid "$1" "$2" "$3" || return 1
    local state uv users
    state=$(attribute "$1" state); uv=$(attribute "$1" microvolts); users=$(attribute "$1" num_users)
    rail_valid "$1" "$2" "$3" || return 1
    printf 'l%s state=%s microvolts=%s num_users=%s' "$2" "$state" "$uv" "$users"
}
a=$(sample "$l5" 5 vreg-0p9 2>/dev/null) && b=$(sample "$l6" 6 vreg-1p8 2>/dev/null) || exit 1
printf '%s\n%s\n' "$a" "$b"
