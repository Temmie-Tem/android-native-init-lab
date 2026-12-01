# S22+ single-mount installed init

The new FYG8 candidate admits the same UFS partition as the previous read-only
trial. The kernel verifies its pinned GPT, LU, extent, first block and read-only
state. The kernel module contains no ext4 mount or exclusive-claim routine.
RAM opens the reported device read-only and performs the sole ext4 mount with
journal replay disabled. It validates the installed tree and makes that same
mount the root of the installed init. The original RAM observer remains alive
to verify the new PID 1, its root and its executable. The host requires the
partition identity in the first signed frame to agree with the installed root
in the second frame before accepting a positive. Both frame digests bind the
immediate return request.

| ARM64 guest | Installed PID 1 | Signed post at guest uptime | Return |
| --- | --- | ---: | --- |
| Read-only virtio disk with the admitted model tree | Proved | 102.221 s | Two-frame ACK, guest exited |
| Same media path with foreign marker | Refused | 101.046 s | Two-frame ACK, guest exited |
| Actual handset module on QEMU's incompatible board | Refused before mount, ENODEV | 61.392 s | Two-frame ACK, guest exited |

The positive guest substitutes virtio's device-number attribute and the model
disk's first-block digest. It uses the handset open-by-fd mount, signed report
producers, tree checker and actual installed SysVinit. The wrong-board guest
loads the actual handset module. Independent review also exercised an
authenticated but impossible combination: a failed module load followed by a
mount-stage EBUSY. The decoder rejects it. In this case the producer can only
report ENODEV.

Two independent packages contained the same boot-only AP
`00c48a97b2b86179702f10a1b238819c783d7a3cd44849231c6cd4d96d6b30f9`.
The loader passed 20 modeled cases and the EL1, EL2 and EL3 entry checks.
The designated Odin accepted both the final candidate and the original
Android AP in the USB-hidden parser test. Source and private evidence are
retained under `workspace/private/outputs/s22plus-single-mount-h0-20261202-1`.

The v1 child and v93 bridge were reviewed. Before the first hardware dispatch
an S20+-only change to the shared contract made their bound source digests
stale. The original parent has its actual approval, zero reservations and zero
device effects. The v2 child review and v94 bridge independently confirmed
the updated common bytes and the identical candidate. The new prepared owner
is `workspace/private/outputs/s22plus-single-mount-h0-20261202-2`.

## Handset result

The v94 owner observed the installed init running as PID 1 at guest
BOOTTIME 70.504 s, with zero module, receipt or handoff errors. On the
original authenticated connection the pre-mount device number matched the
PID 1 root. The verified pair selected the immediate Download return, and
the phone booted original Android. Fresh rooted health verified the target
and original partition digests. The closed result was
`PASS_MAINLINE_INSTALLED_PID1 / ANDROID_CLOSED_HEALTHY`. The original
return owner used one candidate transfer and one Android transfer. No
operator intervention or 555-second fallback was needed.

| Event | Seconds from child grant |
| --- | ---: |
| Candidate transfer complete | 22.45 |
| Verified reports and immediate return complete | 117.16 |
| Original Android transfer complete | 125.55 |
| Fresh original Android health and closure | 179.12 |

Closure receipt `6c64d565c18d534247e6038a51a8692107e1e17b6701b58c60a8329bb915b86e`
is bound to the prepared v94 owner. The server goal rederived the same
result from the raw captures and now selects installed-root Wi-Fi.

## Network integration

The PID 1 image uses a kernel with WLAN disabled. The retained gateway-proven
station kernel differs, but its source and export provenance survives. Its
Image matches the retained PCIe-corrected link result. The same read-only UFS
module built against that station kernel's donor build. All 307 imported
symbols appear in the export table. Offline overlay application succeeded on
the exact station DT. UFS changes from disabled to enabled while the WLAN
regulator remains disabled until the post-arm gate. An additional ARM64 guest used the exact gateway-proven Wi-Fi kernel Image
and a virtio module built against its matching donor configuration. The
single-mount path observed installed PID 1 at 69.448 s and the original socket
verified the return ACK. This guest had no physical PCIe radio. The remaining tests concern a station running on the installed
root and an authenticated LAN session whose peer and process root match that
boot. The existing USB SSH session is a different path.

See the [single-mount execution profile](../operations/S22PLUS_MAINLINE_SINGLE_MOUNT_V1.md)
and [server goal](../operations/S22PLUS_MAINLINE_SERVER_GOAL_V1.md).
