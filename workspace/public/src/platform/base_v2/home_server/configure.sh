#!/network/busybox sh
# RAM only, on the just-created and compared staging directory.
set -eu
umask 022
b=/network/busybox
# Only the stopped, newly copied A tree. cp inherits the archive's
# private mode on creation and preserves existing destination modes.
install_file() {
    "$b" cp "$2" "$3"
    "$b" chmod "$1" "$3"
}
test -f usr/lib/systemd/systemd
"$b" ln -snf /usr/share/zoneinfo/Asia/Seoul etc/localtime
"$b" mkdir -p etc/apt/preferences.d etc/apt/sources.list.d etc/sudoers.d etc/ssh \
    var/log/journal etc/systemd/system/systemd-journald.service.d usr/local/sbin usr/local/bin
"$b" rm -f etc/resolv.conf etc/apt/sources.list.d/debian.sources
install_file 0644 /s7/resolv etc/resolv.conf
install_file 0644 /s7/journal etc/systemd/journald.conf
"$b" mkdir -p usr/local/lib
install_file 0644 /s7/banner.py usr/local/lib/banner.py
install_file 0644 /s7/config etc/ssh/sshd_config
install_file 0555 /s7/policy usr/local/sbin/s7-policy
install_file 0644 /s7/pins etc/apt/preferences.d/90-no-boot
install_file 0555 /s7/apt-open usr/local/sbin/s7-apt-open
# Refuse normal CLI calls before the fetch phase. Keep the dpkg and
# update hooks as well for transactions crossing the cut-off.
for cmd in apt apt-get; do
    "$b" cat >"usr/local/bin/$cmd" <<'CLI'
#!/bin/sh
/usr/local/sbin/s7-apt-open || exit 100
if test -z "${DEBIAN_FRONTEND:-}"; then
    if test -t 0; then DEBIAN_FRONTEND=teletype; else DEBIAN_FRONTEND=noninteractive; fi
    export DEBIAN_FRONTEND
fi
exec "/usr/bin/${0##*/}" "$@"
CLI
    "$b" chmod 0555 "usr/local/bin/$cmd"
done
install_file 0555 /s7/start usr/local/sbin/s7-start
install_file 0555 /s7/warn usr/local/sbin/s7-warn
"$b" tr -d '-' </proc/sys/kernel/random/uuid >etc/machine-id
echo server7 >etc/hostname
"$b" sed -i '1s/[[:space:]]localhost$/ localhost server7/' etc/hosts
echo 'lab ALL=(ALL:ALL) NOPASSWD: ALL' >etc/sudoers.d/90-lab
"$b" chmod 0440 etc/sudoers.d/90-lab
echo 'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian trixie main' >etc/apt/sources.list
"$b" cat >etc/apt/apt.conf.d/98-stay <<'EOF'
APT::Periodic::Enable "0";
APT::Get::AllowUnauthenticated "false";
Acquire::AllowInsecureRepositories "false";
Acquire::Check-Date "true";
Acquire::Check-Valid-Until "true";
Acquire::https::Verify-Peer "true";
Acquire::https::Verify-Host "true";
Acquire::Retries "1";
DPkg::Pre-Invoke { "/usr/local/sbin/s7-apt-open"; };
APT::Update::Pre-Invoke { "/usr/local/sbin/s7-apt-open"; };
DPkg::Pre-Install-Pkgs { "/usr/local/sbin/s7-policy"; };
DPkg::Tools::Options::/usr/local/sbin/s7-policy::Version "1";
EOF
echo 'if test -t 0 && test -t 1; then test ! -s /run/repair-needed || cat /run/repair-needed; LD_LIBRARY_PATH=/run/py/lib /run/py/bin/python3 -IB /usr/local/lib/banner.py; grep "^storage_4k " /run/server7/status; fi' >>etc/profile
cd etc/systemd/system
printf '[Service]\nOOMScoreAdjust=0\n' >systemd-journald.service.d/container.conf
"$b" cat >server7.target <<'EOF'
[Unit]
Description=Home Debian
Wants=basic.target systemd-user-sessions.service systemd-journald.service ssh.service cron.service s7-start.service s7-warn.service
After=basic.target
AllowIsolate=yes
EOF
"$b" mkdir -p server7.target.wants
"$b" cat >s7-start.service <<'EOF'
[Unit]
After=systemd-journald.service

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/s7-start
RemainAfterExit=yes
TimeoutStartSec=120
TimeoutStopSec=3
KillMode=control-group
EOF
"$b" cat >s7-warn.service <<'EOF'
[Unit]
After=systemd-user-sessions.service
[Service]
ExecStart=/usr/local/sbin/s7-warn
EOF
