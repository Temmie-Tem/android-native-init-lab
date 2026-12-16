#!/bin/sh
# Guest only, after the stock tests. VM addressing never selects a phone interface.
set -eu
test "$(findmnt -n -o SOURCE /)" = /dev/vda
test "$(cat /proc/1/comm)" = systemd
cd /run/port
app=/srv/HoneyDispatch
units=/etc/systemd/system
for u in hdweb hdcollect hdpcap; do
    id "$u" >/dev/null 2>&1 || useradd --system --user-group --no-create-home -s /usr/sbin/nologin "$u"
done
install -d -m 0700 -o hdweb "$app/storage" "$app/storage/reports"
install -d -m 0700 -o hdpcap /var/lib/hdpcap
install -d -m 0700 -o hdcollect /var/lib/hdstore
install -d /hdstore /var/log/hd /var/lib/logrotate "$units/nginx.service.d" /etc/systemd/journald.conf.d
cat > /etc/tmpfiles.d/hd.conf <<'CONF'
d /run/honeydispatch 2750 hdweb www-data -
d /run/hdfeed 2750 hdweb hdcollect -
CONF
systemd-tmpfiles --create /etc/tmpfiles.d/hd.conf
grep -q 'fixture.invalid' /etc/hosts || echo '10.0.2.100 fixture.invalid' >> /etc/hosts
printf '[Journal]\nSystemMaxUse=32M\nSystemMaxFileSize=4M\n' > /etc/systemd/journald.conf.d/hd.conf
install -m 0644 collect.py feed.py "$app/"
install -m 0644 honeydispatch.env /etc/default/honeydispatch
install -m 0644 logrotate /etc/logrotate.d/hd
install -m 0644 hdstore.mount hd-rotate.service "$units/"
python3 -B units.py "$units"
install -m 0644 nginx-override.conf "$units/nginx.service.d/hd.conf"
unlink /etc/nginx/sites-enabled/default 2>/dev/null || test ! -e /etc/nginx/sites-enabled/default
install -m 0644 "$app/deploy/nginx/honeydispatch_limits.conf" /etc/nginx/conf.d/
install -m 0644 nginx.conf /etc/nginx/sites-enabled/hd
nginx -t
nft -c -f nftables.conf
install -m 0644 nftables.conf /etc/nftables.conf
systemctl daemon-reload
systemctl reload nftables
systemctl restart systemd-journald
sh vm-link.sh
systemctl enable hdstore.mount hd-web hd-collector hd-pcap hd-archive.timer hd-summary.timer hd-daily.timer hd-rotate.timer
systemctl start hdstore.mount
findmnt -n -o TARGET,OPTIONS /hdstore
systemctl start hd-web hd-collector hd-pcap hd-archive.timer hd-summary.timer hd-daily.timer hd-rotate.timer
systemctl restart nginx
sleep 5
systemctl is-active hd-web hd-collector hd-pcap nginx
