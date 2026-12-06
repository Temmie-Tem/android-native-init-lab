set -eu
B=/system/bin/toybox
[ "$($B readlink /proc/self/ns/mnt)" != "$1" ]
$B mount -o private none /
if $B grep -q ' /mnt ' /proc/self/mountinfo; then $B mount -o private none /mnt; fi
cover=$($B grep -E '^[^ ]+ [^ ]+ [^ ]+ [^ ]+ (/|/mnt) ' /proc/self/mountinfo)
[ -n "$cover" ]
case "$cover" in *' shared:'*|*' master:'*|*' propagate_from:'*) exit 21 ;; esac
[ -d /mnt ] || exit 21
[ ! -L /mnt ] || exit 21
$B mount -t tmpfs -o size=4m,nr_inodes=16,mode=0700,nosuid,nodev tmpfs /mnt
[ "$($B stat -f -c %T /mnt)" = tmpfs ]
umask 077
$B cat > /mnt/reader
[ "$($B wc -c </mnt/reader)" -eq "$2" ]
sum=$($B sha256sum /mnt/reader)
[ "${sum%% *}" = "$3" ]
$B chmod 0500 /mnt/reader
u=$($B readlink -f /dev/block/by-name/userdata)
case "${u##*/}" in sd?40) ;; *) exit 22 ;; esac
r=$($B readlink -f "/sys/class/block/${u##*/}")
p=${r%/*}
case "$p" in /sys/devices/platform/soc*/1d84000.ufshc/host*/target*/*:0:0:0/block/sd?) ;; *) exit 23 ;; esac
n="$p/${p##*/}41"
d="/dev/block/${p##*/}41"
identify(){
    [ -b "$d" ] &&
    [ "$($B readlink -f "$d")" = "$d" ] &&
    [ "$($B readlink -f /dev/block/by-name/userdata)" = "$u" ] &&
    [ "$($B readlink -f "/sys/class/block/${u##*/}")" = "$r" ] &&
    [ "$($B readlink -f "/sys/class/block/${d##*/}")" = "$n" ] &&
    [ "$($B cat "$n/partition")" = 41 ] &&
    [ "$($B sed -n 's/^PARTNAME=//p' "$n/uevent")" = native_data ] &&
    [ "$($B cat "$n/start")" = 96923648 ] &&
    [ "$($B cat "$n/size")" = 401516544 ] &&
    [ "$($B cat "$p/size")" = 498442240 ] &&
    [ "$($B cat "$p/queue/logical_block_size")" = 4096 ] &&
    IFS=: read -r a b < "$n/dev" &&
    [ "$($B stat -c %t:%T "$d")" = "$(printf '%x:%x' "$a" "$b")" ]
}
identify
/mnt/reader "$d" "$4" "$a" "$b" handset
identify
printf 'BOUND_END\n'
