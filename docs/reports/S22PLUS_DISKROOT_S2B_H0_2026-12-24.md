# S22+ FYG8 · why S2 refused and what S2b changes

24 December 2026 KST · SM-S906N / g0q · host investigation and preparation
on `ca793d1a10`. No device contact, transfer, runner, grant or policy
change. The [original pair](S22PLUS_DISKROOT_S2_H0_2026-12-24.md) stays
intact for evidence. Retire the original writer from consideration.

## Diagnosis

**Confirmed implementation defect.** The two read-only controls in Linux
7.2.11 are independent. The original phone composite executed
`set_disk_ro(disk,true)` twice, in `g0q_handover.c` before GPT reads and
in `g0q_native_mount.h` after the superblock. That sets GD_READ_ONLY.
The worker's BLKROSET(0) on the whole device clears only the BD_READ_ONLY
flag on part0. The original PCI fixture had used BLKROSET(1) alone, so
its inverse worked. The original VM missed a real board precondition.

In the retained kernel, `block/genhd.c:1580` sets the driver bit.
`block/ioctl.c:530–549,681–682` covers the setter and effective getter.
`include/linux/blkdev.h:827–836` computes partition RO as the OR of
partition BD, part0 BD and disk GD. The phone's SD driver has no
set_read_only method to clear GD via that ioctl. The initial device
reported write protect off. Entry 41 attributes are zero. No rescan,
device replacement or other actor that would clear GD is part of this
job. The second setter ran before the successful handoff. Both layers
are checked against the actual board and PCI sources.

**First inevitable failure if begin and drain succeed.** In the
[L2 worker](../../workspace/public/src/platform/base_v2/l2/mount.inc)
`l2_pass(...,rw=1)` calls `l2_device(part,...,ro=0)` before mount.
BLKROGET still returns **1**. The equality `readonly == ro` fails.
That pass returns EIO. The obligatory END closes admission but cannot
report success without data blocks and at least two flushes. Its failure
makes `l2_run` return **EUCLEAN (117)** by short circuit. This is a
cleanup result. It does not establish a failed ext4 consistency check.

**What the phone actually recorded.** I verified the original task,
delivery, station boot and MAC with
[read_pair.py](../../workspace/public/src/platform/base_v2/diskroot/read_pair.py)
in `--v2` mode on the operator's 02:44:08 run. Epoch 61,415 ms,
start 106,415, end 106,416, writer 1, phase 4, errno 117. The pre-map
matches the S1 seed. No post-map. Two RO mount/unmount pairs at about
91.566–91.604 s. No RW mount in the retained log.

* Phase 4 establishes that handover, early fingerprints, both RO
  releases, exclusive reopens, clean checks and the timing wait passed.
  Neither `g0q_super_ok` in the cold build nor a failed initial journal
  check can produce this path. The old writer used a pinned first block.
  The RAM validator checked CRC32C, UUID, 50,189,568 blocks, 4 KiB
  block size, 256-byte inodes, state 1, feature masks 0x2c / 0x2c2 /
  0x46b, internal journal inode 8, no external journal, defaults 0x0c,
  empty stored options, journal mapping and clean JBD2 start. These
  values follow from checks passed on the actual media. The signed
  record contains commitments, not the raw filesystem.
* A retained open descriptor differs from a busy exclusive holder.
  `l2_device` checks type, device number, logical sector size, capacity
  and effective RO. The prior exclusive opens succeeded. No holder
  count or cached-page count was captured. The worker uses O_DIRECT
  for media checks and ro,noload for the two mounts. Pages cached by a
  RO mount cannot change the effective RO flag.
* WCE and DPO/FUA were advertised. The SD driver uses WCE and DPOFUA
  for flush and FUA features. Queue policy could still disable WCE.
  The 4,096-byte minimum and 524,288-byte optimum are I/O hints.
  The latter is 128 blocks and imposes no 512 KiB alignment requirement
  on individual writes. The real 4,096-byte logical size already passed.
  Normal transfers here select WRITE(10/16). Special protection, stream
  or group bits, unusual transfer flags, inconsistent completions and
  retries remain refused. No evidence warrants opening another opcode.

## Data and approval boundary

**No nonce or filesystem data write through this path.** Without a
successful begin and drain no data write is admitted. With them the
unchanged GD bit prevents the RW pass before mount or creation. The
unchanged source path, two RO mounts, and the hardware-independent
reproduction support this conclusion under the original single-controller
assumptions. There is no independent phone doorbell trace.

