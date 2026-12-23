#!/bin/bash
set -eu
for mode in board model; do
    src=$1/candidate/linux-7.2.11
    obj=$1/candidate/kernel-build
    extra=()
    if [[ $mode == model ]]; then
        src=$1/model-src
        obj=$1/usb-model-kernel
        extra=(-e PCI_HOST_GENERIC)
    fi
    "$src/scripts/config" --file "$obj/.config" -e NETDEVICES -e WIRELESS -e WLAN -e PACKET \
        -e CFG80211 -e WLAN_VENDOR_BROADCOM -e BRCMFMAC -e BRCMFMAC_PCIE -d BRCMFMAC_USB \
        -e FW_LOADER -e CRYPTO_LIB_SHA256 -e RFKILL -e CFG80211_CERTIFICATION_ONUS -d CFG80211_REQUIRE_SIGNED_REGDB \
        -d CFG80211_USE_KERNEL_REGDB_KEYS -d CFG80211_WEXT -d FW_LOADER_USER_HELPER \
        -d MAC80211 -d ETHERNET -d NET_CORE -d NET_VENDOR_REALTEK -e SHMEM -e TMPFS \
        -d SYSTEM_TRUSTED_KEYRING -d KEYS -d SYSVIPC -e EVENTFD -e TIMERFD -e SIGNALFD -e INOTIFY_USER -e PROC_SYSCTL \
        -e CRYPTO -e CRYPTO_SHA256 -e PRINTK_TIME -e SECURITY_DMESG_RESTRICT \
        "${extra[@]}"
    make -s -C "$src" O="$obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j6 olddefconfig
done
