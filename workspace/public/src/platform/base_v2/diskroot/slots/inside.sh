#!/bin/bash
# Fixed, read-only entry. The session provides a clean environment and no block nodes.
set -euo pipefail
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root DEBIAN_FRONTEND=noninteractive
export APT_CONFIG=/run/s4/apt.conf
fail() { printf 'check=%s value=%s limit=%s\n' "$1" "$2" "$3" >&2; exit "${4:-20}"; }
audit() {
    local issues
    issues=$(dpkg --audit 2>&1) || fail audit_exit "$?" 0
    [[ -z $issues ]] || fail dpkg_audit "${#issues}" 0
}
allowed() {
    case "${1%%:*}" in
        m1n1*|shim*|fwupd*|ovmf*|qemu-efi*|ipxe*|isolinux*|pxelinux*|ostree-boot*|linux-image*|linux-headers*|linux-base*|linux-signed*|linux-modules*|linux-kbuild*|linux-support*|linux-config*|linux-source*|kernel-package*|*bootloader*|*firmware*|*microcode*|*initramfs*|*initrd*|dracut*|flash-kernel*|*grub*|*u-boot*|*uboot*|*systemd-boot*|*shim-signed*|*efiboot*|*efivar*|lilo|extlinux|syslinux*|kexec*|*dkms*|unattended-upgrades|policy-rc-d*|live-boot*|*bootctl*|*bootmenu*|*bootflash*|*bootimg*|*bootutil*|*boot-tools*|*boot-installer*|*boot-manager*|raspi-*|depthcharge*|aboot*|yaboot*|zipl*|refind|systemd-sysv)
            fail forbidden_package "$1" permitted_main 24 ;;
    esac
}
protected() {
    case "${1%%:*}" in
        apt|bash|dpkg|sqv|ca-certificates|debian-archive-keyring|libc6|base-passwd|coreutils|mawk|init-system-helpers|sysvinit-core)
            fail protected_remove "$1" preserve 24 ;;
    esac
}
op=$1
shift
case "$op" in
guard)
    # apt Pre-Install-Pkgs v1. Validate every real unpack, including dependencies.
    while IFS= read -r deb; do
        [[ -f $deb ]] || fail archive 0 1
        pkg=$(dpkg-deb -f "$deb" Package) || fail archive_status "$?" 0
        allowed "$pkg"
        # Inspect the payload of each dependency. Do not infer contents
        # from its package name, declared section or filename.
        if ! dpkg-deb --fsys-tarfile "$deb" | tar -tf - --quoting-style=escape | awk '
            { sub(/^\.\//, "") }
            /^\// || /(^|\/)\.\.(\/|$)/ || /\\/ ||
            /^(boot|efi|lib\/(firmware|modules)|usr\/(lib|share)\/(firmware|modules|initramfs-tools|dracut|grub|shim|u-boot|systemd\/boot|kernel|linux-image[^\/]*)|etc\/(kernel|initramfs-tools|grub.d))(\/|$)/ ||
            /\.[Ee][Ff][Ii]$/ { forbidden=1 }
            END { exit forbidden }'; then
            fail forbidden_payload "$pkg" ordinary_userspace 24
        fi
        section=$(dpkg-deb -f "$deb" Section)
        case "$section" in kernel|*/kernel|firmware|bootloader) fail forbidden_section "$section" main 24 ;; esac
    done
    exit 0 ;;
status)
    audit
    printf 'dpkg audit clean. Installed packages: '
    grep -c '^Status: install ok installed$' /var/lib/dpkg/status
    df -h /
    exit 0 ;;
probe)
    for file in /var/lib/dpkg/status /usr/bin/sqv /etc/ssl/certs/ca-certificates.crt /run/s4/archive.gpg; do
        [[ -s $file ]] || fail "required_${file##*/}" 0 1
    done
    for entry in lab=1000 _apt=42; do
        uid=$(id -u "${entry%=*}") || fail account_missing 0 1
        [[ $uid == "${entry#*=}" ]] || fail "uid_${entry%=*}" "$uid" "${entry#*=}"
    done
    audit
    exit 0 ;;
update) audit; mkdir -p /var/lib/apt/s4-lists/partial; exec apt-get update ;;
install|remove|upgrade) ;;
*) fail operation 0 1 ;;
esac
audit
for pkg in "$@"; do
    allowed "$pkg"
    if [[ $op == remove ]]; then protected "$pkg"; fi
done
# Resolve names exactly before handing anything to apt-get, which also
# understands patterns and trailing plus/minus actions. Never eval client text.
if (( $# )); then
    names=$(apt-cache pkgnames)
    for pkg in "$@"; do
        grep -Fxq -- "$pkg" <<<"$names" || fail literal_name "$pkg" known_main 24
    done
fi
args=(-y --no-install-recommends -o Dpkg::Use-Pty=false -o Dpkg::Options::=--force-confold)
if [[ $op != remove ]]; then args+=(--no-remove); fi
plan=$(apt-get -s "${args[@]}" "$op" "$@") || fail solver_exit "$?" 0 24
while read -r action pkg rest; do
    case "$action" in
    Inst|Conf|Remv|Purg)
        allowed "$pkg"
        if [[ $action == Remv || $action == Purg ]]; then
            protected "$pkg"
            found=0
            for exact in "$@"; do if [[ $exact == "${pkg%%:*}" ]]; then found=1; fi; done
            [[ $op == remove && $found == 1 ]] || fail implicit_remove "$pkg" explicit 24
        fi ;;
    esac
done <<<"$plan"
echo BEGIN_TRANSACTION
apt-get "${args[@]}" -o APT::Status-Fd=1 "$op" "$@"
audit
echo END_TRANSACTION
