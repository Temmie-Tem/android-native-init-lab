set -eu
test -z "$(ip -4 route show default)"
test -z "$(ip -6 route show default)"
nft list chain inet hd output
findmnt -n -o OPTIONS /hdstore
runuser -u hdcollect -- python3 - <<'PY'
import errno, socket
for ip in ("1.1.1.1", "2606:4700:4700::1111"):
    try:
        socket.create_connection((ip, 443), timeout=1)
    except OSError as exc:
        print("no route", exc.errno)
        assert exc.errno == errno.ENETUNREACH
    else:
        raise SystemExit(1)
PY