**Zero flushes cannot be asserted.** The old worker filled its counters
only on the final success path. The zeros on phase 4 were unsampled.
The millisecond interval alone cannot distinguish an earlier failed
begin, drain or ioctl from the deterministic GD failure. The actual
first failing phone syscall is therefore unobservable in v2. A
whole-device fsync precedes the RO transition. Local `block/fops.c:595`
calls `blkdev_issue_flush`, `block/blk-flush.c:470` submits a zero-sector
preflush and `block/blk-core.c:566` expressly permits it on RO. One
LU0 flush is plausible and can persist older cached data. Neither the
signed record nor the station counts prove that it reached the phone.

**Byte identity with S1 remains unproved.** The S1 map, three file
hashes, pinned directory inode, nonce absence and clean journal were
checked before admission. There is no post-state measurement and no
whole-partition hash at either end. A later RO census can measure those
specific properties again. It cannot reconstruct missing command history.

**The original sentence still describes the new write scope and
bounds.** Its no-retry condition and the possible flush preclude treating
the prior approval as unspent. Do not repeat the old departure. Preserve
the current owner through restored original BOOT and fresh healthy Android
closure. S1's retained result is now ANDROID_CLOSED_HEALTHY. S2 had no
terminal result at this check. The separate approval and attendance
requirements in [Lean](../operations/S22PLUS_LEAN_CONTRACT.md) still
apply. No new authority comes from this report.

## Corrected pair

The [writer renderer](../../workspace/public/src/platform/base_v2/diskroot/pair_driver.py)
removes both synthetic GD setters. The board and PCI adapter now call
the same [hold helper](../../workspace/public/src/platform/base_v2/diskroot/owner.inc).
It refuses any prior disk RO or duplicate hold and sets only part0 BD.
It never clears GD. Before begin and at drain the kernel requires its
own disk, part0 hold, no GD or partition RO and usable WCE/FUA. At each
data doorbell it also rejects effective RO. The [existing limits](../../workspace/public/src/platform/base_v2/diskroot/window.inc)
on the owner, LU, GPT, partition object, direction, absolute interval,
deadline, counts and error handling remain. No test control is compiled
into the board. The cold module remains the deny-write build.

The [worker](../../workspace/public/src/platform/base_v2/diskroot/pair_worker.inc)
checks effective RO on both devices before begin, after unlocking and
after restoring the hold. The new 256-byte signed record retains the
first failing check and errno through cleanup and samples counters on
error returns. The sample mask distinguishes missing measurements.
An abrupt hang or reset can still yield no receipt.

* The reader names worker checks 1–36, [L2 checks](../../workspace/public/src/platform/base_v2/diskroot/pair_diag.py)
  40–69 and kernel checks 101–137 where assigned. In particular 22 is
  begin, 23 initial fsync, 24 drain, 26 unlock, 27 RW readback,
  30 END, 48 expected writable partition, 49–51 clean checks,
  59 exclusive claim, 103 GD, 104 partition BD and 106–107 WCE/FUA.
  The dictionary includes all emitted numbers. Some compound checks
  identify the failing operation rather than each internal predicate.
* Success requires phase 7, release and verification, no failures, and
  the final verification pass. Writer sample mask 3 and effective RO
  readings 7/4/7 mean valid both-RO, both-RW, both-RO. Cold mask 1
  has no writer interface. Do not join a failed observation. Use the
  reader on the writer directory and then on the two distinct run
  directories in order, preserving `workspace/private/diskroot3/pair.json`
  and the original local deliveries. A refusal exits nonzero.

## Delivery and reproduction

Private directories under `workspace/private/outputs/`. Keep each
directory together. Both use BV2-ARMED-FINISH-30M, service 1,800 s,
return allowance 3,400 s, new credentials and one new shared 64-byte
challenge. The first certificate expiry is 2027-01-23 02:56:33 KST.

| Artifact | diskroot-s2b | diskroot-coldb |
|---|---|---|
| AP.tar.md5 | `68eda27feebfd36545459aff4e6ec3f8829795343b805c9c2467d4976a1d52b2` | `85cc9bcf345360efc660bd4714349f243a72b2f7575bbb38946dd8879f39ccc6` |
| boot.img | `b355f44173cdd74e1f7d258615bf5b6494f1ab149989c1152ddcf22a56831cae` | `880af73687e8e603d7aef803a7fda82c5318334b4c44f39c77f065531419dbd2` |
| delivery.json | `cf2e76d76ba4a3af26d5f80326008cdc7888ab47a1f7e0619b45c32da976c54c` | `90d34d154ca553dac3d3bf710db2ba5ce80c4879f5f72b57a52d1fba990a45b2` |
| init | `ba7763a2646867f3aae2f75beb3364340c0fbcc5b4d36181a15f5f59e3910ca5` | `a1c139a07519d26011e59c2c827af2c643e6d2800bdc6d58528864c602c0325b` |
| UFS module | `79bad2718a2a0726d3f623b2bfd82683882e2361f85bcaa24fb8903f61ebec93` | `57892116c48f029d8998de9a8a695707c589887deb1c4e04daa8c0d7f7e78b62` |

