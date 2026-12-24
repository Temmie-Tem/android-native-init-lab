#!/bin/sh
# VM only. Only run on the original disposable copy of the verified model.
set -eu
# cwd set by RAM from the verified directory fd
test -f usr/lib/systemd/systemd
cp /config/host etc/ssh/lab_host
cp /config/lab.pub etc/ssh/lab.pub
cp /config/sshd_config etc/ssh/sshd_config
rm -f etc/resolv.conf
cp /config/resolv.conf etc/resolv.conf
cp /config/root-check usr/local/bin/root-check
cp /config/check usr/local/bin/prove
cp /config/router etc/ram-gateway
echo 'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://mirror.test/ trixie main' > etc/apt/sources.list
mkdir -p etc/apt/preferences.d var/log/journal
cat >etc/apt/preferences.d/boot <<'PIN'
Package: linux-image* linux-headers* linux-base *firmware* *microcode* *initramfs* *initrd* *bootloader* *bootctl* systemd-boot* shim* grub* flash-kernel* *u-boot* dracut* kexec* *dkms* unattended-upgrades
Pin: version *
Pin-Priority: -1
PIN
cat >etc/systemd/system/lab.target <<'UNIT'
[Unit]
Description=Isolated Debian server
Wants=systemd-user-sessions.service systemd-journald.service ssh.service cron.service prove.service
After=basic.target
AllowIsolate=yes
UNIT
cat >etc/systemd/system/prove.service <<'UNIT'
[Unit]
After=systemd-user-sessions.service ssh.service cron.service systemd-journald.service
[Service]
Type=oneshot
ExecStart=/bin/bash /usr/local/bin/prove
StandardOutput=tty
StandardError=tty
TTYPath=/dev/console
TimeoutStartSec=infinity
UNIT
cat >etc/systemd/system/lab-bus.service <<'UNIT'
[Unit]
Description=Debian package service on a private socket
[Service]
ExecStart=/usr/bin/dbus-daemon --session --nofork --address=unix:path=/run/demo-bus
User=root
UNIT
# These are VM-only host keys. No real station configuration is installed.
echo 'exit 101' >usr/sbin/policy-rc.d
chmod 755 usr/sbin/policy-rc.d
sync
tr -d '-' </proc/sys/kernel/random/uuid >etc/machine-id
echo debian >etc/hostname
mkdir -p etc/systemd/system/systemd-journald.service.d etc/systemd/system/ssh.service.d
printf '[Service]\nOOMScoreAdjust=0\n' >etc/systemd/system/systemd-journald.service.d/container.conf
printf '[Service]\nStandardError=tty\nTTYPath=/dev/console\n' >etc/systemd/system/ssh.service.d/container.conf
echo 'SSHD_OPTS=-e' >etc/default/ssh
cp /config/pressure usr/local/bin/pressure
sync
# APT hook only. No RPC and no delegation of storage controls.
cp /config/package-policy usr/local/bin/package-policy
cat >etc/apt/apt.conf.d/92-home <<'APT'
DPkg::Pre-Install-Pkgs { "/usr/local/bin/package-policy"; };
DPkg::Tools::Options::/usr/local/bin/package-policy::Version "1";
APT
sync
