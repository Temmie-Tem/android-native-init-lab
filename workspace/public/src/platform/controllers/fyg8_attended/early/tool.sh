#!/network/busybox sh
b=/network/busybox
case "$1" in
 sleep|chroot) exit 0 ;;
 ifconfig) if [ "$#" -gt 3 ] && "$b" grep -q diag=mismatch /diag; then exit 0; fi ;;
 udhcpc) if "$b" grep -q diag=no-dhcp /diag; then exit 1; fi ;;
 ping) if "$b" grep -q diag=no-gateway /diag; then exit 1; fi ;;
esac
exec "$b" "$@"
