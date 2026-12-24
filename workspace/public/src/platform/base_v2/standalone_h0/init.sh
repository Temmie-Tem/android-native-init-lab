# Inserted only in the dummy-virt initramfs, after its isolated mounts.
set -eu
test "$$" = 1 && test -f /detached-vm || exit 2
test "$(tr -d '\000' </proc/device-tree/model)" = linux,dummy-virt
mode=$(sed -n 's/.*trial=\([^ ]*\).*/\1/p' /proc/cmdline)
done_vm() { trap - EXIT; poweroff -f; }
for m in @DISK@; do insmod /mods/"$m".ko; done
n=0
while ! test -b /dev/vda && test "$n" -lt 20; do n=$((n+1)); sleep .1; done
if ! test -b /dev/vda; then
    echo "HOLD check=media value=0 limit=1"
    done_vm
fi
mount -t ext4 -o noatime,nodiscard /dev/vda /root
rc=0
/attempt "$mode" || rc=$?
case "$rc" in
    0|2) done_vm;;
    3) ;;
    *) exit 1;;
esac
umount /root
if test "$mode" = rescue-hang; then
    echo "CUT in_rescue"
    sleep 100
    exit 1
fi
if test "$mode" = radio || test "$mode" = offline; then
    for m in @WLAN@; do insmod /mods/"$m".ko; done
    /rescue-test "$mode"
    if test "$mode" = radio; then echo "H0 RESCUE_SIGNOFF"; fi
fi
# A deliberately short, monotonic rescue deadline for the H0 offline case.
if test "$mode" = offline; then
    read -r start rest </proc/uptime
    until read -r now rest </proc/uptime && test "${now%.*}" -ge "$((${start%.*}+3))"; do sleep .2; done
    test ! -e /run/ready
    echo "H0 RESCUE_TIMEOUT"
fi
if test "$mode" = wrong-ticket; then echo '0 0' >/run/ticket; fi
mount -t ext4 -o noatime,nodiscard /dev/vda /root
rc=0
/attempt finish || rc=$?
test "$rc" = 0 || test "$rc" = 2
done_vm