**Proposed fresh approval for this pair only, after healthy closure**

> Outside the lean runner, I approve one new attended S2b attempt on my FYG8 S22+ to create and sync only the 64-byte /var/lib/.s22-l2-nonce on verified LU0 entry 41 native_data (191.458 GiB), including required ext4 metadata, journal writes and LU0 cache flushes, within 60 seconds, 16,384 written blocks and 16,384 flushes, followed on success by one separate read-only cold verification and original BOOT restoration after each boot, with no retry or cleanup write.

**Host results.** Evidence is under `workspace/private/diskroot3/`.
All QEMU runs used the assigned vm7 lock. The same simulated permission
and PCI limitations as the original study apply. No test depended on a
live phone or live network.

* [ro_regression.py](../../workspace/public/src/platform/base_v2/diskroot/ro_regression.py)
  uses retained v2 PCI and worker sources. At begin it substitutes the
  physical GD hold for the original simulated BD hold while retaining RO.
  The original VM binary reproduced a zero-filled failure record with
  one SYNCHRONIZE CACHE(10) in the trace. The kernel console did not
  carry the diagnostic print, so a second build reported the actual
  BLKROGET result in the worker. Expected 0, observed 1. Signed v2
  phase 4 / 117, exactly one LU0 flush, zero WRITE commands, no backend
  data writes and both images unchanged. See regression2.log for the
  first harness assertion and regression3.log for the completed test.
* [pair_vm.py](../../workspace/public/src/platform/base_v2/diskroot/pair_vm.py)
  with `real` ran the paired worker and guarded ufshcd over virtual UFS.
  At +45,002 ms, 13 WRITE commands, 22 blocks, ten flushes and 116 ms
  to end. Separate cold boot recorded no writes or flushes. The
  [receipt checks](../../workspace/public/src/platform/base_v2/diskroot/check_pair.py)
  accepted the joined pair and rejected 36 variants including validly
  authenticated contradictory diagnostics. The prior v2 phone receipt
  verifies as a failure with unavailable counters. The v3 reader rejects
  it as the wrong delivery.
* `profile` repeated the transaction with transfer hints supplied at
  the SD driver's VPD consumption point in a VM-only build. BLKIOMIN
  and BLKIOOPT returned 4,096 and 524,288 on the partition. Same
  write/flush totals and successful cold verification. No such
  substitution is present in either AP.
* `guard` refused pre-existing GD and BD at 101 and a later GD at
  103 with zero commands admitted by the window. `withdrawn` stopped
  before begin. `drain-stop` stopped after the real initial flush and
  reported reason 25, **one flush and zero blocks** in agreement with
  the independent controller trace. `fast` also rejected replay,
  pre-write cold state, wrong nonce, wrong disk, shifted or smaller
  partition, partition ID change, damaged backup GPT and dirty ext4.
* Rebuilt the standalone PCI and fault modules and reran all 24
  [earlier VM cases](../../workspace/public/src/platform/base_v2/diskroot/virtual.py)
  including remap, direction, extent, firmware, discard and timeout.
  Both C policy suites, 78 UFS tests, Python compilation and AArch64
  file checks passed. An initial guest build found a meter symbol name
  collision. Renaming the new snapshot helper resolved it.
* Each final AP passed 20 loader placements, 1,051 copy cases, three
  QEMU entries, duplicate packaging equality, single BOOT inspection
  and lean offline station replay. Both have matching S1 media pins,
  distinct station identities and no reuse of the old nonce. Import
  path relocation passed. Changed AP and swapped roles failed.
* Independent review confirmed the v2 blocker and **PASS_GO** for
  the correction. The writer now uses only its own part0 hold. Cold
  retains the deny-write module. The reviewer independently unpacked
  both final archives, matched the reviewed modules, init, keys and
  nonce, checked the old refusal and the v3 receipt cases and found
  no blocking issue. This is a host capability verdict.

## Useful later

* [Upstream BLKROSET, c875a6c3](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/c875a6c3246713a018d8b7b143deb3ebaeecaf1c/block/ioctl.c)
  and [whole-device propagation discussion, December 2020](https://merlin.infradead.org/pipermail/linux-nvme/2020-December/021447.html).
  Checked 2026-12-24 against local 7.2.11. Keep driver protection,
  whole-device software policy and individual partition policy distinct.

## Traps seen elsewhere

* [Read-only flush discussion, September 2018](https://lkml.indiana.edu/hypermail/linux/kernel/1809.2/01608.html)
  and [upstream block submission](https://github.com/torvalds/linux/blob/master/block/blk-core.c)
  checked 2026-12-24 against local `bio_check_ro` and the VM trace.
  Read-only media can still receive cache management. A successful
  health report cannot recover unsampled storage counters.
