# FYG8 base v2 L2 storage · 23 December 2026

**H0 only, disabled.** The phone has already mounted and written the installed
Debian filesystem. The smallest missing base v2 proof is one clean, bounded
nonce transaction through a fully mediated FYG8 UFS stack, then independent
read-only readback on a second boot. Neither a new partition nor a format is
needed. General writable Debian and resident boot remain separate work.

## Measured on the handset in earlier runs

* [ML056](S22PLUS_MAINLINE_ML056_UFS_BOOT_FLOOR_RUN_2026-11-27.md) proved
  V13 link startup at the 60 s floor. [ML060–061](S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md)
  used V17. One 4 KiB FUA write to LU0 LBA 62,305,152 survived stock Android
  and fresh mainline readback. [ML062–065](S22PLUS_MAINLINE_ML062_ML065_UFS_STABILITY_PASS_2026-11-28.md)
  found the pattern on four more boots. That gap block is outside L2.
* [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md)
  proved upstream HS-G4 ×2 block reads. [ML067–068](S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md)
  read six matching Debian files twice with ext4 `ro,noload`. RECOVER stayed
  set. [ML069](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md)
  under its own scope replayed that journal, wrote and synced marker 1,
  released cleanly and read it back. Its gate counted 44 writes / 87 blocks.
  L2 does not inherit replay permission.
