# S22+ mountless RAM backup candidate

**Design selected December 4. Physical enrollment pending.** The operator selected
design of a dedicated read-only boot candidate after review of the
[unchanged-Android proposal](S22PLUS_NATIVE_DATA_READONLY_BACKUP_PROPOSAL_2026-12-04.md).
Its future grant would cover departure from Android, a single new BOOT image,
one backup of native_data and return via the exact original Android BOOT image.
Writing a service file on Debian and restoring a backup to the phone are separate operations.

## Decision on the original Android profile

The FYG8 ordinary-Android baseline reader checks the exact UFS topology,
partition name, geometry and device number around one 4,096-byte read. Its scope
does not cover exporting filesystem contents. The host inspected the shipped
FYG8 system image. Its system bin directory contains toybox, flock, blockdev
and e2fsck. The retained kernel in fs/block_dev.c checks bd_holder in
bd_may_claim and calls the claim path for FMODE_EXCL. Ordinary opens can coexist;
blkdev_write_iter separately checks the device's read-only state. No qualified
stock reader or target-wide write exclusion was established for two backup
passes. Leave that physical path unregistered.
[Android baseline source](../../workspace/public/src/scripts/revalidation/s22plus_debian_reboot_baseline_v1.py)

## Device and transport

- Reuse the fixed target and original-A recovery checks. Before any physical
  enrollment, qualify a new RAM-only boot AP with a pinned kernel, DTB, modules,
  initramfs, trusted USB peer and immutable original A. The existing mountless
  profile describes the fixed entry-41 ancestry and partition-only read-only
  protection. Its digest-only historical decoder and small capture limit cannot
  serve this new transfer. [Mountless profile](../operations/S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md)
- Boot a minimal RAM PID 1. Exclude Android, installed Debian, automounters,
  block writers and persistent logs. Select a read-only UFS discovery path;
  enforce media-write denial at the controller for the whole LU from discovery
  through return. Verify that the compiled code cannot open a native-write
  window. Only the fixed GPT identity reads may touch the parent LU. Prove that
  no other holder or write-capable control path exists. Verify partition RO,
  unmounted state, no mounts or holders, original geometry, GPT entry 41,
  filesystem UUID and clean ext4 before reading through one retained RO fd.
  Do not replay the journal, fsck the physical partition or mount it.
- Drop groups, capabilities and UID before the file-content reader runs. Limit
  its syscalls and inherited descriptors. Validate every group descriptor and
  used bitmap checksum; derive bounded extents, including reserved blocks of
  uninitialized groups. Enforce the data and metadata budgets *before* I/O.
  Emit offsets and bytes for allocated ranges only. Preserve allocated zeros
  at their logical positions. Rebuild the map in a second context and compare
  the complete second pass, on the same boot and same retained descriptor.
- Carry the data over one USB-only authenticated, encrypted connection. A
  suitable design is a fixed SSH subsystem with pinned host and client keys
  in RAM, no shell, forwarding, Wi-Fi, arbitrary path or storage command.
  Bind the request and end record to a fresh session challenge, boot, candidate,
  target, layout, geometry, byte counts, both digests and the final write-denial
  counters. The receiver cannot treat EOF as successful completion or log
  raw package data, credentials or private keys.

## Owner, deadlines and return

Use a separate one-operation attended owner: fresh original Android health,
empty pre-departure Download census, exact candidate transfer once, native
same-boot observation and one capture intent. Reserve the original-A transfer
and final rooted health time before departure. On signed completion or a
source/receiver failure, stop new reads and return to Download. The RAM timer
must be armed before intake, survive disconnect and expire early enough for
a new Download generation and original-A rollback. If automatic arrival fails,
use only the original owner's attended recovery within its applicable bounds.
Never restart a pass on an uncertain owner. The consumed Wi-Fi parent and its
guest/host time limits do not enroll this candidate.

Budget proposal for qualification: at most 8 GiB of allocated bytes in either
pass, 16 GiB total plus 64 MiB for allocation discovery and verification.
The earlier 45-minute proposal gives a throughput planning floor of 6.1 MiB/s
for the two maximum-sized passes alone. Measure sustained authenticated USB
throughput and storage read time, allow for setup and stalls, then select and
qualify actual absolute guest/host cutoffs including recovery. VM transfer time
is insufficient to set a physical deadline.

Receive into an exclusive private staging directory with enough reserved space
for the sparse image and verification. Treat offsets, lengths, fragmentation
and free space as bounded inputs. Check same-pass order, independently compare
the second stream against the reconstructed bytes, fsync, reopen, and verify
the destination. Bind it to the authenticated current handset evidence, not
the historical VM digest. Run read-only fsck and a network-isolated boot on a
read-only restored copy using the appropriate independently verified baseline.
Publish the backup atomically after the data proof; record original Android
return independently. Partial files never qualify as recovery copies.

## ARM64 verification and enrollment boundary

The new [reader core](../../workspace/public/src/mainline/s22plus_native_data_backup_h0/reader.c)
ran without root privileges on an inherited fd in a RAM-only ARM64 QEMU boot.
The model launcher attaches exactly one write-protected virtio disk; the
emulator enforces write exclusion independently of O_EXCL. The host used a
private virtio serial socket and a previously recorded model range digest.

Each pass has a fresh, read-only libext2fs I/O channel. It checks the remaining
32 MiB metadata allowance before pread and restricts locations to the primary
superblock, the fixed primary descriptor table, and verified block-bitmap
locations. The payload limit is checked against the complete allocation map
before its first payload frame. Two passes of 119 ranges matched all 507,062 allocated 4 KiB blocks
(2,076,925,952 bytes per pass). The resulting sparse image passed e2fsck -fn
and booted the installed Debian SysVinit read-only through clean unmount.
Three separate guests refused a dirty filesystem with valid superblock checksum,
a corrupt group descriptor, and a corrupt used bitmap before a payload frame.
The first host run caught an extent encoding difference at group boundaries;
the producer and consumer now preserve those boundaries and the original
independent digest. An independent ARM64 channel test exercised the metadata allowlist and an exhausted budget before pread. Protocol tests also cover pass substitution, altered bytes,
short frames, extent bounds, overwrite refusal and budget overflow.
[Receiver tests](../../tests/test_s22plus_native_data_backup_h0.py)

These checks qualify the model data path. The model launcher is virtio-only;
its stream framing has no handset authentication. An actual AP, controller gate, target binding,
whole-session accounting including discovery outside the ext4 reader, authenticated transport, deadline/recovery model,
and separate common/target adoption and executor review are still required.
Physical tests must cover interrupted capture, loss of control, missing ACK,
and the normal original-A return. No new physical handler, grant, or source
selector was activated. Private evidence is in
`workspace/private/outputs/s22plus-native-data-backup-reader-h0-20261204-1/`.

Proposed scope wording for a future attended grant: S22+ FYG8에서 검증된
RAM 백업 후보를 BOOT에 한 번 전송하고 native_data의 할당 블록을 읽기 전용으로
두 번 대조하여 호스트에 백업 1개를 만든 뒤, 원본 Android BOOT를 한 번
복원하고 새 부팅의 상태를 확인합니다. The executor can issue the hash-bound
statement only after the candidate and review records exist.
