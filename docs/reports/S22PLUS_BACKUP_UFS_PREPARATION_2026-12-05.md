# FYG8 read-only backup preparation evidence

In the last handset run the calibrated rate arrived at +818.041 ms and the
host timed out 125.094 s after issuing its GO permit. The protected module
can take up to 150 s to initialize, and the guest can poll for the protected
partition through boot +300 s. That run retained no guest milestones after
GO. The exact cause of the previous timeout remains open.

## What the next run measures

The guest media owner reports its receipt of the authenticated GO and rate,
the start of module loading, the module result, and the result of opening
and checking the protected partition. Each fixed-size record is signed over
the current peer, nonce, guest boot ID, calibrated rate and record bytes.
The host records guest boot milliseconds and the host receipt time separately
in private files named `ufs-<stage>.json`. A module load failure ends the
sequence before a partition check. The module result distinguishes open,
finit_module and close errors. On a successful physical load an additional
read of the existing sysfs result reports the kernel worker's return code
and last step, or a separate snapshot-read error. No raw sysfs report or
partition data is needed to obtain the four milestones.

Partition success includes the receipt or model device, exclusive read-only
direct open, sector size, partition size and write-gate checks. On timeout
the reason identifies the partition receipt wait and preserves its last
read errno. Lack of a record leaves that stage unobserved. The host waits
up to 315 s total for these messages after GO. The 125 s payload timeout
resumes before reading the first allocation map. All original backup, reset
and original-Android return budgets apply.

## Host and ARM64 QEMU qualification

The new BOOT-only AP is
`052b40a61e85da1b1c78986267450fe0811d7c97ddb0dbc70fcafbd2c9012617`.
The kernel Image, DTB and write-denying UFS composite retain their digests.
Independent packaging reproduced the identical AP, and reopening the archive
verified the handset initramfs and its separate credentials. The QEMU model
uses the real protocol and a read-only virtio block device. It does not
reproduce Samsung UFS link initialization.

| QEMU check | Observed result |
| --- | --- |
| Normal protected disk | Four signed stages preceded the payload. Both reads of 249,013 allocated blocks matched. Reopening the signed copy, read-only e2fsck and Debian SysVinit boot with zero writes passed. |
| 130 s module delay | The host received the module result 129.998 s after the start record (guest interval 130.037 s), then the ready partition, the full two-pass backup and the sole return request. The saved signature and read-only e2fsck passed. |
| Bad module content | The actual guest finit_module syscall failed with ENOEXEC (8). The signed module result was preserved and no partition stage or staging file appeared. |
| Wrong-size disk | Module loading succeeded. The partition geometry check reported ENODEV (19), and no backup file was created. |
| Host preparation budget exhausted | With a test-only 2 s host window on a delayed virtio model, the first two stages survived, no payload was accepted and the guest requested return once. |

An ARM64 isolated parser fixture also exercised the handset-specific result
projection with the expected report tag, a worker timeout at step 5 and a
foreign tag. These are parser fixtures. Actual FYG8 worker values require a
handset run. Earlier NCM test harnesses deliberately disconnected immediately
after readiness or at an accelerated host deadline; their 35/50 s teardown
waits did not prove guest return. Another NCM test timed out before TLS.
The independent shortened-window virtio case above exercised a clean return.
The physical fallback and original Android return are separate observations.

Private captures, test commands and per-stage signatures are under
`workspace/private/outputs/s22plus-backup-ufs-ready-h0-20261205-1/`.
[Single-operation policy](../operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md#ufs-preparation-successor)