* [M4](../../GOAL.md#service-persistence-trials) retained a service file across
  physical boots. [Package and service results](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-cold-readback-of-the-installed-service)
  include installed lighttpd and later [PID 1, HTTP and SSH on both sides of a reboot](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-local-startup-and-lan-reconnection).
  Those two service boots were read-only. The installation boot lacked a
  signed release. Android health alone cannot establish clean ext4.

## Disabled implementation

[RAM mount helper](../../workspace/public/src/platform/base_v2/l2/mount.inc)
has no caller in any handset build. Mode zero returns before media access.
Only the [VM PID 1](../../workspace/public/src/platform/base_v2/l2/vm.c) supplies
the controller hooks. Use a private RAM namespace and immutable plan. The
trusted controller supplies held direct-read fds and device numbers. It must
independently identify LU0. No scanning by label or trial mounting.

* Match 62,305,280 logical blocks of 4,096 bytes, kernel parent, partition
  number, sector geometry and exact private P398 primary six and backup nine
  blocks. The fixture validates both header and array CRCs against pinned
  copies. Byte equality binds both disk and partition GUIDs, all entries and
  padding. Entry **41** must be UTF-16LE **native_data**, LBAs
  **[12,115,456, 62,305,024)**, 50,189,568 blocks or 205,576,470,528 bytes.
  Switch from fixed discovery reads to partition reads only after matching.
* Keep ext4 to preserve the existing root, its journal and the tested restore.
  Reuse the [original superblock checks](../../workspace/public/src/native-init/s22plus_native_ext4_core_v1.h)
  including UUID, block count, CRC32C, feature masks `2c/2c2/46b`, clean
  state and internal journal inode 8. Also match the admitted first block,
  stored options and the clean JBD2 header at the independently pinned journal
  block. Reject RECOVER, orphan, errors, mismatches and uncertainty. No boot
  fsck, replay, automatic repair or format. Diagnose offline with `e2fsck -fn`
  on an unmounted copy. Any repair needs a separate plan.
* Mount the held partition via its fd and verify the resulting device and
  flags. Both passes use `nodev,nosuid,noexec,noatime,nodiscard,noinit_itable,errors=remount-ro`.
  Always inspect with `ro,noload` first. Missing write support leaves only
  that inspection and returns EROFS. Refusal after a write never retries or
  exposes a dirty volume. Release, exclusively reopen and recheck before RW.
* One writer may create only `/var/lib/.s22-l2-nonce` under the pinned
  root-owned directory. Use exclusive creation, no symlink traversal, one link,
  mode 0600, exactly 64 bytes. Use `data=ordered,barrier=1`, file and directory
  fsync, syncfs, ordinary unmount, exclusive reopen and final block fsync.
  Keep admission open through release, then close under the submission lock,
  require no outstanding or failed requests, restore RO and check clean media.
  Only a clean release permits a normal reset. Never lazy-detach or replay.
* [Data predicate](../../workspace/public/src/platform/base_v2/l2/gate.h)
  reuses the unchanged ML069 range guard for reads and writes. Require LU0,
  exact READ/WRITE(10/16), direction, positive count, exact bytes and full
  containment. Only bounded no-data SYNCHRONIZE CACHE(10/16) is additional.
  One window, at most 60 s and 16,384 written blocks including metadata and
  journal. [Virtio adapter](../../workspace/public/src/platform/base_v2/l2/virtio.inc)
  models this at the shared single/batch submission point. Its PID 1 controls,
  synthetic CDBs and reset injection are VM-only.

## Measured in the VM

The [test harness](../../workspace/public/src/platform/base_v2/l2/storage_vm.py)
uses the resident command and archive helpers, retained QEMU 10.2.1, the base
v2 L1 ARM64 Image `feb2fb3f…`, one CPU, 512 MiB and a private 4 KiB virtio
disk with the actual GPT layout, 40 decoys and synthetic ext4 contents.
No Debian services or handset data were needed for the nonce.

| Cases | Boots | Observation |
| --- | ---: | --- |
| [Command checks](../../workspace/public/src/platform/base_v2/l2/check_gate.c), off, RO, missing writer | 4 | All 256 opcodes at both lengths, malformed transfers, overflow, mixed directions, cap, loss of owner, expiry and close orderings. No disk change. |
| Wrong device, partition GUID, disk GUID, name, moved, smaller, modified decoy, bad backup CRC | 8 | All refused before data access. Both GPT CRCs recalculated for identity mutations. |
| Superblock CRC, journal start, UUID, torn superblock | 4 | EUCLEAN, zero writes. Torn case spliced 512 bytes from the new superblock into the old one. |
| Full and normal | 2 | Zero free blocks produced ENOSPC with 17 blocks and 13 flushes. Success used 20 blocks and 14 flushes. Both unmounted cleanly. |
| Stale pin, existing name, incorrect contents, symlink, hardlink | 5 | All refused with no writes. |
| Readback | 4 | Exact nonce four times, three ordinary PSCI resets after release. Each next process booted a byte-identical copy of the previous disk. |
| Cuts and cold checks | 52 | 26 tagged abrupt resets before queue submissions, 13 writes and 13 flushes. No shutdown path. First cut preceded any write. Cuts 2–25 left RECOVER set. Cut 26 cleared it but failed the old pin. All 26 cold checks were write-free. |

**79 boots passed.** The host compared both outside intervals after every
boot, covering **49,625,956,352 bytes** per disk. Both directions of
SEEK_DATA/SEEK_HOLE comparison cover the union of allocated bytes. Shared
holes read as zero. It checked file size and compared the entire disk for
read-only and pre-write refusals. **Zero outside bytes differed.** Separate
one-byte changes at the preceding decoy's end, in a sparse region and at the
first byte after the target all failed comparison. Reverting them passed.
This measures final logical bytes. It cannot observe physical flash remapping,
a write later reversed, or loss of controller power. Queue counters are a
separate check. A guest reset preserves host cache. No claim of crash recovery
or durability on actual UFS follows.

Private results in `workspace/private/l2/run-50y1iiwx/` (76) and
`extra-1n67pj_c/` (policy and two alias cases, byte-identical mount init and
module). Six offline `e2fsck -fn` checks passed on the clean and full inputs,
both released filesystems and two alias fixtures. Host policy fixture passed.
45 existing UFS policy, native mount and native write tests passed. ARM64
cross-compilation, `file`, Python byte-compilation and diff checks passed.
[Past failures](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md) ABI,
IO, SEMANTIC, PERSIST and RETURN checked on virt. Physical queue, timing,
reset and recovery remain unconfirmed. No runner, wire or delivery change.

To repeat, run `python3 -B workspace/public/src/platform/base_v2/l2/storage_vm.py`
in this worktree. It locks each VM separately. Private inputs under
`workspace/private/l2/` are copies of P398's two `*-proposed.bin` files,
the integrated L1 `Image` and prepared `kbuild/` headers, scripts, config and
Module.symvers, the corresponding kernel `src/` makefiles, arm64, headers and
scripts, and its original `mod/virtio_blk.c`. QEMU is copied under the
resident harness's usual `workspace/private/tools/` location.

## Inferred next steps and operator decisions

1. **Preserve the existing split.** [P398](S22PLUS_ANDROID32_LIVE_2026-09-16.md)
   already left Android 32 GiB of userdata and Debian 191.458 GiB.
   L2 costs Android **zero additional capacity or intended file loss**.
   No shared mount, GPT edit, resize, data migration, reset of userdata,
   gap write or RECOVERY change. BOOT delivery and original-A return are
   separate effects. The nonce may change Debian metadata before file creation.
2. **Refresh recovery first.** The [December 5 signed file copy](S22PLUS_DEBIAN_FILE_BACKUP_2026-12-05.md#verified-handset-copy)
   restored 9,081 entries from 206,018,560 bytes in QEMU and booted. It
   predates later service/package changes. Under separate read-only scope,
   exclude writers, export the current root off-device, verify its signed
   digest, restore to disposable ext4, compare content and metadata, re-export,
   check offline and boot. Preserve both copies. For exact sector rollback
   obtain and test a full entry-41 image separately. File export cannot
   reconstruct journal history. No handset data restore is qualified here.
3. **Qualify RO first.** L1 has `CONFIG_SCSI_UFSHCD` unset. Independently
   review the guarded FYG8 composite, exact LU/controller binding, journal
   mapping, current root and directory pins, one-shot owner, deadline and
   teardown. Demonstrate closed enumeration, fixed discovery, final command
   mediation including management and passthrough denial, no aliases, clean
   RO release and automatic original-A return with physical Download available.
   No existing UFS capability authorizes this.
4. **First persistent risk.** Only after the operator applies reviewed
   [L2](../operations/S22PLUS_BASE_V2_CAPABILITY.md#l2--one-dedicated-writable-filesystem)
   scope and a fresh attended operation, consume the single intent before
   opening RW. **The first media write during RW mount can already overwrite
   ext4 metadata irreversibly from the file backup's perspective.** Even
   ENOSPC consumes the attempt. The only L2 write extent is LU0 entry 41.
   Require counters, clean release, automatic original-A return and seven
   healthy Android captures. On uncertainty hold data offline, preserve
   evidence and use only the reserved recovery. Original A restores BOOT
   alone. Restore named files only from a verified copy under separate
   authority, then verify against that copy read-only. A damaged filesystem
   requires an independently reviewed recovery plan before any mutation.
5. **Prove persistence separately.** A new RO-only boot must match the
   authenticated post-release pin and exact nonce, report zero writes and
   close healthy again. Only then consider a larger Debian write plan.
   [L4](../operations/S22PLUS_BASE_V2_CAPABILITY.md#l4--resident-mainline-with-recovery-fallback)
   counters, slots, rescue, endurance and Android retirement stay inactive.
   The operator still chooses recovery fidelity and whether to adopt L2.
   No handset action, sealed image, registration or contract edit here.
