# FYG8 base v2 L2 storage · 23 December 2026

**H0 only. Handset writes disabled.** The phone has already mounted and written the installed
Debian filesystem. The smallest missing base v2 proof is one clean, bounded
nonce transaction through a fully mediated FYG8 UFS stack, then independent
read-only readback on a second boot. Neither a new partition nor a format is
needed. General writable Debian and resident boot remain separate work.

## Verified file backup candidate · BV2-L2-EXPORT-30M

**H0 only. No handset backup was taken in this work.** Use the
[export overlay and receiver](../../workspace/public/src/platform/base_v2/l2/export/)
with the retained early-ACM reader. No task, grant, live preflight,
dispatch, live contract change or update to the queued artifact.

**Queue warning, measured on virt.** The older RO VM omitted the early
station's `MS_NODEV` mount on `/run`. Repeating that reader with the actual
mount flags failed with ESTALE (116), seven reads and zero mutations.
The handset bootstrap puts its temporary block nodes on that mount.
Expect the old image to fail before inspection unless its runtime view
differs. Hold it for the operator to decide. The export image gives each
unshared, private probe a 64 KiB tmpfs for its two nodes, leaving the
station's mount untouched. The Debian data mount itself stays `nodev`.

### Handset behavior

* Keep the 1,800 s BV21 station, original signed observation, ACM,
  independent guardian, panel, thermal and return behavior. Same guarded
  UFS module and LU0 entry 41. No write window, flush, discard, fsck,
  journal replay, target executable or general file request. Start one
  helper before the watchdog fd exists. It waits for the permitted, armed
  service epoch and runs independently of the watchdog loop.
* Recheck both GPT copies, device identity, ext4 and JBD2, fixed files
  and read-only flags on the already loaded driver. The second mount has
  the same `ro,noload` options. The isolated December GNU tar capsule sees
  only its own root and a nonrecursive bind of the installed tree. Use
  numeric owners, permissions, hard and symbolic links, mtime, sparse
  files, ACLs, xattrs and SELinux PAX records. No runtime overlays, network
  in the archiver, filenames on ACM or staging data on UFS. Abort on
  diagnostics, unsupported types, dirty state, overflow or incomplete
  release. Seal the memory file, unmount normally, reopen exclusively and
  recheck the unchanged clean superblock before listening.
* Emit `export-status`, release and five counters on ACM. The signed
  manifest carries the boot UUID and post-release counts in order of
  admitted writes, SCSI allowed/denied and queries allowed/denied.
  Query refusals can be legitimate. Require zero writes, positive reads
  and zero SCSI refusals. The first probe's signed R1 field remains separate.
  These are release snapshots, not lifetime counts.
* TCP 47650 is limited to the two existing lab peers by the RAM firewall
  and interface-bound listeners. The sender runs as a separate non-root
  UID in a chroot. TLS 1.3 uses fresh per-image client and server identities
  with exact certificate pins. The server's Ed25519 key signs the exact
  JSON bytes. The manifest includes member metadata and logical content
  hashes, whole PAX SHA-256 including extended metadata, and 1 MiB chunk
  hashes. Bounds are 20,000 members, 384 MiB each for archive and total
  logical content, 8 MiB manifest, 180 s tar alarm, 12 connections,
  1,152 MiB archive traffic, 20 s per MiB and 1,200 s server lifetime.
  The parent stops work by epoch +1,450 s or earlier on stop/failure.
  No restart extends these limits.

### PC use in a later authorized run

Keep the entire delivery and backup private. This is a full installed
filesystem copy and can contain credentials. On this worktree the companion
is `workspace/public/src/platform/base_v2/l2/export/receive.py`. In a
separate process after the live station has published `finished.json`,
give it the private `delivery.json` and that run's `station/` directory.
The lean runner does not launch it. Preserve absolute private references
or re-pin them when copying into the runner's root. Use the same PC clock,
delivery and station proof. Never use a prior run as a live source.

The receiver checks the signed STA1 chain, authenticated datagram, clean
initial probe and exact manifest boot. It tries NCM first, then the
same-boot LAN source after transport loss. Auth or digest failure stops.
Re-running in that boot rehashes the private prefix, discards any incomplete
chunk and requests the verified offset for the identical signed snapshot.
No cross-boot continuation. Only full verification publishes `files.tar`
beside `manifest.signed` in `workspace/private/l2export/backup-<boot>/`.
The signed file is the JSON body followed by its 64-byte signature.
`--offline` skips the connection for an already received archive.

The receiver extracts only in an isolated ARM64 VM, from a read-only tar
drive into a fresh disposable 1 GiB ext4 disk. After ordinary unmount,
re-export from a read-only mount and compare every member including ACL
and xattr records. Require read-only e2fsck and a separate networkless
read-only boot with RAM inittab and test service. Match the inode of
`/proc/1/exe` to restored `/sbin/init`. A normal station result alone
does not establish backup success.

### Private delivery and measurements

The final private tree is
`workspace/private/outputs/s22plus-l2-export-30m/`. Use only its matching
`station-fields.json`, `delivery.json` including `member`, and key files.
BV21 duration is 1,800 s, with a 3,287 s return budget. The queued RO
delivery is separate.

| Final artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `AP.tar.md5` | 44,492,841 | `d6662b4152baa6fc59ade504c2da195b948b4a1e6c2c8770e67e0ec63be5e905` |
| sole `boot.img.lz4` | 44,482,939 | `610e941436b1d0eead31601fa5fe07239560cbf914221bc859044ae4fb2a858e` |
| `boot.img` | 100,663,296 | `484656e1e0ca17fc708940342c4c95b34f748fff33ca02ab4aa9592f554a95f8` |
| `delivery.json` | 2,996 | `a9df77821beb045f746e26e8203af60e81fe7039ddbf3d9c22579ee927d2cdda` |

**Measured H0.** Private inputs and logs are in
`workspace/private/l2export/`. Two deterministic packs agreed. The loader
passed 20 cases and three GDB entry tests. The copied live lean BOOT reader
and station accepted the result offline using retained LAN evidence.
Wrong BOOT, duration and ACM were rejected. No live preflight. ARM64 builds,
`file`, Python byte-compilation, 12 receiver cases and 45 UFS regressions
passed. All QEMU calls used the shared lock with a 3,600 s wait and
separate timeouts. The private packaging and delivery adapters are in
`tools/` alongside `board/`, `carrier/`, `lean/` and `vm/`.

