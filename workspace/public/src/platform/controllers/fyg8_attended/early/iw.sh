#!/network/busybox sh
/network/busybox grep -q diag=no-interface /diag && exit 1
echo "type managed"
