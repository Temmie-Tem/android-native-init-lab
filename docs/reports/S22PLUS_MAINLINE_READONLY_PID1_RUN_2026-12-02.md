# S22+ attended read-only installed-root trial

At 03:07 KST the original FYG8 Android boot completed on the S22+. The
original owner closed `ANDROID_CLOSED_HEALTHY` and recorded the experiment
as `NO_PROOF`. There was one transfer of the candidate and one transfer of
the original Android AP. Fresh health verified the new Android boot ID,
rooted operation and the original boot, dtbo, recovery and vendor_boot
digests. No manual intervention was needed.

| Measured event | Time from grant |
| --- | ---: |
| Candidate transfer completed | 16.35 s |
| Both authenticated reports received and Download control completed | 104.67 s |
| Original Android transfer completed | 112.31 s |
| Fresh original Android health completed | 166.12 s |

## What the phone proved

The first report matched the V22 UFS census. All 9,007 reference rows were
inspected, with zero missing and zero critical mismatches. The three changed
rows and 69 unlisted names were consistent with the qualifying census.
The private kernel mount, its release check and first-block reread succeeded.
The second signed report, at guest BOOTTIME 64.589 s, carried errno 16
(`EBUSY`) and zero installed-root proof fields. It gives no positive evidence
of an installed PID 1. The old RAM observer rejoined both records to the
original challenges. The host sent the combined-digest return command, verified
its ACK and restored the original AP through Download. The 555-second fallback
was unnecessary.

## Why the VM could pass

The read-only kernel path proves that its private filesystem mount released
by acquiring an exclusive claim on the block device. It rereads the first
block through that claim, then uses `fput(claim)` in a kernel thread. On
the selected kernel the final file release in this context can be deferred.
A successful release *check* establishes that the previous mount yielded
the partition. It does not establish that the checker's own claim has
already been relinquished when userspace tries to mount it.

The earlier successful VM used a modeled device-number receipt that omitted
this exclusive claim. Four follow-up ARM64 guests used the same floor kernel
and a read-only virtio ext4 disk. Each guest mounted and unmounted the disk,
then had a kernel thread open an exclusive read claim using the same block
API. Two also attempted an immediate second exclusive read claim with a
different holder before returning to userspace.

| Kernel-thread release | Immediate second claim | Next userspace mount |
| --- | --- | --- |
| `fput` | `-EBUSY` | Busy |
| `bdev_fput` | Succeeded | Succeeded |
| `fput` | Omitted | Succeeded |
| `bdev_fput` | Omitted | Succeeded |

These observations reproduce the pending-claim condition and its timing
dependence on the modeled disk. The handset record contains one errno for
the handoff, without a syscall identifier. It cannot establish the exact
failing call. A prospective correction is to yield the checked block claim
explicitly before publishing its device number, and distinguish mount and
receipt errors in the subsequent report. The one-shot AP and its grant have
been consumed.

The authenticated return was rederived from the private raw captures.
The exact task begins `39114cc1` and the closure receipt begins
`ff65aff61add`. Private run evidence and the four VM logs are under
`workspace/private/outputs/s22plus-ro-pid1-h0-20261202-1/`.
See the [candidate qualification](S22PLUS_MAINLINE_READONLY_PID1_HANDOFF_H0_2026-12-02.md)
and [execution profile](../operations/S22PLUS_MAINLINE_RO_PID1_V1.md).
