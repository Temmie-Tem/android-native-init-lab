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
