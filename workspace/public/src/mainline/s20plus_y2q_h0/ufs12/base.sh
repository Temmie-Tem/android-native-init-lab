#!/bin/bash
# Prepare pristine Debian1 trees in a new private analysis directory.
set -euo pipefail
umask 077
here=$(realpath "$(dirname "$0")")
base=$(realpath "$here/../debian1")
out=$(realpath "$1")
export TMPDIR="$out/tmp" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$TMPDIR"
if [ ! -e "$out/candidate/kernel-inputs.json" ]; then
    python3 "$base/ramdisk.py" "$out" "$3" "$5"
fi
if [ "$(basename "$out")" = s20-u1 ]; then
    for mode in board model; do
        bash "$base/kernel.sh" "$out" "$mode" "$2" "$3" "$4"
    done
else
    case "$(basename "$out")" in s20-u2|s20-u3|s20-u4|s20-u5|s20-u6|s20-u6b|s20-u7c|s20-u7w|s20-u7bc|s20-u7bw|s20-u6c|s20-u7cc|s20-u7cw|s20-u8|s20-u9) ;; *) exit 2 ;; esac
    # Build only the objects here. Do not package a stock discovery path.
    sed -e "s|^here=.*|here=$base|" \
        -e 's/^opts=()/opts=(-e BLOCK -e SCSI -e SCSI_DMA -e SCSI_UFSHCD -e SCSI_UFSHCD_PLATFORM -e SCSI_UFS_QCOM -e PHY_QCOM_QMP_UFS -e CRYPTO_LIB_SHA256 -d SCSI_UFS_BSG -d SCSI_UFS_CRYPTO -d SCSI_UFS_HWMON -d SCSI_UFS_FAULT_INJECTION -d SCSI_SCAN_ASYNC -d SCSI_PROC_FS -d SCSI_LOWLEVEL -d CHR_DEV_SG -d BLK_DEV_BSG -d RPMB -d BLK_DEV_SD -d BLK_SED_OPAL -d USB_STORAGE -d SCSI_UFSHCD_PCI -d BLK_DEV -d MSDOS_PARTITION -d EFI_PARTITION -d DEVMEM)/' \
        -e 's/^"${makek\[@\]}" Image$/"${makek[@]}" vmlinux/' -e '/^file /d' "$base/kernel.sh" > "$out/base.sh"
    modes=(board model)
    case "$(basename "$out")" in
        s20-u6b|s20-u6c) sed -i -e 's/-j6 /-j8 /' "$out/base.sh" ;;
        s20-u7c|s20-u7w|s20-u7bc|s20-u7bw|s20-u7cc|s20-u7cw|s20-u8|s20-u9)
            modes=(model board)
            case "$(basename "$out")" in
                s20-u9) jobs=6 ;;
                *[bc]?) jobs=8 ;;
                *) jobs=10 ;;
            esac
            sed -i -e 's/-d BLK_DEV_SD /-e BLK_DEV_SD -e PARTITION_ADVANCED /' \
                -e 's/-d EFI_PARTITION /-e EFI_PARTITION /' -e "s/-j6 /-j$jobs /" "$out/base.sh" ;;
    esac
    for mode in "${modes[@]}"; do
        bash "$out/base.sh" "$out" "$mode" "$2" "$3" "$4"
    done
fi
