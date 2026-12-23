# S22+ FYG8 persistent Debian and the S1 census

24 December 2026 · SM-S906N / g0q only · H0, based on `26bf6a8dd4`.
No device contact, authority, registration, runner change or push.
[Lean rules](../operations/S22PLUS_LEAN_CONTRACT.md) require separate
explicit operator approval outside the runner for **every guest storage
write**. All proposed storage trials are attended. None is scheduled.

## Decision

Use **a complete Debian directory on the existing ext4**, with a second
independent directory for upgrades and the existing RAM system for rescue.
Start with the verified installed Debian as the seed. Leave the existing
top-level installation in place. Never repartition, format or put files on
Android data. The only proposed transfers are temporary single-member BOOT
and the original BOOT return. If even temporary BOOT replacement is excluded,
stop at H0. No guest needs permission to write BOOT.

**Resolve the size discrepancy before authorizing a write.** The
[rescue design](S22PLUS_INDEPENDENT_RESCUE_DESIGN_H0_2026-12-16.md) says
128 GiB. Both retained GPT copies, their CRCs, the ext4 validator and
[ML067](S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md)
instead agree on LU0 entry 41, `native_data`, 4,096-byte LBAs
**[12,115,456, 62,305,024)**. That is 50,189,568 blocks, 205,576,470,528
bytes or **191.458 GiB**. LU0 has 62,305,280 such blocks. These are historical
geometry and admission conditions. Free blocks, unreserved available blocks
and free inodes today are unknown. S1 must match the whole map or stop.
Do not truncate a filesystem to the stated size, infer permission for an
extra region or switch to a partition with approximately that capacity.