* [December 5](S22PLUS_DEBIAN_FILE_BACKUP_2026-12-05.md#verified-handset-copy)
  measured 206,018,560 bytes (196.47 MiB), 9,081 members and 14.323 s from
  permit to authenticated completion over SSH, or 13.72 MiB/s effective.
  The calibration rate was 23,588,070 B/s. The copied tar rehashed to
  `f52a8053df3d8414b88bd7b72b852481b79b7cb4e61c2fbd5850810d4bbb7943`.
* The VM restored that archive onto the full-size sparse ext4 model,
  then opened the GPT disk with decoys, the reader's virtio submission
  guard, station-style `nodev` runtime and disposable identities. The
  packaged ARM64 TCP server ran on two guest loopback addresses. Only
  encrypted records traversed the virtio test relay. No host network.
  Earlier relay trials timed out between connections and closed the port
  before the final ACK. Explicit connection boundaries and keeping the
  port open until guest exit fixed both harness failures.
* In `vm/run4/` an untrusted client failed. A forced break left four
  verified MiB. The second route resumed at chunk 4. The two valid TLS
  attempts took 8.330 s together, excluding staging and the first refused
  client. The archive matched December byte-for-byte by SHA-256. The signed
  manifest was 1,246,188 bytes including the signature. Both inspections
  released, with 9,834 allowed model reads, zero mutation attempts and
  zero refused requests. A second disposable restore matched all 9,081
  members with zero differences, passed `e2fsck -fn` and booted Debian PID 1.
* Six more VM cases stopped without export or mutation. Moved entry and
  wrong disk returned ESTALE, ext4 RECOVER and pending JBD2 returned
  EUCLEAN, missing status returned ENOENT, and an unavailable archiver
  failed with EIO after a successful first observation and clean second
  release. These tests model block submission, not physical UFS.

**Inferred planning size and time.** For an unchanged installation allow
about 207.3 MB for archive plus signed manifest. At the old calibration
rate the archive alone would take 8.73 s. Use the measured 14.323 s as a
historical end-to-end reference. This image adds staging and signing before
transfer. Current tree size, USB and Wi-Fi timing, battery, thermal margin
and sustained service under load are unknown. Wi-Fi fallback needs the
initial BV21 route and continued service. It cannot replace station startup
or prevent a guardian stop. A healthy first run plus a verified PC restore
would establish one current, off-device, file-level recovery source and
zero admitted writes through release. It cannot prove handset restoration,
raw sector rollback, power-loss durability or a writable resident root.

### Smallest later write, plan only

After healthy closure, retain both backups. Verify the current signed
archive, restore comparison, VM boot and absence of the test path. Require
separate explicit operator approval outside the lean runner for **any**
UFS mutation. Qualify the actual write guard, exact current inode 8 map,
directory and filesystem pins, budget and flush path described below.
On LU0 GPT entry 41 `native_data` alone, exclusively create
`/var/lib/.s22-l2-nonce`, root-owned 0600, one link, with 64 fresh
privately retained random bytes. Fsync file and parent, sync, unmount,
flush, release and record the post-release identity and counters. The first
RW mount can change metadata irreversibly before creation. No replay on
error or uncertainty. Restore original BOOT and establish healthy closure.
On a distinct RO-only boot with the new pins, require a clean journal,
exact path, type, ownership, mode, length and all 64 bytes, zero writes,
release and healthy return. No cleanup write in either step.

If unsuccessful, keep the partition offline and preserve evidence.
Original BOOT alone cannot restore Debian. Under separate recovery authority
restore damaged files and metadata from the verified pre-test archive,
including removing only a proven new nonce if reverting. For filesystem
loss, first reconstruct and verify a fresh image off-device. Reprovisioning
entry 41 alone and extracting that archive would itself be destructive and
needs a separately qualified writer and new identity pins. Require offline
fsck, read-only re-export comparison and fresh RO verification before use.
Never restore over uncertain identity or damage to the GPT. The file copy
does not preserve free space, inode numbers, journal history or exact sectors.

## Earlier lean runner image · read-only inspection

**Prepared offline at that stage.** See the queue warning above. This image uses the lean
contract selected in the main checkout (revision 173). The earlier RW VM
experiment below stays disabled. The proposed handset step tests the reader
only. No live preflight, grant, task, registration, contact with a handset or
change to an existing operator session was made.

### Private delivery

Files are under `workspace/private/outputs/s22plus-l2-ro-30m/` in this worktree.
Keep the entire directory private. It contains the station credentials.

| File or AP member | Bytes | SHA-256 |
| --- | ---: | --- |
| `AP.tar.md5` | 41,031,721 | `b8a5eb4ff07b631539e208db87ad83d5cb9baf1395d782b7ea284e75b039da1d` |
| sole `boot.img.lz4` | 41,027,301 | `be87bcdd5ce81a2e49d321f19675c5ec28e0c96c3bbe13acfece7dbf148c3f55` |
| `boot.img` | 100,663,296 | `5f3ec91e45e912801a61d1db6282314eb8654feba58267befb437684b0e36ff5` |
| `delivery.json` | 2,271 | `1f65e180ab3538db76361e6fffb03f8bd15b5d77ead8737c8eb063edc15b2f10` |

[Delivery builder and reader check](../../workspace/public/src/platform/base_v2/l2/ro/delivery_ro.py)
includes the decompressed BOOT reference and compressed `member` reference.
`station-fields.json` supplies candidate fields only. BV21 study
`BV2-L2-RO-30M` requests 1,800 s and a 3,287 s return window. Absolute
private references belong to this tree. Moving to another runner root
requires local copies and re-pinning the destination paths, including
the station reference. An image-specific prior grant cannot be reused.

### What the image does

[Build](../../workspace/public/src/platform/base_v2/l2/ro/build_ro.py)
starts from the revision 170 early-ACM FSA board02 rendering, retained
7.2.11 kernel `ac4f605a…`, DTB, WLAN, transport, thermal controls, dark
panel and independent return owner. Only PID 1 changes in the original
archive. Add the guarded composite `14bfe485…`, private P398 GPT pair
and filesystem UUID. No writable L2 window, installer, journal tool or
installed executable enters this path.

* Rebuild the retained SMP station handover (source record `da6fd6ac…`)
  against the ACM kernel. The image has no built-in UFS host driver.
  The [extra policy](../../workspace/public/src/platform/base_v2/l2/ro/policy.h)
  intersects the original SCSI and device-management guards. Only discovery
  and bounded LU0 reads from the two GPT regions or entry 41 pass. Check
  direction, transfer length, CDB and composed UPIU. Refuse data-out,
  WRITE, UNMAP, FORMAT, MODE SELECT, cache sync, START STOP and unclassified
  commands. Recheck the reserved queue. NOP, standard descriptor/attribute/
  flag reads and volatile fDeviceInit are allowed. Persistent query changes
  are denied. The original counters count SCSI and management refusals
  separately. Probe attribute refusals are expected from ML066–069.
  The write-admission field is zero by construction in this read-only build.
* The [reader](../../workspace/public/src/platform/base_v2/l2/ro/observe.inc)
  runs after the authenticated early route, no earlier than boot +60 s.
  The module worker has 8 s. The parent waits at most 12 s, capped at boot
  +95 s, ahead of the normal +103 s service decision. The original independent
  guardian remains in RAM. A failed probe stops service startup.
* Require the bound UFS host's LU0, exact 4 KiB capacity, both GPT images
  including GUIDs and CRCs, and kernel partition 41, name and extents as
  below. Omit the old gap read. Bind the admitted Debian first block to
  the [30-minute read-only result](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-thirty-minute-service-and-battery-trial-on-pc-usb)
  (`7be029a3…`). Check RECOVER before rejecting a changed digest. Reject
  dirty ext4, pending or erroneous JBD2 and unsupported layouts with EUCLEAN.
  Inspect the current journal header through inode 8. This RO observation
  does not qualify a complete write-time extent map.
* Mount privately with `ro,noload,nodev,nosuid,noexec,noatime,nodiscard,noinit_itable,errors=remount-ro`.
  Hash only `/etc/os-release` (16 KiB, including the known Debian link
  to `/usr/lib/os-release`), `/var/lib/dpkg/status` (8 MiB) and
  `/usr/bin/dpkg` (4 MiB). Require root-owned single-link regular files,
  beneath the mount without crossing filesystems or following arbitrary
  symlinks. Record block and inode totals and free counts. Ordinary unmount,
  exclusive reopen and unchanged clean first block precede success.
  No personal paths, directory census, raw file contents or journal replay.

### Signed observation and interpretation

After the attempt the observer emits fixed `l2-*` counters and `BV2 L2`
hashes to the existing ACM printk path. In the existing 164-byte station
datagram, bytes [25,57) carry a 32-byte randomized observation. The first
16 bytes are big-endian `>2sBBIHHHH` with R1, errno, release, SCSI admitted,
writes admitted, SCSI refused, queries admitted and queries refused. The
remaining 16 are the prefix of SHA-256 over a fresh 32-byte salt and the
fixed result, including the filesystem counts and three file digests.
The existing packet MAC and ECDSA-signed terminal **s** event bind the
whole datagram to the authenticated boot. No new network endpoint or
host response. A missing counter read is unknown, never measured zero.

Use [read_ro.py](../../workspace/public/src/platform/base_v2/l2/ro/read_ro.py)
offline with the private delivery, station evidence directory and optional
ACM printk log. It checks the original signed chain and packet before
decoding and compares the ACM commitment if supplied. A missing signed
packet leaves the signed result unknown. Only the post-probe snapshot is
signed. It does not count later commands during the soak or shutdown.

### Measured H0 results

* [Ten ARM64 disk boots](../../workspace/public/src/platform/base_v2/l2/ro/vm_ro.py)
  used the ACM kernel, real reader and [virtio submission check](../../workspace/public/src/platform/base_v2/l2/ro/virt_ro.inc)
  on writable-backed disposable disks with 40 decoys. All reported **zero
  non-read submissions and zero refusals**. Whole-disk comparisons covered
  255,202,426,880 logical bytes on each case with no change. Success matched
  all three hashes and released. RECOVER, pending JBD2 and damaged superblock
  returned EUCLEAN. Moved, wrong disk GUID, wrong partition GUID, wrong name
  and bad backup CRC returned ESTALE. Missing dpkg status returned ENOENT
  after clean release. The VM substitutes the adapter and console sink.
  A separate diskless boot loaded the actual module to its expected non-g0q
  ENODEV refusal. It did not exercise physical UFS.
* [Command checks](../../workspace/public/src/platform/base_v2/l2/ro/check_ro.c)
  passed across all 256 SCSI opcodes and 131,072 query opcode, ID and
  direction combinations. [Synthetic signature tests](../../workspace/public/src/platform/base_v2/l2/ro/check_signed.py)
  joined all ten VM observations using disposable keys and the copied lean
  stage and packet readers. All 40 altered inputs failed. These were offline
  fixtures, not a handset TLS session.
* The retained loader passed 20 ARM64 cases, 1,051 alignment cases and
  three QEMU entry tests (EL1, EL2, EL3 refusal). Two independent packages
  matched. Re-opened the sole AP member, embedded kernel, DTB, initramfs and
  station inputs. The copied lean reader accepted candidate BOOT and BV21
  station fields using retained LAN captures. A shorter return budget,
  wrong BOOT and wrong ACM identity all failed. 45 existing UFS tests passed.
  ABI, IO, SEMANTIC, PERSIST and RETURN checks cover the VM paths only.
* Private inputs and runs are in `workspace/private/l2ro/`, including
  `donor/`, `kbuild/`, `src/`, `ufs/`, `board/`, `vm-ch6o8xqd/`,
  `abi-tgbpxswa/`, `lean/`, `loader-tools/` and `carrier/`.
  The local loader entry harness uses GDB over stdio with no TCP listener.
  All VM commands took the shared vm2 lock with a 3,600 s wait and a
  separate timeout. No connected preflight ran.

### What remains unknown

The first successful attended run would establish **one** read-only
inspection and clean release on this FYG8 handset, the measured command
counts at release, then separately 30 minutes of protected RAM service
and original-BOOT recovery if those observations close healthy. Require
both the signed result and matching ACM data to claim the full file and
counter observation. It would not establish a writable root, installed
Debian execution, sustained mounted operation or crash recovery.

Any later write still needs **separate explicit operator approval outside
the lean runner**, a refreshed off-device backup and tested restore,
independent review of the exact write machinery, qualified inode 8 map,
actual hard-limit and teardown bounds, one consumed nonce intent and a
separate cold RO verification. A healthy Android return restores BOOT only.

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

## Earlier disabled writable implementation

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
  state and internal journal inode 8. Match the admitted first block and
  stored options. Follow the group-0 inode table, compare the qualified
  inode and its entire extent map, and require initialized, gap-free logical
  coverage matching both inode size and JBD2 length. Match the first physical
  address to the qualified journal header. Only inline extents or a single
  external leaf are supported. Recheck after RO and after RW release.
  Reject RECOVER, orphan, errors, mismatches and uncertainty. No boot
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
  A failed mount also requires exclusive reopen and, for RW, final flush.
  A failed unmount or exclusive claim returns EBUSY even if close also
  fails. Leave the volume offline. Do not flush through an unproved claim.
  Keep admission open through release, then close under the submission lock,
  require no outstanding or failed requests, restore RO and check clean media.
  Only a clean release permits a normal reset. Never lazy-detach or replay.
* [Data predicate](../../workspace/public/src/platform/base_v2/l2/gate.h)
  reuses the unchanged ML069 range guard for reads and writes. Require LU0,
  exact READ/WRITE(10/16), direction, positive count, exact bytes and full
  containment. Only bounded no-data SYNCHRONIZE CACHE(10/16) is additional.
  These flush **all of LU0**. A flush can persist earlier writes outside
  entry 41. Require exclusive ownership and an independently established
  drained cache before claiming isolation of physical persistence effects.
  One window, at most 60 s and 16,384 written blocks including metadata and
  journal. [Virtio adapter](../../workspace/public/src/platform/base_v2/l2/virtio.inc)
  models this at the shared single/batch submission point. Its PID 1 controls,
  synthetic CDBs and reset injection are VM-only.

**Budget decision.** The single writer needs a fresh block and flush budget
and at least 45 s to begin RW. Immediately before exclusive create, the
controller checks under the same lock for at least 30 s, 8,192 blocks and
8,192 flushes remaining for the one transaction and teardown. A shortfall
skips creation and goes directly to release. The soft thresholds never
interrupt a submitted transaction. These conservative H0 margins leave half
the maximum window available. They are **not worst-case bounds**. A stall
or unexpectedly large journal transaction can still hit the immutable hard
limits. No extension, replay or controlled reset on uncertain release.

## Earlier writable VM review follow-up

The original helper at `29fee7c434` ran against the new fault fixtures
before the fixes. Private logs are under `workspace/private/l2/review-sj1yfl7c/`.

* **1 confirmed.** Swapping the last two journal blocks changed just the
  external extent leaf. The first block, inode bytes and JBD2 header
  matched the original. Offline fsck passed.
  The old RO pass accepted it. The new extent check returns EUCLEAN.
* **2 confirmed.** After real RW mount, the VM reduced remaining time to
  10 s or charged 12,288 blocks against the budget. The old path still
  created the file in both cases. A separate test forces absolute expiry
  or debits the entire write budget. The hard stops already worked. They
  cannot guarantee a clean volume, so the new reserve acts earlier.
  A separate 16,385-block counter fixture exposed unsigned subtraction
  wrapping past the cap. Admission now rejects a spent or excessive counter
  before subtraction. That state was injected, never observed on the phone.
* **3 and 5 confirmed.** A VM wrapper simulated late attachment failure
  after an actual RW mount and ordinary unmount. Two blocks had already
  been written. Successful final block fsync calls rose from zero to one.
  Keeping an open directory fd forced a real busy unmount. The old helper
  returned EUCLEAN with the filesystem still mounted. The fix preserved EBUSY.
* **4 and 6 are limits on the claim.** ML069's range check is present and
  reused. The binding to a particular physical controller and mediation of
  all UFS paths are outside this VM change. The L2 draft allows bounded
  LU0 synchronization. Narrowing its effect to one partition cannot be
  inferred from block comparisons or obtained by dropping barriers.
* **7 confirmed.** The previous fixed loop stopped at 26 of 27 submissions.
  The loop now includes every submission counted in the normal run. These are guest
  pre-submission cuts. In-device execution, completion, volatile-cache
  loss and torn JBD2 blocks remain untested.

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
| Remapped journal, late mount failure, busy unmount | 3 | Rejected the changed leaf before mounting. The late failure returned EIO after exclusive release and flush. A busy mount stayed held without a guest reset. |
| Mounted time and block reserves | 2 | Both returned EAGAIN before creation. Neither created a nonce. Offline fsck passed and RECOVER was clear. EAGAIN does not permit replay. |
| Mounted hard deadline and cap | 2 | Both refused further writes and parked with EUCLEAN and RECOVER set. No guest reset. The host stopped these VMs and the held-mount VM after capturing their states. |
| Full and normal | 2 | Zero free blocks produced ENOSPC with 17 blocks and 13 flushes. Success used 20 blocks and 14 flushes. Both unmounted cleanly. |
| Stale pin, existing name, incorrect contents, symlink, hardlink | 5 | All refused with no writes. |
| Readback | 4 | Exact nonce four times, three ordinary PSCI resets after release. Each next process booted a byte-identical copy of the previous disk. |
| Cuts and cold checks | 54 | 27 tagged resets before submission, 13 writes and 14 flushes including the final block flush. Cut 1 preceded any write. Cuts 2–25 left RECOVER set. Cuts 26–27 had it clear but failed the old pin. All 27 cold checks were write-free. |

**88 boots passed.** The host compared both outside intervals after every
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

Private results under `workspace/private/l2/` include `run-_rz9v5x3/`
and `edge-aapsbm5r/`. The latter reran the 10 affected cases after adding
the excessive-counter guard. Policy, remap, six mounted faults, write and
readback passed. The mount init was byte-identical. The earlier module's
in-range comparisons remain applicable because no campaign request starts
with more than 16,384 blocks charged. Ten offline `e2fsck -fn` checks passed
in the main suite, including the remapped input, late failure and both
reserve refusals. Host policy fixture passed.
45 existing UFS policy, native mount and native write tests passed. ARM64
cross-compilation, `file`, Python byte-compilation and diff checks passed.
[Past failures](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md) ABI,
IO, SEMANTIC, PERSIST and RETURN checked on virt. Physical queue, timing,
reset and recovery remain unconfirmed. No runner, wire or delivery change.

To repeat, run `python3 -B workspace/public/src/platform/base_v2/l2/storage_vm.py`
in this worktree. Each VM uses `flock -w 3600` before its own timeout.
Private inputs under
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

## 18:14 return and armed backup successor · 23 December 2026

**H0 PASS_GO for the armed replacement.** The 30.753 s return excludes the scheduled UFS path under
normal boot clocks. The best fit is an early refusal during gadget or mandatory mux setup, followed by
the guardian's explicit Download request. The exact predicate remains unknown. There was no guest
witness. A firmware fallback can produce the same host endpoint. The new image also fixes a separate,
definite bug in the old design. A later storage refusal could veto station startup.

### Reconstructing the clock

I checked the six closed lean records against their retained APs where available, using only saved
files. The failed transfer was confirmed, ACM opened zero times, station timed out, and original Android
closed healthy. I subtracted the candidate transfer capture's modification time from the restore
endpoint's recorded **birth time**. For the failed AP the difference was **30.753 s**. The restore
intent came about 126.9 s after transfer. The latter includes waiting for station collection. Neither
time measures kernel uptime. The operator also observed no guest USB device or radio.

| Retained run | Download birth after transfer | Estimate before kernel clock | Signed finish to birth | Station evidence |
| --- | ---: | ---: | ---: | --- |
| Original 30 min repeat | 1,898.465 s | 25.389 s | 3.873 s | Healthy |
| Armed finish | 1,898.675 s | 25.368 s | 4.122 s | Healthy, ACM collector error |
| mem-b | 1,898.283 s | 25.429 s | 3.850 s | Healthy |
| debian-armed | 1,899.099 s | 25.343 s | 4.028 s | Healthy |
| mem-c | 1,898.420 s | 25.375 s | Missing | Console success, no signed finish |
| backup | 30.753 s | Unknown | Missing | No proof |

The pre-kernel estimate subtracts guest BOOTTIME in the authenticated route packet from its host save
time relative to the transfer capture. File publication, wire and reset delays remain in these proxies.
Transferring the healthy offsets gives **5.32–5.41 s from Linux clock origin to Download**. Subtracting
each paired finish delay gives **1.26–1.49 s to an equivalent return request**. These ranges describe
comparisons, with no statistical confidence bound. An ABL refusal invalidates the entire Linux-clock
calculation.

| Failed image path in execution order | Estimated kernel start to Download if the normal 3.85–4.12 s return leg applies |
| --- | --- |
| Unpack, exec, early mounts, console, shared state and owner setup | Mount, console or setup errors park PID 1. No prompt deliberate return follows a park alone. A late owner can independently time out. A failed exec or panic has different reset semantics. |
| Guardian ready, platform and UDC binding, MAX77705 adapter, identity, required reads and first CONTROL1 result | Setup plus 3.85–4.12 s. A short refusal fits. A missing UDC that uses the whole 120 s wait would take about 124 s. Persistent reboot-platform failure can also prevent Download. |
| OPEN dwell, cable or controller status change, unreadable UDC or departure from detached | Add 0.2 s per tick. A change during the first few ticks fits. The normal final gate and write need about 3.2 s of dwell and ticks before a further 1 s command gap. |
| Successful initial USB skip then child, ticket, namespace, socket or firewall failure | Add about 1 s plus setup and scheduling. Possible. On the common OPEN path healthy logs place observer entry at 4.82–4.87 s, so a subsequent immediate refusal predicts about 8.7–9.0 s. |
| Station module load, route approval, network, peer, signed request | Normally at least 35.85 s including return. The observer waits to boot +32 s before radio setup. An interrupted absolute sleep is an earlier error path. |
| First UFS probe inside the original signed request | At least 63.85 s. Its worker has 8 s, the probe waits 12 s capped at boot +95 s. A first timeout at the floor predicts about 76 s plus any peer delay. Failure after the signed event exits 92, then observer error 14. |
| Second export helper, battery and watchdog | Only after a successful first request, permit and the 60 s floor. The old pre-open helper waits for the armed epoch. No fork of it occurs at first kernel entry. The old 32 s watchdog bite would be at least 92 s from boot, with no assured Download destination. |
| No service, lost progress or normal end | PID 1 waits at most about 150 s for an epoch, the unpromoted guardian checks 165 s too. A normal service reaches roughly 1,873 s including return. A blocked restart can miss all of these estimates. |

**Ranking.** First, an early required-read, status, attach or gadget veto, especially a transition
during dwell. Four healthy console captures showed the OPEN write path, FSA mask 7 and a live observer.
The [December 21 failure](S22PLUS_BV2_30M_EARLY_ACM_FAILURE_H0_2026-12-21.md) and
[FSA fix](S22PLUS_BV2_30M_FSA_SUCCESSOR_H0_2026-12-21.md) matter here. I matched both early includes
byte for byte between the failed and armed builds. All three FSA diagnostic failures alone pass this
revision. I also ran the generated gate with injected mandatory faults, all eight FSA masks and the
spent-route controls under ARM64 user emulation.

Second, a pre-Linux rejection or independent reset remains possible.
[Samsung's alternative entry paths](S22PLUS_FYG8_BOOTLOADER_REBOOT_REASON_AND_RETAINED_MEMORY_STATIC_RE_2026-07-11.md#non-unique-odin-paths)
make the endpoint ambiguous. There is no measured ABL size threshold here. A panic waits about five
seconds with this command line and normally bypasses the orderly Download notifier. The
[recorded deliberate panic](S22PLUS_LEAN_RUNS_2026-12-23.md#run-2-one-deliberate-kernel-panic)
re-entered the candidate before Download. Third, an early observer failure after an initial USB skip is
possible, though the modified firewall passed the exact-kernel test. Ordinary WLAN, storage, tar,
battery and watchdog timeouts contradict the observed window.

**One discriminator** would be an independently retained, boot-bound last stage and first refusal code
read across the reset, including the loader handoff and the guardian's reason before restart. A captured
mux veto would settle the leading hypothesis. Absence without demonstrated retention is inconclusive.
The [LOGM experiment](S22PLUS_UNILOADER_LOGM_RUN_2026-11-22.md) only proved a marker within its
candidate Android boot. No such recorder was added or assumed available here.

### Comparison of the actual BOOT payloads

I parsed the single-member APs, verified the reconstructed BOOT digests and compared the linked
contents. Each BOOT is 100,663,296 bytes with the same 1,428,430-byte outer ramdisk. The operative
initramfs is embedded inside the loader. All sizes below are bytes.

| Image · AP prefix | Loader file / runtime including stack | Linux Image prefix | DTB prefix | Embedded initramfs / newc / entries |
| --- | ---: | --- | --- | ---: |
| backup · d6662b41 | 64,922,352 / 65,429,504 | ac4f605a | 2c9f4152 | gzip 20,421,295 / 49,703,464 / 129 |
| mem-b · a982ff0d | 61,292,832 / 61,800,448 | ac4f605a | 72dd9715 | gzip 16,791,769 / 40,674,680 / 110 |
| mem-c · 290da3f8 | 61,295,072 / 61,800,448 | ac4f605a | 6fe62889 | gzip 16,794,001 / 40,679,568 / 110 |
| debian-armed · 5eed29ef | 61,059,072 / 61,566,976 | 3ba97f7c | 2c9f4152 | Zstd 16,623,539 / 74,553,524 / 223 |
| earlywdt · 3e25dd8c | 61,286,864 / 61,792,256 | ac4f605a | 2c9f4152 | gzip 16,785,799 / 40,667,748 / 109 |
| armed · 9fd59bf1 | 61,287,184 / 61,792,256 | ac4f605a | 2c9f4152 | gzip 16,786,113 / 40,667,748 / 109 |
| backup-armed · a4731da5 | 61,083,856 / 61,591,552 | ac4f605a | 2c9f4152 | Zstd 16,582,788 / 49,703,480 / 129 |

The physically proven armed finish was `9fd59bf1`. The earlier `3e25dd8c` disarms on normal finish. I
used the former's RAM station, the exact mem-b Image and the full-reservation DTB shared with
debian-armed. The sole config difference in the Debian build is disabled `BLK_DEV_SD`. That would remove
the SCSI disk interface needed here. The selected 7.2.11 build includes SCSI disk, ext4, OF overlay, USB
ACM console, NCM, gzip and Zstd. Both UFSHCD and the QMP UFS PHY are absent from the base. The
44,308,992-byte Image reserves 45,154,304 bytes at runtime.

The first reservation after initrd leaves a 24,031,232-byte placement window. Old and new margins are
3,609,937 and 7,448,444 bytes. Both have a 141,732-byte FDT in a 500,000-byte rewrite buffer. Loader,
rewritten FDT, kernel runtime and compressed initrd are disjoint and in allowed RAM. The old linked
image is larger than all four comparison images, though still inside every checked bound. The new loader
is smaller than the working armed station’s loader. The larger unpacked Debian example argues against an
unpacked-size limit. The outer signature does not authenticate the modified payload.

Both linked loaders passed 20 ARM64 Unicorn cases and 1,051 copy checks each, including overlap
directions, live-stub rejection, bad FDT and full handoff. I reran the failed loader, matched its
retained EL evidence and ran fresh EL1/EL2 entry and EL3 rejection on the replacement. Separately, QEMU
virt booted **both exact embedded Image/initrd pairs**. At EL0, four instructions into each static init,
GDB matched 48 executable bytes. The first attempt at the exact entry hit the breakpoint but could not
read memory. The later breakpoint avoided that ambiguity. With a test PID 1, the original firewall and
backup firewall both returned zero on this kernel. Virt substitutes its own DT and models neither
Samsung placement, real cache state nor the physical USB path.

### Storage and service boundaries

Relative to the failed DTB, mem-b and mem-c change only reservation nodes. All six input trees have
byte-identical UFS host and QMP PHY properties, both disabled. I extracted the module overlay and
composed it offline with the full DTB. Only after registration does the overlay enable the host, PHY and
late regulators. It supplies L7B at 2.504 V for VCC, L9B at 1.2 V for VCCQ and HBA, existing L6B at 1.2
V for the PLL and USB-shared L5B with its existing 880–888 mV constraint for the PHY. A constraint is no
measurement of voltage. The
[shared-rail design](S22PLUS_MAINLINE_UFS_UPSTREAM_DRIVER_DESIGN_H0_2026-11-28.md) also identifies S12B
as a parent. No second provider or voltage change was added. Both trees expose eight host clock names
covering core, bus, interface, UniPro, reference and three lane symbols, plus PHY ref, ref_aux and qref.
The overlay retains the clocks and reset topology.

The [armed builder](../../workspace/public/src/platform/base_v2/l2/export/build_armed.py) first
reproduced the donor init byte for byte. It retains the early watchdog registration, one open, fd
transfer, ACM mux checks, permission, health, panel, long timer, 1,800 s service and armed finish. The
existing [station decoder](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py)
requires study `BV2-ARMED-FINISH-30M` for the 116-byte finish. This also explains why checking the old
export study alone would misclassify the new image. New station binding and station secret, fresh export
identities, the fixed firewall port and the L2 payload are private.

* The initial signed packet stays a normal STA1 challenge. No storage work or deadline precedes its
  acceptance. After permission and the 60 s floor a separate
  [helper](../../workspace/public/src/platform/base_v2/l2/export/deferred.inc) closes inherited
  descriptors above stderr before watchdog takeover. It waits for the armed, promoted service epoch.
  Only then does it fork the storage worker. No storage process feeds the watchdog, changes the service
  flags or joins the coordinator's required children.
* Fixed console notes precede the private namespace, module open and load, partition receipt, node
  creation, identity, clean journal check, mount, fixed file checks, archive creation, unmount,
  exclusive claim, second clean check, counters, listeners and sender. The suffix 1 or 2 on the probe
  stages identifies the pass. The worker keeps the 12 s probe bound. A separate supervisor covers
  blocked counter reads too, with limits of epoch +16 s for inspection, +240 s through staging and
  +1,450 s overall. Timeout signals the child once and exits without waiting for I/O. The console
  reports status, release and counters, or a phase timeout. A missing counter appears as −1 and cannot
  authorize serving.
* The exact old guarded module still refuses non-g0q and starts only from boot +60 to strictly before
  +517 s, leaving its 8 s budget before +525. Registration precedes a kernel worker that applies the
  overlay. Neither a successful module load nor device appearance proves media admission. Both GPT
  copies, LU0 and entry 41, the superblock, JBD2, read-only block status, private node-capable RAM
  mount, `ro,noload` filesystem, release and counter checks stay in force. No write window, recovery
  journal replay, discard, flush or target binary. The existing volatile device-init exception is
  unchanged. Query refusals remain distinct from SCSI refusals.
* The first successful 32-byte R1 observation is now **inside the signed version 2 manifest** as
  `Probe`. The same-boot manifest also covers the post-release `Gate` counters, contents and chunk
  hashes. The PC checks both snapshots, including zero writes, positive reads, zero SCSI refusals and
  nondecreasing counts. It verifies the station chain, boot, server pin and signature before accepting a
  prefix. Version 1 retains its original signed-packet check. No storage success can be inferred from
  the station result alone.

**Limit.** A wedged shared kernel, DMA, USB rail or shutdown path can still defeat userspace isolation.
This config has a 120 s hung-task detector with panic enabled. A stuck uninterruptible kernel task may
outlive a signal. The [shutdown implementation](S22PLUS_MAINLINE_UFS_UPSTREAM_4B_H0_2026-11-28.md) can
park if safe quiescence cannot be proved. I left these protections and the independent return path
intact. A watchdog bite does not specify where firmware will boot.

### Private delivery and receiver

[Delivery builder](../../workspace/public/src/platform/base_v2/l2/export/delivery_armed.py). Use the
directory `workspace/private/outputs/s22plus-l2-armed-30m` in this worktree. For the main checkout's
importer use NAME **`backup-armed`** and minimum battery **40%**, inherited from the previous backup and
mem-b tasks. Return reserve is **3,400 s**. This is a planning floor, with no new battery measurement.
Nothing was imported to the main checkout. Its importer rewrites the delivery references and produces
its own task. Use the imported delivery for the PC, never a copied source station-fields file. Rewriting
paths changes the JSON hash.

| Source delivery component | Bytes | SHA-256 |
| --- | ---: | --- |
| AP.tar.md5 | 40,663,081 | `a4731da5e01ab4833f76c12b4a10dea83403b9b3e004f69d62a9926569a22f5f` |
| Sole boot.img.lz4 | 40,658,337 | `159e8885c28dcc06031e87e9c4b0c83f26b90a50a4c94c5c7135973dbfa968d7` |
| BOOT | 100,663,296 | `82944f8e08d9290adc08b4b7fc4833f9348db699803879eb6f4e25251de998a2` |
| delivery.json | 2,988 | `98d41d8ae3cd48379e859f66469e820f778db526d22c38f8dd7c5084eb663a94` |
| Linux Image | 44,308,992 | `ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591` |
| DTB | 141,732 | `2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19` |
| Zstd initramfs | 16,582,788 | `68dd8e16013205ce226fb09b51f0317fb55301eda581f9ee4f6902203e7d3c5a` |
| PID 1 | 861,616 | `e5d40b7a3de556e1b37d13a8aae90e12d6c948a89642bf5d4b0029c0444d4fcf` |
| Guarded UFS module | 668,320 | `14bfe4850916104c9002164b6873b2e8c6a0c6fa76d13613de7e8b3fad11d84c` |

The following command runs the **PC receiver only**, for a later authorized run. From the main checkout,
set `RUN` to that run's absolute directory. After its station publishes `finished.json`, use the new
receiver by sibling path so its matching offline restore inputs remain available.

```sh
lab="$(realpath ../android-native-init-lab-l2store)"
receiver="$lab/workspace/public/src/platform/base_v2/l2/export/receive.py"
delivery="$PWD/workspace/private/outputs/s22plus-lean-images/backup-armed/delivery.json"
python3 -B "$receiver" "$delivery" "${RUN:?current run directory}/station"
```

The output stays private under the l2store worktree's `workspace/private/l2export/backup-<boot>/`.
Rerunning during that boot can resume the same signed snapshot. Use `--offline` after a complete receive
for local verification and isolated restore. The legacy receiver in the main tree lacks the new manifest
decoder. The lean runner never launches this command. It must remain independent of the transfer owner.

### Verification and disposition

**H0 results.** Base revision `c9c1bfc08b` plus the scoped working changes. The source digests, build
and comparison evidence are in `workspace/private/l2armed/`. See `verified.json`, `timing.json`,
`evidence.log`, `failed-loader/`, `carrier/`, `executed-*/`, `tools/`, `recheck.log`, the named VM cases
and `stream/`. The transport trials are under `workspace/private/l2export/vm/armed1` through `armed3`.
Disposable disks and redundant packaging copies were cleaned after verification. No device, host USB
census, live network preflight, grant, runner change or commit was involved.

* Two packs agreed. The candidate config is
  `97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148`. I checked the embedded payloads,
  directory order, certificates, absence of the private export client key in the guest, module and
  station pins. The lean reader matched the main checkout and accepted the AP and saved LAN measurements,
  rejecting changed BOOT, insufficient reserve and a missing ACM identity. The first replay failed
  because my staging copy changed capture permissions. Preserving the original modes fixed that. I
  checked the main importer's pure path rewrite for all 11 references, decoded a historical armed
  station with fixture export pins and confirmed this fresh delivery refuses that historical station.
* ARM64 compilation and file inspection, Python compilation, 14 receiver tests and 47 of 68
  early-console and UFS tests passed. The other 21 require historical private donors absent at their
  test paths. Two skipped mux cases also passed directly on the rendered source. Independent review
  initially held on duplicate signed JSON fields. The
  [decoder](../../workspace/public/src/platform/base_v2/l2/export/receive.py) now rejects duplicates,
  ambiguous versions and noncanonical R1 hex. Confirmation passed on receiver `43898187` and tests
  `640dddc3`.
* In three [station VMs](../../workspace/public/src/platform/base_v2/l2/export/test_station.py) a real
  module refusal on virt (reported as ENODEV for any load error), simulated nonresponse before module
  open and a hung counter read each left the station healthy. All produced three authenticated samples
  over 60 s, 14 service feeds, one open and an armed finish. Intercepted Download requests came at
  129.211, 129.426 and 129.218 s respectively. No listener opened. In a separate disk VM, throttling
  actual virtual reads to 512 bytes/s caused timeout after three model reads, zero mutations and no
  snapshot.
* **Full-duration hang test.** In `full-hung/` the coordinator took the watchdog at 60.182 s, promoted
  the service at 60.203 s and admitted the optional operation at 60.206 s. An injected hang at the first
  counter read produced one phase-1 timeout and no listener. The station completed 1,800 unscaled
  seconds with 61 authenticated samples and zero transient HTTP, SSH or USB misses. There were 362 service
  feeds, one enable and no disable, with a maximum 5.041 s gap between successful ACTIVE samples. The
  signed finish at 1,868.917 s and the intercepted Download request at 1,869.935 s both preceded expiry
  of the last feed. The separate 1,800 s trace replay passed. The fault was in the worker. The test does
  not simulate a system-wide kernel lockup.
* A two-interface VM used the board's interface binding and firewall, the real ARM64 sender and a
  synthetic GPT disk. The authenticated station preceded inspection. USB delivered the signed header.
  LAN delivered the matching 10,240-byte test snapshot. The guard counted 111 model reads and zero
  writes or refusals. Fourteen service kicks and the armed finish verified, then intercepted Download at
  129.204 s.
* On the full December fixture, both passes released. The VM refused a foreign client, retained four
  complete MiB across a forced break, then resumed at chunk 4. The 206,018,560 bytes matched the
  previous SHA-256, with 9,081 members, 9,834 model reads, no writes and no refusals. A disposable
  restore matched all metadata and contents, passed read-only fsck and booted the restored Debian init
  as PID 1. One repeat had a relay connection before guest listen and failed TLS framing. I bound
  separate source ports and replaced failed test sockets to exclude a loopback self-connection. The
  final repeat passed in 13.265 s of TLS time. Moved partition, wrong disk, dirty ext4, pending JBD2,
  absent status and absent archiver all refused export with zero mutations.

**PASS_GO for offline import.** The block VM uses guarded virtio. The station VM models radio, USB
route, sensors and watchdog hardware. No FYG8 UFS link, physical reboot, complete new handset backup or
handset restore was tested.

### Useful later

The external links below are public documentation, commit records or port reports. For undated pages and
indexed port descriptions, dates marked “seen” are retrieval dates. The direct lore.kernel.org search
failed. The dated patch links use the public Linux mailing-list mirror. No external code or image was
installed or executed.

* [Arm64 boot protocol, next](https://docs.kernel.org/next/arch/arm64/booting.html) and
  [overlay rules, next](https://docs.kernel.org/next/devicetree/overlay-notes.html), seen 2026-12-23.
  Checked locally. The Image and entire initrd fit a common 1 GiB-aligned physical window within the 32
  GiB allowance. An overlay can cause probe as soon as a node becomes active. Here the driver worker
  applies it after the console's module-load note.
* [SM8450 PHY binding correction, 2022-07-14](https://lkml.iu.edu/hypermail/linux/kernel/2207.1/08571.html),
  [SM8250 clock patch, 2023-12-14](https://lkml.iu.edu/hypermail/linux/kernel/2312.1/08136.html) and
  [Android common SM8450, 29d66b39](https://android.googlesource.com/kernel/common/%2B/29d66b3902962d0a89408abaf6d24a3df5eef518/arch/arm64/boot/dts/qcom/sm8450.dtsi).
  The three named reference clocks match our composed tree. The actual state of these clocks at this
  failed handoff is unknown.
* [Galaxy S22 r0q UFS proposal, 2025-10-14](https://lkml.iu.edu/2510.1/05925.html). Checked against the
  extracted g0q overlay. The four regulator choices agree. That proposal adds VCCQ2 as well. Our overlay
  omits it. Keep per-board supply and reset data separate. The
  [SM-S901E postmarketOS port](https://github.com/cammo1997/SM-S901E-Linux-Part-Working) and
  [Tab S8+ port](https://github.com/aaronsb/sm-x800-linux) report local storage boots on SM8450, seen
  2026-12-23 in indexed summaries. Those reports were not reproduced. The stronger local evidence is
  [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md), with HS-G4 ×2 and a working
  block read despite six refused attribute writes, and
  [ML067–068](S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md).
* [linux-next f07317a8, 2026-09-09](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/f07317a8d57f382ec505597816271dd72ffa20c7)
  narrows lane enables to the three symbol clocks. Our composite still bulk-enables the full list in the
  lane helper. The retained vendor driver (digest prefix `45882322`) names lanes individually.
  [linux-next b2ededcb, 2026-08-28](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/b2ededcb271b37510366cbf6853be193d681ba5c)
  changes the devfreq down threshold from the local 5 to 65. Revisit refcounts and transfer variance
  before enabling power management. The guard clears gating and scaling, and neither change can explain
  a pre-module return.
* [Host reset and Hibern8, 2023-07-26](https://lkml.iu.edu/hypermail/linux/kernel/2307.3/04339.html) and
  [upstream driver, 3abe3d02](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/3abe3d0223dd1ceb3af6543b71db3856762603a8/drivers/ufs/host/ufs-qcom.c).
  The active-controller check before clock scaling is present locally.
  [Qualcomm downstream, 24d3fe1d](https://android.googlesource.com/kernel/msm/%2B/24d3fe1d177ccd97e2f1c2adf81907204ad94945/drivers/scsi/ufs/ufs-qcom.c)
  also conditions reference-supply handling on link state, consistent with the retained vendor source.
  No failed-boot link state was sampled.
* [Arm64 errata](https://docs.kernel.org/arch/arm64/silicon-errata.html), seen 2026-12-23. The local
  config enables the 2054223, 3194386 and 4118414 workarounds. Local Kconfig associates 2119858 and
  2224489 with trace-buffer operation. There is no trace or reset evidence implicating those errata
  here. Keep CPU revision and actual enabled features with any later fault trace.

### Traps seen elsewhere

* **USB absence is ambiguous.**
  [Configfs gadget documentation](https://docs.kernel.org/usb/gadget_configfs.html) distinguishes
  construction from UDC bind. [Asahi tethered boot](https://asahilinux.org/docs/sw/tethered-boot/) has a
  virtual console outside the guest, both seen 2026-12-23. I checked the local bind order. Our ACM needs
  the guest controller and mux. The Asahi mechanism has no demonstrated equivalent here.
  [ML051](S22PLUS_MAINLINE_ML051_V13_RUN_2026-11-19.md) and
  [ML052](S22PLUS_MAINLINE_ML052_V13_RUN_2026-11-19.md) missed attach yet ran their timers. Their much
  later returns distinguish them.
* **The port label can overstate the evidence.** The
  [S20 initial patch, 2025-09-05](https://lkml.iu.edu/2509.0/10653.html) and
  [S20 FE initial patch, 2025-08-15](https://lkml.iu.edu/2508.1/11387.html) describe early features such
  as the framebuffer and persistent logs. The
  [LineageOS r8q hardware page](https://lineage-wiki.mainlining.org/devices/r8q/variant2/) lists SM8250.
  The [r8q port](https://github.com/ben443/r8q-linux) reports UFS under a different UEFI route. The
  [Note20 Ultra page](https://github.com/Glaysia/c2q-arch) also describes r8q in its indexed body, so I
  excluded it as independent Note20 evidence. The
  [Tab S7 project](https://github.com/Iamtianyuyang/steamos-tabs7) distinguishes its mainline goal from
  the verified vendor-kernel boot. These four pages were seen 2026-12-23. No cross-device test or
  adoption.
* **A packed initrd can lack a boot dependency.** The
  [postmarketOS incident, 2022-06-12](https://postmarketos.org/edge/2022/06/12/ppp-initramfs-not-found/)
  involved a missing filesystem dependency. Its EFI path does not apply here. The local
  [interpreter failure](S22PLUS_BV2_12H_ACTIVATION_H0_2026-12-18.md) motivates actually executing early
  userspace. The exact init and separate firewall tests above address that distinction.
* **An interrupt or error bit needs context.** Local [ML043](S22PLUS_MAINLINE_ML043_RUN_2026-11-11.md)
  stopped on pending UIC completion before issuing link startup.
  [ML044](S22PLUS_MAINLINE_ML044_RUN_2026-11-11.md) advanced, without identifying the original source.
  [ML047](S22PLUS_MAINLINE_ML047_RUN_2026-11-11.md) saw a UIC error during link startup. Preserve the
  phase, raw status and first failing check together. None can diagnose a guest that never loaded the
  module.
* **A read-only mount can still write.**
  [Linux 7.0 ext4 documentation](https://docs.kernel.org/7.0/admin-guide/ext4.html), seen 2026-12-23,
  explains journal replay. I checked `noload` on both passes and the dirty-media VM failures.
  [ML069](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) demonstrated replay under separate
  write authority. That history supplies no recovery permission for this reader.