| Root | Power cut or hung I/O, check and recovery | Updates, rollback and coexistence |
|---|---|---|
| A. Preallocated ext4 image in a file | Two journals and cache layers. Release inner mount, loop, file and outer mount in order. A stuck backing write can stop both. Check the outer filesystem first, then the detached inner one. | Easy bounded A/B file copies, existing files retained. Outer ENOSPC is dangerous with sparse images. The actual server4 config has no loop driver. Linux 7.2.11 `drivers/block/loop.c` uses backing-file fsync for flush. |
| **B. Complete directory plus selected binds** | One journal, one block queue, one offline fsck. A hung LU affects both slots. RAM stays executable. | An inactive full copy, separate status database, atomic selection and independent backup. Preserves the current filesystem and old installation, avoids a new block driver. |
| C. Whole partition as root | Same simple journal if adopting today's root in place. Replacing it with a dedicated fresh filesystem destroys the current recovery source. | In-place adoption has the smallest first write but mutates the only existing tree. No cheap independent rollback. Reformatting or carving slots out of the partition is excluded. |
| D. RAM lower and persistent OverlayFS upper | One outer journal plus copy-up and whiteout state. Recover the upper with its exact lower. A hung upper can still block package operations. | Small initial delta, but a new RAM lower can hide or conflict with old package files. Must roll back lower, upper, work directory and dpkg together. OverlayFS is modular in server4. See [copy-up durability](https://docs.kernel.org/next/filesystems/overlayfs.html), checked against local configuration only. |

The same RAM BOOT remains useful with all four layouts only if it contains
its own init, tools, network, credentials, health/thermal controls and return
path. Keep a known-good **storage-disabled** RAM AP off-device too. Neither
directory slots nor an image file protect against a shared filesystem or UFS
failure. Keep user data backups independent of OS slots.

## What is already there

* [Run 11 and run 22](S22PLUS_LEAN_RUNS_2026-12-23.md) are different
  experiments. Run 11 released the read-only mount at guest 62.8 s and copied
  207,841,280 bytes in 9,191 members. The later Wi-Fi loss did not invalidate
  the completed copy. Run 22 supplied the RAM, CPU policy, Wi-Fi and service
  baseline. No server5 payload was used.
* I reopened the run 11 signed manifest and PAX archive in the read-only
  l2store worktree using the [existing verifier](../../workspace/public/src/platform/base_v2/l2/export/receive.py).
  The server signature, protocol, boot directory, initial probe, archive
  digest and every member matched. Gate snapshot in counter order was
  0 / 10,361 / 0 / 18 / 6. The recheck restore passed `e2fsck -fn`.
  Its saved log records restored Debian as PID 1. The original comparison
  reported zero differences. No restore to the handset has been demonstrated.
  This is a file backup with metadata, not the original journal, free space
  or a raw image.
* The archive contains 198,993,404 logical regular-file bytes, Debian 13.7,
  131 installed packages, SysVinit, openssh-server, lighttpd, APT 3.0.3,
  dpkg 1.22.22, sqv, CA certificates and Debian archive keys. It has
  `hello` already. **Use `tree`**, absent from this copy, after rechecking.
  The systemd package exists but systemd-sysv does not. The RAM image's
  supervised systemd and the on-disk SysVinit are different environments.
  The archive lacks a machine ID, unattended-upgrades, policy-rc.d and the
  proposed nonce. The HTTPS method and legacy keyring path are symlinks.
  Resolve them inside the candidate root. Do not assume the RAM service
  overlay contains a complete package-managed OS.

### Prior failure evidence that changes this design

| Local evidence | Consequence |
|---|---|
| [ML050](S22PLUS_MAINLINE_ML050_RETENTION_ANALYSIS_2026-11-12.md), [ML051](S22PLUS_MAINLINE_ML051_V13_RUN_2026-11-19.md), [ML052](S22PLUS_MAINLINE_ML052_V13_RUN_2026-11-19.md) | A missing retained marker or USB appearance cannot locate a storage failure. Even an authenticated base reply did not imply module dispatch. Record storage and station results separately. |
| [ML054](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md), [ML055](S22PLUS_MAINLINE_ML055_UFS_FLOOR_RUN_2026-11-27.md), [ML056](S22PLUS_MAINLINE_ML056_UFS_BOOT_FLOOR_RUN_2026-11-27.md) | A shortened observer wait once left a 300 s floor inside the module. Actual S1 module floor is 60 s. Start only after service promotion. Keep PM and the working route unchanged. |
| [ML057](S22PLUS_MAINLINE_ML057_UFS_STORAGE_READ_RUN_2026-11-28.md), [ML058](S22PLUS_MAINLINE_ML058_UFS_STORAGE_HEADER_RUN_2026-11-28.md), [ML059](S22PLUS_MAINLINE_ML059_UFS_STORAGE_READ_PASS_2026-11-28.md) | The first TUR response was Target Failure with CHECK CONDITION, then reset Unit Attention was identified. The early EHS explanation was wrong. Preserve response, sense and command separately. A discovery retry gives no write retry permission. |
| [ML060–061](S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md), [ML062–065](S22PLUS_MAINLINE_ML062_ML065_UFS_STABILITY_PASS_2026-11-28.md) | The old one-block FUA witness was in the gap **outside** entry 41. It survived separate reads. It says nothing about multi-file atomicity. This gate excludes the gap. |
| [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md), ML067–068, [ML069](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) | HS-G4 ×2 and protected reads worked despite query denials. Six files matched twice while RECOVER was set. ML069 replayed it and issued 44 writes covering 87 blocks. S1 rejects that dirty state. |
| [Earlier APT and cold service trials](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md) | A missing RAM interpreter blocked first contact. The installation reached signed download and permit acceptance but lost the release. Cold inspection found the installed service. Dependency ordering changed two file hashes. Require a complete candidate manifest, not stale pins, plus a functioning service. Never replay a lost install. |
| [L2](S22PLUS_L2_STORAGE_H0_2026-12-23.md), [server4](S22PLUS_SERVER4_IMAGE_H0_2026-12-23.md) | A nodev runtime broke earlier block nodes. A separate private tmpfs fixes that. A failed mount may already have written. Busy unmount cannot count as release. Run 9's early return never proved storage was reached. Host contention can expire health. Preserve the RX-ID-zero fix and the deadlines. |

## Minimum write barrier

The threat model is a pinned kernel and immutable RAM controller, accidental
misrouting, corrupted or remapped media, bad commands, timeout and interrupted
return. It excludes a malicious kernel, privileged arbitrary MMIO, replacement
firmware or a lying controller. A general-purpose privileged installer must
not own the RAM controller, sysfs controls, raw devices, module loading,
kexec, physical memory or the host mount namespace. Keep the external
identity check. A byte-for-byte clone cannot be identified by GPT alone.

1. **Closed by default.** The [S1 build](../../workspace/public/src/platform/base_v2/diskroot/s1.py)
   uses the [L2 handover and policy](../../workspace/public/src/platform/base_v2/l2/ro/build_ro.py).
   The kernel lacks both built-in UFS and SD. Load the pinned SD upper
   driver first, then the single guarded composite. Match the g0q controller,
   LU0 disk, capacity, both full primary-six and backup-nine regions,
   including PMBR, GUIDs, CRCs and all entries, partition parent, number,
   name, start, size, ext4 UUID and first block. No label search.
   Device discovery and bounded LU0 reads only. Other data LUs get no SD
   attachment. SCSI direction, size and composed UPIU must agree. Both
   management issuance and the reserved queue allow NOP, read queries and
   volatile fDeviceInit only. Deny RPMB, firmware, persistent query changes,
   FORMAT, UNMAP, WRITE SAME, MODE SELECT, power changes, unclassified
   commands and all S1 writes and syncs. Both on-media GPTs are immutable.
   A runtime remap invalidates admission. Do not grant partition-management
   ioctls to the guest userspace.
2. **One exception in the S2 source only.** [Window](../../workspace/public/src/platform/base_v2/diskroot/window.inc)
   and [core changes](../../workspace/public/src/platform/base_v2/diskroot/s2.py)
   retain the closed branch for everything else. Before opening, re-read
   both GPT regions directly in-kernel and match SHA-256. Hold the partition
   file. At submission require the same SCSI device, queue, live entry object,
   4 KiB sectors, exact capacity and geometry. Require a partition bio and
   normal block write. Deny raw passthrough and the whole disk even for an
   in-range LBA. Check WRITE(10/16) direction, byte count, flags, positive
   transfer and the entire **final absolute** interval using subtraction to
   avoid overflow. Only FUA may be added. No discard or firmware path.
3. **Before the doorbell.** On the conventional transfer queue the same
   spinlock covers the deadline, refusal and pending state, debit, outstanding
   bit and doorbell. MCQ has no write exception. One spent window, 60 s,
   16,384 blocks (64 MiB), 16,384 flushes maximum. Check headroom before
   exclusive create. No automatic retry of admitted mutations. Timeouts,
   aborts, error handling and resets close admission without forgetting
   unresolved tags. An error or residual fails closure. Keep the window
   through ordinary release and final sync. Restore read-only even after
   failure. Do not claim the block filter enforces filenames. The immutable
   one-file program and mount isolation do that.
4. **Flush exception.** Only no-data, zero-parameter SYNCHRONIZE CACHE(10/16)
   on the bound LU0 within the window. That flush is LU-wide. It cannot
   target another LU or change a GPT sector directly, but can persist earlier
   cached data elsewhere on LU0. Require exclusive ownership and evidence of
   a drained handoff before a physical write. If unavailable, stay read-only.
   Never disable barriers to evade this condition. The write barrier bounds
   logical commands, not internal flash relocation or earlier dirty cache.

### H0 evidence and review

The [virtual tests](../../workspace/public/src/platform/base_v2/diskroot/virtual.py)
use the extracted server4 Image, real 7.2.11 SD and gated ufshcd, upstream
[PCI glue](../../workspace/public/src/platform/base_v2/diskroot/pci.py) and
two writable QEMU UFS LUs with the same sparse geometry. The prior L2
virtio tests alone could not establish this. The fixture uses pinned GPT
copies with 40 decoys and a synthetic ext4, synthetic files, keys and nonce.
Only the PCI model substitutes the host, platform admission and partition
receipt. The physical PHY, regulator sequence, cache and power rail remain
outside QEMU.

* In `workspace/private/diskroot/suite-ihhceoeb/`, 23 boots passed. The
  matching census checked all three hashes, free space, inode and journal
  map. HMAC tests refused wrong key, wrong boot, altered and conflicting
  fields. Actual g0q module on virt refused the platform. Both S1 and S2
  rejected wrong disk GUID, moved entry, shortened extent, changed partition
  GUID and damaged secondary CRC. S1 refused RECOVER and pending JBD2.
* Seven negative writes included a legitimate partition bio whose CDB
  was changed to cross the last LBA, GPT, raw in-range whole disk, LU1,
  UNMAP, firmware WRITE BUFFER and an injected timeout latch followed by
  another write. All had zero backend writes. The fault variant is a
  separate VM-only module. The timeout test injects the stop hook, not a
  controller hang. The host checked QEMU SCSI/query traces, backend offsets,
  and the union of non-hole ranges on both copies of the 255,202,426,880-byte
  logical disk and the other LU. Only entry 41 changed on the positive boot.
* One real ext4 transaction issued 13 writes covering 22 blocks and nine
  flushes. Release had zero pending, failed or denied requests. Extracted
  ext4 passed read-only fsck and a new VM verified the 64 bytes. A separate
  [transaction check](../../workspace/public/src/platform/base_v2/diskroot/s2_stage.c)
  adds the S1 map commitment, a changed-map refusal and a verifier compiled
  without the write window. See the final checks below.
* Independent review **PASS_GO for H0** on S1, the virtual barrier, the
  decoder and the unsealed objects. The reviewer found an abort could skip
  normal completion and leave other tags eligible. The fix closes under
  the submission lock on timeout, abort, error handling and reset. Confirmation
  passed. The construction-zero S1 write field and sampled counters apply
  through release. The review did not qualify a physical writer.
* [Draft](../../workspace/public/src/platform/base_v2/diskroot/draft.py)
  produces ARM64 objects only, with the bound OF host's LU0 and no linked
  handset module. `s2_live_owner` is intentionally unresolved. The future
  RAM owner must bind a separately approved, consumed, expiring operation
  and close on loss. It must supply S1's authenticated map and directory
  inode, the private nonce, release receipt and policy for a stopped owner.
  Freshly bind the cold RO module to the **post-release** first block.
  The S1 first-block constant will be stale. The VM tests the new map and
  nonce, not the physical handover pin. Do not seal or deploy S2 yet.

## S1 delivery and reproduction

Private directory `workspace/private/outputs/diskroot-s1/` in this worktree.
Keep all ten files together. Station keys and archive contents are private.
Use the matching `station-fields.json` and its pinned `delivery.json` in a
future separately authorized session. They contain absolute paths. Copying
requires re-pinning all destination references and another offline reader
check. No live preflight was performed.

| Item | SHA-256 |
|---|---|
| AP.tar.md5, 45,301,801 bytes | `4c33cfe5cc625331c47845fd9057821aac23a263e38a6a3adcf4a95cbdf19c18` |
| Sole boot.img.lz4 | `c1bb8c32d8ffdcd779985a320cbc6b46660a9354d96e22f0c9b777d801d36080` |
| boot.img, 100,663,296 bytes | `38dec26b1d916e1a983c7c86c7b0fec5db3b7de2b01ae8f9bebdf813957ebd0f` |
| delivery.json | `cc11f353e1a27e811a7d047fc2a0f1b77fc047e9d2078b50e3466d3bb3b10640` |

**Same form as server4**, BV21 `BV2-ARMED-FINISH-30M`, duration 1,800 s,
return budget 3,400 s. The unchanged run 22 Image, DTB and Debian tree
include the working Wi-Fi module. The 696-entry donor became 700 entries.
Only init and five fresh station credentials changed. Added the two private
identity inputs and two modules. The final init starts with digest
`1c73159a`, SD with `0b1b1d70`, UFS with `a9349929`. The earlier L2
module build tree differs from server4 on SD and BWMON. Server4 disables
SD and builds in BWMON. Without loading SD the first VM discovered both
LUs but never created a disk. The final init loads SD before the host.
The exact board pair loaded up to the expected non-g0q refusal on virt.
The PCI variant reached the real ext4 mount on that kernel.

The optional [worker](../../workspace/public/src/platform/base_v2/diskroot/worker.inc)
forks before watchdog takeover, drops descriptors above stderr and waits
for the armed, permitted service epoch. The main station never waits for it.
Budget is 8 s for module work, 12 s for the inner child, 16 s worker alarm.
An uninterruptible kernel hang can outlive a userspace alarm. Use a private
mount namespace, node-capable tmpfs, held block fds and
`ro,noload,nodev,nosuid,noexec,noatime,nodiscard,noinit_itable,errors=remount-ro`.
Check the full supported journal inode map, clean JBD2, first block, fixed
OS release, dpkg and status hashes, nonce absence, directory inode, block
and inode counts. Require ordinary unmount, exclusive reopen, unchanged
map and zero admitted writes. No executable, script, fsck or repair runs
from disk. Unsupported inode layouts fail closed.

The [offline decoder](../../workspace/public/src/platform/base_v2/diskroot/read_s1.py)
takes the private delivery, station evidence directory and that run's
console file. It verifies the signed station chain, then the separate
208-byte census HMAC over the same boot and fresh image key. Preserve its
output privately. A missing chunk, conflict, HMAC failure, nonzero errno,
uncertain release or station-only success gives **no S1 pass**. Compare
all three file digests to the verified archive and resolve differences
before S2. A census cannot verify the other 9,188 members or replace a
fresh backup. Neither a successful release nor a signed finish establishes
Android return.

**Rebuild in a fresh private tree.** Retain the local l2store, honey,
resident, acm, dtmem and main inputs. Run from the repository root. Fresh
credentials change the AP. No external fetch is needed. The builders and
tests use the requested vm7 lock for QEMU. Export `VM7_LOCK` with the
operator-specified absolute scratchpad path to the existing vm7.lock.
Do not replace existing evidence.

```sh
umask 077
d=workspace/public/src/platform/base_v2/diskroot
w=workspace/private/diskroot
python3 -B "$d/s1.py" prepare
python3 -B "$d/s1.py" board
python3 -B "$d/package_s1.py" loader entry package
for m in s1 s2 faults; do python3 -B "$d/pci.py" "$m" || exit; done
python3 -B "$d/vm_init.py"
python3 -B "$d/draft.py"
aarch64-linux-gnu-gcc -static -O2 -Wall -Werror -Wno-unused-function "$d/s2_vm.c" -o "$w/s2-init"
python3 -Bu "$d/virtual.py"
python3 -B "$d/station_vm.py" assemble
bash "$d/station_vm.sh"
```

## Installation and safe return

**Use the mainline guest for the first new slot.** It can keep the barrier
below everything that writes, and it already has the verified file restore,
UFS handover, read-only tree checks and RAM release pattern. Rooted stock
Android could extract a directory, but would need a second trusted writer,
mount namespace, SELinux and ownership checks, cache control and proof of
exclusive ownership while Android itself writes other partitions. That
cannot meet this all-LU condition. Do not stage on Android.

1. Revalidate the private signed backup and its isolated restore. Before
   mutating storage, refresh the file backup or prove the current tree
   matches it, accounting for the S2 nonce separately. Re-verify a fresh
   restore on the PC. Keep original BOOT, recovery and both backup generations.
   A damaged or unexpected tree stops installation.
2. Build the slot **off-device** from the verified tree. Avoid a second
   distribution bootstrap. Use a separately mounted private RAM staging
   archive over an authenticated, pinned channel. Bound member types,
   paths, links, ownership, capabilities, xattrs, ACLs and lengths. Verify
   the final signed manifest and every byte before switching to RW.
   Use the [existing restore implementation](../../workspace/public/src/platform/base_v2/l2/export/restore.c)
   as the starting point. Never execute an installer fetched from the web.
3. Proposed initial storage plan is **8 GiB per root plus 4 GiB free
   reserve**, at least 20 GiB unreserved and 100,000 free inodes before S3.
   These are planning thresholds, not a new partition or enforced quota.
   Budget the initial tree at 512 MiB logical including adjustments. Reject
   an oversized manifest. Preflight exclusive space, inode use and measured
   I/O against a separately qualified budget. Keep staging incomplete until
   the entire tree, symlink targets including the interpreter, dpkg state
   and metadata have been verified. Never unpack over the old tree.
4. Extract once under a new root-owned `.diskroot/A.new`. Reject preexisting
   entries, symlink traversal and crossing filesystems. Exclude runtime
   mounts and carried-over secrets unsuitable for the new role. Provision
   unique machine and SSH identity explicitly. Verify in an isolated VM.
   Sync files and directories, rename to A on the same filesystem and fsync
   the parent. Unmount, flush, release, capture the new pins and remount
   read-only under a fresh admission. Compare a complete re-export including
   metadata against the prepared manifest. Keep the old installation outside
   the served subtree.
5. Bind **only A** as the Debian root. Give it private tmpfs runtime mounts,
   filtered devices, proc and the minimum sysfs view. Keep /etc, /usr,
   /var/lib/dpkg and /var/lib/apt together on that slot. Never bind the
   whole parent into it. Keep production service data in separately backed
   up directories with explicit schema compatibility. First exercise the
   root under the RAM supervisor. The [product goal](../../GOAL.md) remains
   Debian init as host PID 1. Moving it there requires a qualified RAM
   shutdown path and changes to the current RAM-only promotion assumptions.

### Journal, power and rollback

Use the current internal ext4 journal, metadata checksums, `data=ordered`,
`barrier=1`, `errors=remount-ro`, `noatime,nodiscard,noinit_itable` and
the normal commit interval. Do not enable async commit or unsafe dpkg
options. File fsync, directory fsync after entry changes, syncfs, ordinary
unmount, exclusive reopen, final block fsync, checked device flush, empty
pending set, closed gate, read-only state and clean post-release reads all
matter. Linux 7.2.11 JBD2 commit and SD source were checked against the
[ext4 journal](https://docs.kernel.org/filesystems/ext4/journal.html)
and [write-back cache interface](https://www.kernel.org/doc/html/v6.10/block/writeback_cache_control.html).
Ordered data limits exposure of uncommitted metadata. A transaction across
many packages is still interruptible. Verify WCE, DPO/FUA and actual flush
completion on the exact LU. A successful fsync alone can be silent when a
queue advertises no volatile cache.

For a future six-hour session use BOOTTIME relative to the admitted epoch
and the **earliest** real return, grant or thermal limit. Proposed ordinary
schedule for 21,600 s is to stop admitting changes by 19,800 s, quiesce
services and package jobs by 20,700 s and require clean release by 21,300 s.
Measure worst-case drain under load before adoption. Reserve physical
return and original BOOT recovery separately. No new dpkg run in the drain
period. Never force-kill a transaction to pretend it is clean. Stop loggers
and every other holder, return to RAM, remove child binds in reverse order,
unmount normally and check the full release sequence above. No lazy detach,
timed extra feed or extension of a safety deadline. Keep thermal and
watchdog owners in RAM. Early loss of contact or unsafe temperature can
preempt orderly shutdown. Mark any such release uncertain.

A reset can leave RECOVER set, a pending journal transaction, orphaned
files, stale directory entries, a valid older version, partial application
state or an unpacked package. A kernel hang can preclude any last write.
The [early watchdog](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md) is armed
through the return attempt. It cannot guarantee a particular reset path,
cover pre-arm hangs or prove a clean disk. The real shutdown must never
depend on evidence being transmitted. A missing release forbids retry.

**Automatic policy now** checks identity, errors, orphan state, journal
map and clean flags without replay. Refuse RW on ambiguity. Do not run
repairing fsck automatically. A complete offline `e2fsck -fn` belongs on
an unmounted clone with adequate time. A dirty no-replay inspection cannot
predict repaired contents. With separate recovery authority and a tested
backup, rehearse replay and `e2fsck -p` on a working copy, require a fresh
clean check and re-admit all files. Only then consider an independently
approved on-device recovery. Never run `-y` blindly. Check dpkg audit
separately. Configure an interrupted package only under a new repair plan.
See [e2fsck(8)](https://manpages.debian.org/unstable/e2fsprogs/e2fsck.8.en.html),
compared with the retained offline check.

**Boot fallback.** During trials the RAM image is the default every boot.
An absent disk, unsupported map, failed service, bad selector or incomplete
update leaves RAM networking and diagnostics available if the kernel still
runs. If the entire kernel wedges, use the original attended Download owner.
For upgrades, quiesce A and copy independently into B, without cross-slot
hard links. Verify B offline. Use the revised rescue design's single
checksummed record, atomic rename and parent fsync. Persist a try before
booting B, commit good only after package, service, health and access checks.
On failure try the distinct known-good slot once only if clean and authorized.
Otherwise choose RAM. A missing or corrupt record also chooses RAM. These
selector writes belong to a later scope. Reverting a slot cannot reverse a
shared database migration. Never write RECOVERY, misc or a bootloader latch.

## Getting to ordinary APT

S1 leaves the existing firewall and packages untouched. The current RAM
filter has default-drop egress and the server4 build deliberately removes
NTP. A read of the sibling server5 staging inputs is no evidence of a
qualified six-hour storage owner. Do the following in the future disk
slot, testing the actual guest with the final filter first.

* Restrict acquisition to a dedicated fetch namespace and the APT fetch
  user. Allow UDP and TCP 53 only to the bound resolver for the approved
  names. Force IPv4 until the equivalent IPv6 filter is tested. Allow TCP
  443 only to fresh, TTL-limited addresses for `deb.debian.org` and
  `security.debian.org`. Use a trusted DNS forwarder and a hostname-aware
  HTTPS egress proxy or equivalent enforced name check. With a proxy, allow
  only its local endpoint from the fetch namespace. The proxy alone has
  DNS and upstream TCP permissions. Reject numeric CONNECT, other ports,
  unapproved SNI and redirects. Reconcile resolved sets atomically on lease
  change. A CDN address by itself is shared. Disable automatic SRV selection
  and redirects unless the particular Debian CDN hostname has also been
  explicitly admitted and tested. Stop on a blocked redirect. Close the
  window after acquisition. Leave service, guardian and input policy intact.
  [Debian CDN routing](https://deb.debian.org/index.html) was compared
  with the archive's two source names. Actual resolution and TLS remain untested.
* Use a host-authenticated UTC sample bound to the current station boot and
  nonce, reject stale/replayed time and excessive skew, then advance with
  BOOTTIME. Require valid time before TLS and InRelease. Do not enable raw
  NTP or infer time from an unauthenticated response. Use trixie and
  trixie-updates at the Debian archive, trixie-security at the security archive,
  arm64 main, HTTPS only. Verify CA chain and hostname. Scope Signed-By to
  the Debian archive keyring. Check signed Release, expected origin, suite
  or codename, freshness including Valid-Until and a finite local maximum
  age when absent, signed index hashes and package hashes. No trusted=yes,
  insecure fallback, stale-index success or unauthenticated install. Use
  `apt-get -o APT::Update::Error-Mode=any update` and record the exact plan.
  [APT HTTPS](https://manpages.debian.org/trixie/apt/apt-transport-https.1.en.html),
  [archive trust](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html)
  and [source options](https://manpages.debian.org/trixie/apt/sources.list.5.en.html)
  were compared to installed apt, sqv, trust files and the earlier physical
  InRelease trial. The new rules have not been exercised on FYG8.
* Before every change check unreserved blocks **and inodes**, all dpkg locks,
  an empty audit, safe temperature, power and time for rollback. Model the
  fetch, unpack, triggers, private temporary space, journal and shutdown.
  The previous lighttpd VM submitted 195.86 MiB across two boots, with
  146.61 MiB for the signed index step alone. S2's 64 MiB cap cannot cover
  it. For S4 start with a proposed **1 GiB** total logical write ceiling,
  at least 4 GiB still free after peak usage, and size from a full rehearsal
  before adoption. Stop before mutation if the budget is insufficient.
* In the supervised phase install a root-owned `/usr/sbin/policy-rc.d`
  returning 101. Disable automatic needrestart actions, cron APT jobs,
  apt-daily and apt-daily-upgrade timers and unattended-upgrades. Set
  `APT::Periodic::Enable "0"` and `APT::Periodic::Unattended-Upgrade "0"`
  with normal apt.conf statement terminators. Reject plans that start
  services directly or touch storage, network, guardian, init or thermal
  controls. The supervisor alone performs ordered restarts and probes after
  a successful audit. Policy helpers cannot contain arbitrary maintainer
  code. Rehearse all scripts in a disposable VM. [invoke-rc.d](https://manpages.debian.org/trixie/init-system-helpers/invoke-rc.d.8.en.html),
  [deb-systemd-invoke](https://manpages.debian.org/trixie/init-system-helpers/deb-systemd-invoke.1p.en.html)
  and [periodic updates](https://wiki.debian.org/PeriodicUpdates) were
  checked against installed helpers, missing policy script and timer files.
* Install a negative-priority APT preferences stanza for
  `linux-image-* linux-headers-* linux-modules-* linux-base flash-kernel initramfs-tools* dracut* grub* u-boot* firmware-*`
  with `Pin: version *` and `Pin-Priority: -1`. Also reject any matching
  resolved package or boot hook before unpack, including explicit versions,
  removals and indirect dependencies. Keep /boot absent or read-only and
  expose no block nodes. No direct dpkg bypass. [Preferences](https://manpages.debian.org/trixie/apt/apt_preferences.5.en.html)
  is a packaging control only. BOOT, DTB and modules remain one separately
  tested set. Disable fstrim and other storage maintenance units.
* For S4 record the absence of tree, simulate `apt-get -s --no-install-recommends install tree`,
  require exactly one new package with no replacements or removals, then
  use `apt install --no-install-recommends tree`. Pin the resolved version
  and architecture to the signed index. Check dpkg status, audit, executable
  hash, `tree --version` and a fixed directory listing. After release and
  a fresh boot do the same **offline**, before network or package work.
  Require a changed boot, same verified slot and retained file hash. Preserve
  the independent station and original BOOT health evidence.

## Staged plan and exact proposed approvals

These are prospective sentences. Each assumes the operator is awake at
home, able to enter Download, and has separately granted the current lean
scope with time for every required transfer and recovery. Match the final
reviewed artifacts, healthy FYG8 start, exact handset, verified rollback
and reserved recovery before departure. One original BOOT return and fresh
Android health per experimental boot. Never use a new run to clear a pending
one. Each new kind of UFS write requires its **own** explicit authorization.
No stage authorizes changes to other partitions, automatic repair or a
retry of an uncertain effect.

### S1 · smallest read

No guest storage writes. Read both GPTs, filesystem and journal state,
space, three files and the proposed parent. Reject dirty or mismatched
state. Worst case is a driver hang or failed guest return. Preserve the
original recovery owner and restore original BOOT. Keep the volume offline
if the evidence is incomplete.

> I approve one attended S1 boot of diskroot-s1 on my FYG8 S22+ for a read-only native_data census with no guest storage writes, followed by original BOOT restoration and Android health checks.

### S2 · one durable file, then a different boot

After the size discrepancy is resolved, require a successful S1, current
restorable backup, proved cache handoff, measured budgets, independent
review of the eventual physical owner and exact RW and RO bindings. Create
one root-owned single-link 0600 file under the pinned directory with
O_EXCL and no symlink following. Sync file, parent and filesystem.
Budget includes the mount and journal. Worst case is corruption of the
whole Linux filesystem, even if creation failed. Restore BOOT first.
If clean, leave the nonce in place. Use a dedicated **closed** reader on
the next boot and verify length, owner, mode and every byte. On uncertainty
stop. Any removal, repair or file restore is separately authorized.

> Outside the lean runner, I approve one attended S2 write on my FYG8 S22+ to create and sync only the 64-byte /var/lib/.s22-l2-nonce on verified LU0 entry 41 native_data (191.458 GiB), including required ext4 metadata, journal writes and LU0 cache flushes, within 60 seconds, 16,384 written blocks and 16,384 flushes, followed by one separate read-only cold verification and original BOOT restoration after each boot, with no retry or cleanup write.

### S3 · install and verify offline

Use the new staging directory, transfer, extraction, checks and rename
above. Proposed ceiling is 512 MiB logical tree and 2 GiB total guest
writes including metadata. Adopt only after measuring worst-case staging
and release. No package changes. Verify on a separate RO boot. A crash can
leave a partial tree or damage the whole filesystem. Never auto-resume.
Retain the original tree, RAM rescue and verified PC backup. Leave any
partial tree unselected pending explicit cleanup authority.

> Outside the lean runner, I approve one attended S3 installation of the verified Debian copy into a new .diskroot/A directory on my FYG8 S22+ LU0 entry 41 native_data via A.new, including its parent, rename, journal, metadata and LU0 flushes, limited to a 512 MiB tree and 2 GiB of writes, then one read-only verification boot and original BOOT restoration after each boot, preserving the existing installation.

### S4 · install one package and prove retention

Use A once RW with a verified pre-change copy. Include APT lists, archives,
dpkg database, selected package, logs, triggers, journal and shutdown.
No other upgrade. Worst case is a valid filesystem with broken dpkg or an
unbootable filesystem. Keep the pre-change root and external backup, use
RAM on failure, inspect with no replay and authorize any repair separately.
A later unrelated successful boot cannot replace a lost release.

> Outside the lean runner, I approve one attended S4 read-write boot of Debian A on my FYG8 S22+ LU0 entry 41 native_data to refresh signed Debian indexes and install only tree, including package state, logs, journal, metadata and LU0 flushes within 1 GiB of writes, followed by one offline read-only verification boot and original BOOT restoration after each boot, with no automatic repair or retry.

## Final checks and limits

* **Final suite, 24 ARM64 boots.** Private `workspace/private/diskroot/suite-nkvf7htj`
  and `suite-final.log` repeat the census and seven forbidden requests,
  five wrong-media pairs, two dirty-media cases and platform refusal.
  Wrong journal-map commitment stopped before RW. The positive transaction
  again issued 22 commands, 22 written blocks and nine flushes. Clean
  extracted fsck, post-release commitment, independent cold boot with
  no window interface and exact nonce all passed. The cold verifier used a separate
  closed module, with no window control. The emulator does not model a
  sudden loss of flash power. There was no destructive test on a handset.
* **Station rehearsal.** The first diskless ARM64 fixture hit startup_ping
  at 70.711 s, before the census, and intercepted return at 70.750 s.
  A repeat using the server4 TCG translation cache and eight host CPU
  slots kept the same guest deadlines. Debian was ready at 62.685 s, the
  optional physical module refused virt (ENODEV), both emulated links
  passed HTTP and pinned SSH, 11 authenticated samples and 62 service
  kicks passed over 300 s. The finish stayed armed. With the return syscall
  blocked at 371.669 s the simulated watchdog reset. See private
  `station-xkrNNVar`, `station-dVlkyRlh` and `station-test2.log`.
  This shorter VM uses the resident VM userspace and modeled platform
  services. It does not combine a physical storage success with radio,
  power or a full 30-minute service. The first timeout remains a real
  negative. The precise source of the scheduling delay is unknown.
* **Packaging.** All 20 loader cases, 1,051 alignment cases, actual QEMU
  EL1 and EL2 entry and EL3 refusal passed. Two packages agreed. Decompressed
  BOOT, compressed member, archive round-trip, exact station files, unchanged
  Debian entries and refreshed identities checked. Copied lean sources matched
  this checkout. Offline station replay used retained LAN inputs and rejected
  wrong BOOT, short budget and absent console identity. See `final-carrier.log`
  and `carrier/`. Private `run-sources/` retains the exact initial host
  wrappers, including the loader's pinned script. Published wrappers take
  the same lock path from the environment to keep session details private.
  The generated entry harness compared byte-for-byte. Python byte compilation, shell syntax, ARM64 file inspection,
  exhaustive L2 read/query and write predicate checks passed.
  All 78 earlier UFS gate, handover, native mount and write tests passed
  with retained historical inputs, including the digest-matched base-v1
  rebuild. The first pass had skipped 19 missing private fixtures.
* Read-only S1 and source-only S2 are the end of this work. Moving the
  filesystem into the live supervised view, extending beyond the one-file
  window, authenticating the writer and release, proving a safe LU0 cache
  handoff and running real APT are open. A guest with unrestricted kernel
  privileges can bypass a driver policy. Keep management in the RAM owner
  and the package environment isolated until this is addressed.

## External evidence

Links here and above were checked **2026-12-24 KST**. This is the access
date for undated pages and indexed summaries. Dates and revisions below
refer to the sources themselves where available. Search included
lore.kernel.org. The usable patch texts below are mailing-list mirrors.
Nothing was fetched for execution. Local comparisons used retained sources,
archives and reports only. No other device was accessed.

**Confirmed in local source or earlier g0q observations**

* [Linux ext4 mount options](https://docs.kernel.org/admin-guide/ext4.html)
  and local 7.2.11 `fs/ext4/super.c` agree on journal suppression.
  ML067 and ML069 directly distinguish no-load reads and replay. The
  [2019-11-13 UFS DBD fix](https://lkml.iu.edu/1911.1/06438.html) describes
  a mode-sense mismatch that could suppress flushes. Local ufshcd sets
  both MODE SENSE(10) and DBD. The virtual disk reported WCE and FUA and
  the host observed SYNCHRONIZE CACHE(10). Physical persistence under
  sudden power loss remains unknown.
* [Linux-next f07317a8, 2026-09-09](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/f07317a8d57f382ec505597816271dd72ffa20c7)
  limits the lane helper to symbol clocks. Local 7.2.11 still prepares
  the bulk clock list. Retained Samsung vendor code handles individual
  lanes and conditions reference supply on link state. Compare
  [Qualcomm downstream b6410c3f](https://android.googlesource.com/kernel/msm/%2B/b6410c3f75259c0ca2df45a01838d2e46272723e/drivers/scsi/ufs/ufs-qcom.c).
  These differences motivate a separate PM test. No power tuning in S1.
* [Galaxy S22 UFS proposal, 2025-10-14](https://lkml.iu.edu/2510.1/05925.html)
  supplies VCCQ2 on r0q. The g0q L2 comparison records its omission.
  [SM8450 PHY fix 67792007](https://lkml.iu.edu/2210.2/04348.html)
  corrects an older split register description. Today's local DTS uses
  the newer QMP PHY node and three named reference clocks. Check the
  binding generation before importing any patch. No evidence that the
  old register issue caused a g0q event.
* [S20 x1q af7bf2a2](https://git.zx2c4.com/wireguard-linux/commit/arch/arm64/boot/dts/qcom/Makefile?id=af7bf2a2bf8fe01b6e2f68af19517a4eec48bdbb)
  and [S20 FE r8q upstream DTS](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/refs/heads/master/arch/arm64/boot/dts/qcom/sm8250-samsung-r8q.dts)
  were compared to local 7.2.11 SM8250 common DTS. It enables host and
  PHY, with different supplies from SM8450. [LineageOS r8q device data](https://blob.lineageos.org/preview/wiki/519000/devices/r8q/variant2/)
  is a model reference only. No cross-board UFS proof.

**Plausible or informative, unproved on this phone**

* A [2018 flash design paper](https://documents.westerndigital.com/content/dam/doc-library/en_us/assets/public/western-digital/collateral/white-paper/White_Paper_Design_Considerations_v1.0.pdf#page=4)
  discusses internal housekeeping interrupted by loss of power. This is
  relevant beyond ext4 and is not a characterization of this UFS part.
  The [shutdown quiescence patch](https://lkml.iu.edu/2008.0/00695.html)
  and [PM timeout discussion, 2026-06-01](https://lkml.iu.edu/2606.0/00025.html)
  describe overlapping requests and recovery. Compared against our
  quiesce path and disabled power transitions. No failure attributed.
* [Tab S8+ SM-X800](https://github.com/aaronsb/sm-x800-linux) reports
  mainline 7.2 with root on UFS. [Tab S8 SM-X700](https://github.com/kubierend/sm-x700-linux/blob/main/docs/INSTALL.md)
  describes ABL and uniLoader with postmarketOS on userdata. Compared
  with our BOOT structure only. That destination is forbidden here.
  [Mobian PinePhone](https://wiki.debian.org/InstallingDebianOn/PINE64/PinePhone)
  installs an image to SD or eMMC. [Droidian](https://docs.droidian.org/info/rootfs/)
  instead sizes a rootfs image file. Both illustrate layout choices.
  Neither is a tested g0q upgrade or recovery procedure.

**Contradicted or insufficient**

* The blanket claim that a read-only mount never writes contradicts
  ext4 replay behavior. A marker surviving one warm return cannot establish
  power-cut safety. The previous dirty superblock and interrupted dpkg VM
  are concrete counterexamples to equating readable files with clean state.
* [Tab S7 SM-T870 project](https://github.com/Iamtianyuyang/steamos-tabs7)
  distinguishes mainline plans from a verified vendor 4.19 RAM boot.
  [Note20 c2q project](https://github.com/Glaysia/c2q-arch) has indexed
  body text for the S20 FE. The [Note20 Android port](https://community.e.foundation/t/unofficial-builds-samsung-galaxy-note-20-c1q-20-ultra-c2q-snapdragon-for-e-os-u/62899)
  describes a LineageOS-derived stack. None supplies independent Note20
  mainline ext4 durability evidence. Compared as reports only.

## Useful later

* [2026-12-22 clock hold accounting](https://lkml.iu.edu/2612.2/16424.html)
  and [device-management recovery](https://lkml.iu.edu/2611.1/13870.html).
  Check lock and tag ownership before enabling runtime PM. Our S1 gate
  keeps gating and scaling disabled. No PM stress result.
* [ARM64 errata](https://docs.kernel.org/arch/arm64/silicon-errata.html).
  The extracted kernel enables 2054223, 3194386 and 4118414 workarounds.
  Record actual CPU revision before blaming an erratum. No causal evidence.
* [Asahi boot staging](https://asahilinux.org/docs/alt/boot-process-guide/)
  and [tethered boot](https://asahilinux.org/docs/sw/tethered-boot/).
  Keep kernel and DT updates together and rescue separately accessible.
  Compared with the local loader and guest-dependent console. There is
  no demonstrated independent pre-guest console here.

## Traps seen elsewhere

* [postmarketOS fsck ordering, 2024-06-18](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/5238/reports)
  separates early checks from RW. [Subpartition regression, 2024-09-24](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/5625/reports)
  found an unrelated encrypted volume during discovery. S1 instead checks
  pinned GPTs and held devices. [Missing extra initramfs, 2022-06-12](https://postmarketos.org/edge/2022/06/12/ppp-initramfs-not-found/)
  parallels the local interpreter and SD dependency failures. Different
  boot chains, no peer-device testing.
* [Mobian, 2021-03-17](https://blog.mobian.org/posts/2021/03/17/update-2021-03-17/)
  reported boot-space pressure after kernel updates and a PAM regression.
  [PinePhone incident, updated 2024-12-05](https://mdk.fr/blog/black-screen-at-boot-on-my-pinephone.html)
  reached manual fsck before normal network access. Compare the retained
  RAM access requirement and local RECOVER evidence. Neither establishes
  the cause of a g0q reset.
* [Droidian recovery failures](https://github.com/droidian/porting-guide/blob/master/debugging-tips.md)
  include failed root-image resize and insufficient space before boot.
  [OverlayFS crash semantics](https://docs.kernel.org/next/filesystems/overlayfs.html)
  also make copy-up ordering relevant. The local loop driver is absent
  and no persistent-upper crash qualification exists. Measure unreserved
  blocks and inodes on the actual root before making a package plan.
