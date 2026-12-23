# FYG8 disk root · S1 size closed, S2 paired images, S3 and S4 rehearsal

24 December 2026 KST · operator's SM-S906N / g0q only · H0 on base
`b23b5b7ec7`. No device contact, import, grant, runner or contract change.
This updates the [S1 design](S22PLUS_DISKROOT_H0_2026-12-24.md). Keep the
existing ext4 and original tree. Use independent A and B directory trees
and retain a fully operational RAM rescue system. Neither slot can rescue
a damaged shared filesystem.

## Confirmed on the retained S1 boot

The operator's 02:08 start produced a signed census. I checked the private
run's task, AP and BOOT binding, station transcript, boot-bound console
MAC, S1 RAM inputs, two GPT regions and three backup digests again with
[the builder](../../workspace/public/src/platform/base_v2/diskroot/pair_build.py).
The three matches are os-release, dpkg and its status database. The
verified file backup contains 131 installed packages. These three matches
do not prove every other live file unchanged.

| Measure | 4 KiB blocks | Bytes | GiB |
|---|---:|---:|---:|
| LU0 | 62,305,280 | 255,202,426,880 | 237.675781 |
| Entry 41 and ext4 on-disk span | 50,189,568 | 205,576,470,528 | **191.458008** |
| Filesystem total reported by statvfs | 49,727,889 | 203,685,433,344 | 189.696842 |
| Free | 49,673,827 | 203,463,995,392 | 189.490612 |
| Available without reserve | 49,669,731 | 203,447,218,176 | **189.474987** |

**Closed.** GPT spans [12,115,456, 62,305,024) on LU0. The validated ext4
block count fits exactly. The 461,679-block difference from statvfs is
filesystem overhead. Of the reported total 54,062 blocks are in use.
4,096 free blocks (16 MiB) are outside ordinary availability.
3,128,337 of 3,137,536 inodes are free. The historical 128 GiB estimate is
contradicted. No resize or partition change.

Release 1, errno 0, 245 accepted SCSI commands, no writes or SCSI denials,
18 management requests admitted and six refused. The read-only attachment
and release appear near boot +61.53 and +61.55 s. The console reports
write cache enabled and DPO/FUA supported. This establishes advertised
capability. It cannot establish persistence under sudden loss of power.

## Two sealed 30-minute deliveries

Private directories below `workspace/private/outputs/`. Keep both complete
including credentials. These are separate BV21 server4 studies with the
same armed 1,800 s service, 3,400 s return allowance and original guardian.
The study is `BV2-ARMED-FINISH-30M`. Check certificate validity before use.
The first certificate expires 2027-01-23 02:23:48 KST.
Both use the same RAM kernel, DTB and SD upper driver as S1. Each has fresh
station keys and a single BOOT member. No S2 token belongs in a public file.

| File | diskroot-s2 | diskroot-cold |
|---|---|---|
| AP.tar.md5 | `18c54b3fe30240ce960230a10040eea1f3ee5768a1794013f520e9a8e8d734e6` | `d385e3955312f010fbf4b80ba665236b23f1b78fffed1fc61fa1fb20717d8223` |
| boot.img | `65335aeb945f7befdb82ff65403e1042538cce26b651787e73094ee64532ee4e` | `201a951ed6740b2acd5c24fd1f7dcd2c8a119ab71351cbfe084db9ea6fd05fc4` |
| delivery.json | `7b710028b79d243a8a8d7319d45e24245c1ac703dd5e5793cd73523b8757d4e9` | `817be1ea8e2ee52042ca42223e0f5d5834e4f4fa3a52d3b3727e9208ed8aa987` |
| init | `4b723af1cfb888b9d8709c4974a3d88a284c839c629e4abfdfe7cc3d2dddeb5d` | `2944b5549eed601fe7d371dd774a2aab1c2dacd4c73eb1e38fe5c0dd5e975df3` |
| UFS composite | `af2d30b28cf4cf5b2301e1d276f74b1747e9fc978961694c34e1131f657a7491` | `57892116c48f029d8998de9a8a695707c589887deb1c4e04daa8c0d7f7e78b62` |

1. **Admission.** The [single worker](../../workspace/public/src/platform/base_v2/diskroot/pair_worker.inc)
   forks before watchdog ownership, closes inherited descriptors and
   isolates its mounts. T is service promotion after the authenticated
   station permit. No service, no attempt. At T+30 s start the guarded
   read-only handover. At T+45 s attempt admission once, skipping a miss
   of one second or more. Health, CPU, gauge, thermal, feed, contact and
   stop checks run before admission and again before creation. This
   schedules admission. Media latency and block completion are variable.
2. **Identity.** Require the bound controller and LU0, capacity, entry
   object, parent, exact interval, names, UUID, both GPTs including IDs
   and padding, first block, clean ext4 and journal, S1 digest of the
   complete journal mapping inputs, pinned var/lib inode and three files.
   Require the path absent. Use read-only noload, noatime, noexec, nodev
   and nosuid. Direct readback and exclusive claims check the release.
3. **Only the writer.** The [driver renderer](../../workspace/public/src/platform/base_v2/diskroot/pair_driver.py)
   binds the loading thread itself and the physical handover's SCSI
   device. The [submission gate](../../workspace/public/src/platform/base_v2/diskroot/window.inc)
   with that renderer requires a live owner, conventional queue, exact
   geometry, matching composed CDB, partition write bio, absolute
   interval, direction, flags and byte count. It debits under the lock
   held through the doorbell. Other LUs, GPT, passthrough, discard,
   firmware and unauthorized queries stay closed. Require WCE and FUA.
   Drain LU0 once before allowing data writes. No write retry on error.
   One admission window of at most 60 s, 16,384 written 4 KiB blocks
   (64 MiB) and 16,384 flushes, including the journal and release. Reserve
   at least 30 s and half of each budget before nonce creation.
4. **Commit and release.** The [existing L2 path](../../workspace/public/src/platform/base_v2/l2/mount.inc)
   mounts ordered with barriers, nodiscard, noinit_itable and
   errors=remount-ro. Create only `/var/lib/.s22-l2-nonce` in the original
   tree, exclusive, root-owned, single link, mode 0600. One write of 64
   random bytes, fsync file and directory, syncfs, ordinary unmount,
   exclusive reopen and final block flush. Close the gate, restore RO,
   validate clean state, reopen direct and verify through a fresh RO
   mount. Check contents, metadata, release, unchanged post-map and
   fingerprints. The common RO gate counter alone cannot count the
   writer exception. The signed window counters must reconcile too.
5. **Separate cold check.** After original BOOT restoration and healthy
   Android closure, a different RO AP has no write window. The future
   post-write first block cannot be predicted. Cold checks structure,
   UUID, checksums, both GPTs, clean journal, fingerprints and nonce and
   reports the observed map. Require the authenticated writer's post-map
   to equal the cold map on a different boot. A cold boot here tests
   reboot retention, without proving complete UFS power removal.

**Failure bounds.** The name restriction depends on the immutable worker.
The block barrier bounds destinations and volume. It cannot distinguish
file ownership within the partition. A bad ext4 transaction or power loss
can damage other files there. A LU-wide flush can persist older LU0 cache
contents even though no outside write CDB is issued. A deadline closes new
admissions, while a command already at the controller can still complete.
A hang, emergency return, lost receipt or failed release leaves uncertain
state. Preserve the RAM guardian and its deadlines, perform only the
reserved safe return, keep the write spent and diagnose separately.
No automatic repair, deletion, repeat, extra mounting from Android or
assumption that BOOT recovery restores ext4. Identical cloned media need
the external handset identity check.

## Authority and evidence

[Lean Damage prevention, lines 47–49](../operations/S22PLUS_LEAN_CONTRACT.md#damage-prevention)
says “Write only BOOT through a single-member BOOT AP. Any other partition or
UFS write, including from a running candidate or filesystem, requires
separate explicit operator approval outside this runner.”

**Yes, the ordinary runner can carry each unchanged after separate
approval.** [Session](../operations/S22PLUS_LEAN_CONTRACT.md#session)
lines 17–20, 31–33 and 41–43 require actual attendance for the write
and independent review of this change. Use attended for both, awake at
home with physical Download recovery. In mixed mode only the operator's
word for that run permits literal `present=True`. Keep the current
individual handset, scope, expiry and any AP pin. A single-digest grant
cannot also cover the other AP. [Each run](../operations/S22PLUS_LEAN_CONTRACT.md#each-run)
requires preflight, adequate time and energy, one owner, independent
diagnostics, no uncertain replay, restoration and fresh health between
runs. Never overlap a pending recovery.

[The runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py)
`_authorize` lines 97–135 matches the scope and attendance and rejects
extra task fields. It has no guest write approval field, no enforcement
of this exclusion by AP contents and no persistent one-write ledger.
The external operator and owner must limit the writer to a single
authorized departure. Neither import nor a station permit supplies this
authority. A new permit after an uncertain boot is forbidden. There is no
claim of a hardware single-use image. The station consumes its challenge
once per run. Keep the writer away from generic multi-run or away queues.

**Proposed operator sentence, only for the exact pair above**

> Outside the lean runner, I approve one attended S2 write on my FYG8 S22+ to create and sync only the 64-byte /var/lib/.s22-l2-nonce on verified LU0 entry 41 native_data (191.458 GiB), including required ext4 metadata, journal writes and LU0 cache flushes, within 60 seconds, 16,384 written blocks and 16,384 flushes, followed by one separate read-only cold verification and original BOOT restoration after each boot, with no retry or cleanup write.

Use [read_pair.py](../../workspace/public/src/platform/base_v2/diskroot/read_pair.py)
from this worktree with the private writer run directory, then the writer
and cold run directories in that order. Keep the original deliveries and
`workspace/private/diskroot2/pair.json` and nonce. The reader tolerates
the lean importer's path relocation, checks pinned delivery contents,
actual AP and BOOT, station proof and the seven signed record chunks.
Require phase 7, successful release and verification, valid counts and
time, new post-map and a successful join. Missing or incomplete results
cannot mean zero writes. Verify run order and healthy closures separately.
The station's `HEALTHY_30M` alone proves no storage result.

## Review and host checks

**Independent PASS_GO**, no blocking finding. The reviewer independently
checked the signed S1 record, generated pins, thread, submission and
teardown paths, separate keys and nonce, then unpacked both final APs and
verified the sole member, BOOT, kernel, DTB, compressed RAM, init,
modules, binding and credential bytes. Checked path relocation and receipt
rejections. The verdict covers this pair under the pinned kernel, RAM
controller and honest operator model. It grants no authority and does
not cover the later S3 or S4 prototypes.

* Both 96 MiB BOOT images packaged twice identically per role, 20 loader
  cases, 1,051 copy cases and three QEMU entry cases **per image**.
  Lean member and offline station preflight replay passed including
  wrong budget, BOOT and missing diagnostic negatives. Cross-compiled
  ARM64 and checked ELF types. Two C policy suites and 78 historical
  UFS tests passed. Python compilation and shell syntax checked.
* [Paired VM](../../workspace/public/src/platform/base_v2/diskroot/pair_vm.py)
  used the server kernel, actual ufshcd on virtual PCI UFS, two writable
  LUs and modeled continuously healthy service. Different PCI discovery
  and synthetic pins. At +45,000 ms the writer admitted 13 writes covering
  22 blocks and 10 flushes in 195 ms. Cold admitted zero of each.
  Backend intervals and the second LU were checked independently. The
  reader verified both MACs and rejected 19 perturbations. Separate
  accelerated cases rejected missing post-state, replay, wrong nonce,
  changed disk or partition ID, shifted or smaller extent, bad backup GPT,
  dirty superblock and withdrawn permission without a write. See the
  [previous fault suite](S22PLUS_DISKROOT_H0_2026-12-24.md#final-checks-and-limits)
  for CDB crossing, remap, firmware, discard and timeout coverage.
* Private evidence under `workspace/private/diskroot2/` includes
  `pack-write.log`, `pack-cold.log`, `real.log`, `fast-2.log` and
  `withdrawn.log`. The first lines of the VM logs locate their raw traces.
  All QEMU use serialized on the assigned vm7 lock. The host builds
  loaded no physical adapter. The health model cannot predict handset
  timing, battery or a wedged controller.

### Reproducing the host checks

Work from `workspace/public/src/platform/base_v2/diskroot` in the original
worktree with the retained private inputs. Use Python 3 with `-B` and
the assigned `VM7_LOCK` for VM work. `check_pair.py` takes the fixture
directory named in real.log. `pair_vm.py real`, `fast` and `withdrawn`
create fresh independent VM fixtures. They do not reuse the physical
nonce. The VM adapters model service permission and PCI discovery.
For the storage lab, `slots/policy.py test` exercises the retained control
and partial state. In a fresh private lab only, the sequence was
`slots/cuts.py prepare control campaign`, `slots/seal.py` and
`slots/policy.py extract test`. The campaign requires roughly 20 GiB
of temporary host space on a filesystem without reflinks.

Build order for provenance was `pair_build.py evidence` with the private
S1 run, `pair_driver.py write cold pci-write`, then for each role
`pair_build.py ROLE board` followed by `pair_build.py ROLE loader entry package`.
Keep existing private seals, keys and receipts intact. Fresh builds change
the nonce, credentials and identities. The reader pins this delivered pair.

## UFS management decisions

**Confirmed locally.** In the S1 console the six denials in the signed
snapshot reconcile as three attempts at WRITE_ATTR 13 and three at
WRITE_ATTR 3. IDN 15 failed later, at about +71.65 s. All returned
−13 locally. Counting RTC as one of the six would be wrong. These were
blocked requests, so we have no device response to the proposed changes.
Leave all three writes blocked on S2 and cold. The only non-read query
exception remains the volatile fDeviceInit handshake. No extension of
the nonce approval to device-wide management.

External dates are publication dates or revisions where specified.
For undated or moving references the check date throughout this report
is **2026-12-24 KST**. I compared the retained 7.2.11 headers,
`ufshcd.c`, `ufs-qcom.c`, the generated composites and the Samsung
vendor UFS tree. The public sources below are comparisons. No external
code or binary was installed or run.

| Control | Decision for a permanent root | Why and what remains to verify |
|---|---|---|
| BKOPS | **Support device-managed background operations before sustained writes.** First read actual flag 4, status, exception state and health descriptor. Prefer leaving auto enabled and only allowing a narrowly scoped SET of BKOPS_EN if needed, with readback after reset. No blanket SET/CLEAR. | [Upstream f24ba334](https://code.googlesource.com/linux/torvalds/linux/%2B/f24ba334afafc70c3149e9db9c0cf8ecc6d52a09/drivers/ufs/core/ufshcd.c) and [linux-next 3271faf4](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/3271faf42d135bcf569c3ff6af55c21858eec212/drivers/ufs/core/ufshcd.c) agree with the local critical-state warning and the enable/disable sequence. Local force-reset seeds a software boolean, then attempts to enable urgent events **before** clearing BKOPS. Refusal returns early. Actual hardware state is unknown in S1. |
| Exception event control 13 | **Support the urgent BKOPS bit only if using host-assisted management.** Keep it blocked for an always-auto initial profile unless needed to reconcile state. Read-modify-write only bit 2, preserve every other bit, verify by readback. Never disable auto without proven event handling. | Local vendor and mainline implement the handshake. Enabling the mask alone can let the driver proceed to a blocked flag clear. [Recheck proposal, 2019-11-08](https://lkml.iu.edu/1911.1/00082.html) and [suspend race fix, 2026-02-28](https://lkml.iu.edu/hypermail/linux/kernel/2602.3/09782.html) match local dynamic threshold handling and the flush of exception work in suspend. Verify event delivery, idle work, reset reconciliation and urgent throttling separately. |
| Active ICC level 3 | **Keep blocked.** Read back the level and power descriptor first. Reconsider only with all supply limits and the actual stock level known. No current increases. | The attempted level was zero. Local `ufshcd_find_max_sup_active_icc_level` falls back to zero with missing regulator information. [r0q proposal, 2025-10-14](https://lkml.iu.edu/2510.1/05925.html) supplies VCCQ2. The retained g0q comparison lacks it. An attempted zero cannot prove the current setting or available headroom. |
| Seconds passed 15 | **Keep blocked and suppress recurring attempts in a future long-running profile.** Reconsider only if the device descriptor and vendor guidance warrant it and trusted time is available. | [RTC patch v5, 2023-12-12](https://lists.openwall.net/linux-kernel/2023/12/12/1736) and local code distinguish relative and absolute baselines. Initial scheduling is 10 s, recurrence depends on the configured period. This sends time to the UFS controller. It cannot set Debian's clock. No evidence of a durability dependency on this phone. |
| WriteBooster | **Keep all toggles, provisioning, resizing and WB flush controls blocked.** Observe existing state and lifetime first. | The rendered capability mask clears WB and WB with clock scaling. [Linux UFS ABI](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/%2B/master/Documentation/ABI/testing/sysfs-driver-ufs) and the [WriteBooster brief](https://americas.kioxia.com/content/dam/kioxia/en-us/business/memory/mlc-nand/asset/KIOXIA_WriteBooster_Feature_Tech_Brief.pdf) describe a separate acceleration buffer. Compared with local WB probe and vendor flags. No measurement of the fitted part's provisioning, wear or empty state. Preserve ordinary cache flushes independently. |

**Plausible, unconfirmed.** Sustained pressure with insufficient idle
maintenance could raise latency or exhaust resources. Measure BKOPS status,
exception mask and flags, pre-EOL and lifetime bands at idle, during load
and after reset. Back off new work on urgency or rising latency. Test
under a separate bounded profile before changing the management whitelist.
Both admission points must agree on opcode, IDN, index, selector, value,
phase and payload length. A query write can affect the whole chip. The
LBA filter cannot contain that effect.

## S3 source seal and installation

The [source seal](../../workspace/public/src/platform/base_v2/diskroot/slots/seal.py)
is private at `workspace/private/diskroot2/slots/source-seal/`.
`seal.json` SHA-256 is
`2a88b5333315130489d0dd624818d179c809db4f35817579f039bc49e7fbd2b5`.
It pins the signed run 11 manifest, verifying certificate, archive,
VM installer and source. The signed file tar is 207,841,280 bytes,
9,191 entries, SHA-256
`a933edffcc9bef8c5a7b3f5660170474af60988fd93123db610330be5738375c`.
The seal itself is a local digest manifest. No S3 phone AP or authorization.

* Use the **guarded mainline RAM guest**. The [VM installer](../../workspace/public/src/platform/base_v2/diskroot/slots/init.c)
  reused the retained tar capsule. On a disposable 2 GiB journaled ext4
  disk it required a new parent and staging directory, restored numeric
  owners, modes, links, ACLs and xattrs, synced, renamed without replacement
  and fsynced the parent for each slot. After ordinary unmount it re-exported
  A and B read-only. Both full tar hashes and metadata inventories matched.
  Both booted the installed SysVinit as PID 1 with a RAM test inittab.
  The existing top-level installation on the phone stays untouched.
* On the phone, first bind the successful S2 and cold post-map and verify
  the destination absent, clean journal and space again. The archive
  exceeds the RAM carrier budget. Transfer to bounded RAM over the existing
  authenticated private channel, verify full size, signature, file inventory
  and digest **before** RW. The VM supplies a fixed RO drive instead.
  Do not expose installed code or the archive receiver to the block device.
  Preserve the nonce. No new selector until both cold exports match.
  A partially installed tree stays quarantined. Choose the slot from the
  RAM image, keep the old slot immutable during the update and never
  hardlink mutable files across slots.
* Proposed scope for a later review is two fresh trees under
  `.diskroot`, 512 MiB per tree, 2 GiB total admitted writes including
  journal, a finite flush budget and measured deadline. The earlier
  one-slot sentence does **not** cover this. Measure the installation
  gate, memory headroom, transfer and reset margin first. Neither
  the nonce kernel nor this virtio installer authorizes a phone install.

## S4 power cuts and fallback

[Harness](../../workspace/public/src/platform/base_v2/diskroot/slots/cuts.py)
and [test service](../../workspace/public/src/platform/base_v2/diskroot/slots/service.sh).
The clean control used the previously retained arm64 tree 2.2.1-1
package, SHA-256
`5cbe57d830e015571ee86d8b64177978371fca0c5c4ce555ba40c129ee9b87a0`.
A local APT transaction took 2.851 s. It survived reboot on A, ran the
executable and passed dpkg audit. B still lacked tree. Initial fixtures
needed corrected virtio enumeration and an _apt-readable package.
The control's forced poweroff after sync also required journal recovery.

**50 actual abrupt VM stops during apt-get install.** Independent fresh
copies, server kernel, ARM64 TCG, writeback virtio block, 4 KiB logical
blocks. Seed 20261224, randomized delays of 0.019–2.271 s after start
or dpkg progress events, stratified across preparation, unpack and
configuration. Killed QEMU before the end marker each time. All 50
needed journal replay. On each disconnected disposable disk
`e2fsck -p` returned 0, then `e2fsck -fn` completed all passes without
error. All 50 subsequently booted installed PID 1 RO and ran the probe.

| dpkg state after fsck | Count | Executable present | Audit |
|---|---:|---:|---|
| Absent | 11 | 0 | Clean |
| Half installed | 6 | 1 | Dirty |
| Unpacked | 18 | 18 | Dirty |
| Half configured | 2 | 2 | Dirty |
| Installed | 13 | 13 | Clean |

**Contradicted.** Successful boot, a clean journal or even an executable
on disk does not establish a completed install. Twenty-six had unfinished
dpkg state. Eleven more lacked the desired package. Even an installed
state after a lost receipt cannot retroactively prove release. These
are biased failure samples, not probabilities. QEMU exit loses guest
state but preserves the host cache. This suite tests Linux crash
consistency separately from the PCI UFS test. It cannot model volatile
controller loss, torn NAND programming, firmware mapping or a wedged LU.
The real install path still needs its own barrier and return tests.

Private `diskroot2/slots` holds results.jsonl, per-case logs, fsck and
boot evidence. The 50 post-check disks are retained in a sparse archive
`interrupted.tar.zst`, compared before removing scratch duplicates.
See [ext4 journaling](https://docs.kernel.org/filesystems/ext4/journal.html),
[mount options](https://docs.kernel.org/admin-guide/ext4.html) and
[Debian dpkg](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).
Compared with local mount code, the retained dpkg and these 50 tests.

**Boot design.** RAM PID 1 first establishes the watchdog, diagnostics,
contact, power monitoring and rescue service. Mount only verified clean
ext4 RO noload. Validate the selected slot's manifest, dpkg audit, exact
package and executable and a service probe before promotion. The
[supervised prototype](../../workspace/public/src/platform/base_v2/diskroot/slots/supervised.c)
kept RAM PID 1 and ran the disk child in a private mount namespace.
It accepted the complete A, fell back automatically to RAM on incomplete
and absent-package A, and accepted explicitly selected original B on the
same post-crash filesystem as incomplete A. The VM signals rescue, checks
RAM is still in control and powers off. Production must keep the RAM
service running and bound the entire child group. A blocked kernel I/O
can still prevent software fallback. Retain the independent physical
return and a storage-disabled RAM AP.

For normal work mount the whole selected tree with /var/lib/dpkg and
/var/lib/apt together. Use separate tmpfs /run and /tmp and minimal
private /dev, /proc and /sys views. Keep block control, host keys,
watchdog, kernel and network ownership in RAM. Leave at least 10 GiB
unreserved and 100,000 inodes after the estimated work including both
slots, package downloads and rollback. These are proposed headroom
figures. Enforce the smaller approved transaction cap independently.
Use data=ordered, barrier=1, nodiscard, errors=remount-ro and noinit_itable.
Stop taking jobs at least 10 minutes before six hours. Budget for the
longest accepted job, stop services, reap descendants, syncfs, ordinary
unmount in reverse order, exclusive reopen, checked flush, RO reset and
clean reread before the existing return. No lazy detach or delayed
guardian. On a dirty disk stay in RAM. Automatic preen was **VM only**.
Future separately authorized offline repair may preen once, require
status 0 or 1 and a clean full check, then revalidate the selected tree.
Any other result or incomplete transaction stays in rescue. No automatic
dpkg repair, selector write, reset loop or reinstall.

## S4 package access and server5 merge

Use S4 as the first combined build **after** station compatibility.
I checked the read-only honey server5 snapshot against AP
`01ca0312a9295611f4c98952f3c2ffcf37b04d575df96e3ce5382a7d6205e4c5`.
Its Image and DTB match S1. Its six-hour study, 721 samples, expiry and
degraded-contact rules differ. The honey image report still holds it for
station changes, including armed finish, USB continuation and duration
classification. The unchanged runner here promotes a confirmed outcome
to HEALTHY_30M. Do not relabel a six-hour run. The 21,706,652-byte
compressed RAM leaves 2,324,580 bytes under that build's ceiling.
Measure again with SD, UFS, policy and supervisor included. Keep S2 and
S3 separate from this change.

[Policy generator](../../workspace/public/src/platform/base_v2/diskroot/slots/policy.py)
and [disk probe](../../workspace/public/src/platform/base_v2/diskroot/slots/probe.sh)
used the actual server5 filter, libraries and limit module under QEMU.
Omitting nft_limit first failed closed. Restoring it allowed the whole
transaction. The final four boots passed without APT warnings. They
verified keyring, CA file, sqv, _apt UID, policy and the three expected
InRelease URIs in print-only mode. There was no NIC or live fetch.

* Retain all default drops. Only _apt to one bound station proxy port
  gets a timed 300 s egress set with restricted replies. In production
  insert the element at fetch start and delete it at finish. No direct
  guest DNS, HTTP or broad HTTPS. The proposed CONNECT proxy alone
  resolves deb.debian.org, restricts CONNECT and TLS name to that host
  on port 443, rejects private destinations and all other names and
  ports. The proxy and live denial tests are still outstanding. A
  destination address shared by a CDN cannot prove a hostname.
* Require authenticated operator UTC before fetch. Enforce TLS CA and
  hostname, Debian archive keyring, valid signed metadata, date and
  expiry checks, disabled redirects and SRV discovery, no insecure
  fallback. Use trixie, trixie-updates and trixie-security main for
  arm64. Compare [Debian CDN](https://deb.debian.org/index.html),
  [HTTPS transport](https://manpages.debian.org/trixie/apt/apt-transport-https.1.en.html),
  [source options](https://manpages.debian.org/trixie/apt/sources.list.5.en.html)
  and [archive trust](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html)
  against the retained APT 3.0.3. The 50 cuts used a pinned local deb.
  Signature validation of a fresh repository was outside this test.
* Keep periodic jobs off and unattended-upgrades absent. Enforce the
  preferences and exact simulated package plan from RAM. Reject kernel,
  firmware, bootloader, initramfs, init replacement and unexpected
  packages, removals or upgrades. Require only tree at the reviewed
  version. Bind the provided exit-101 helper as /usr/sbin/policy-rc.d
  during installation, isolate service control sockets and restart only
  approved services explicitly via the supervisor. [invoke-rc.d](https://manpages.debian.org/trixie/init-system-helpers/invoke-rc.d.8.en.html)
  was compared to the backup's absent local policy. A helper alone
  cannot constrain arbitrary maintainer scripts. Test these bindings,
  exact archive verification, timeouts and one cold readback before
  considering S4 ready.

## Useful later

* [Linux-next lane-clock correction f07317a8](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/f07317a8d57f382ec505597816271dd72ffa20c7)
  and [downstream 17d718ca](https://android.googlesource.com/kernel/msm.git/%2B/17d718ca1528f48b1853585fef11359aa899dae1/drivers/scsi/ufs/ufs-qcom.c).
  Local 7.2.11 still uses bulk clock handling. Compare vendor lane and
  reference clock ordering separately before enabling runtime PM.
* [SM8450 common DTS 29d66b39](https://android.googlesource.com/kernel/common/%2B/29d66b3902962d0a89408abaf6d24a3df5eef518/arch/arm64/boot/dts/qcom/sm8450.dtsi),
  [S22 r0q proposal](https://marc.info/?l=devicetree&m=175833276321428&w=3)
  and [Tab S8 port](https://github.com/kubierend/sm-x700-linux).
  Compared to the g0q handover, never used as regulator or persistence
  evidence. The [S20, S20 FE, Note20, Tab S7 and S8+ comparison](S22PLUS_DISKROOT_H0_2026-12-24.md#external-evidence)
  includes LineageOS and the vendor-kernel distinction. Fresh searches
  yielded no independent counterpart to the g0q power-loss test.
* [Arm errata](https://docs.kernel.org/arch/arm64/silicon-errata.html)
  and [Asahi platform quirks](https://asahilinux.org/docs/platform/quirks/).
  The S1 comparison checked enabled workarounds and RAM boot staging.
  Neither establishes the CPU revision or a cause for a storage hang.

## Traps seen elsewhere

* [postmarketOS, 2024-06-18](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/5238/reports)
  keeps filesystem checks ahead of RW. [Droidian](https://docs.droidian.org/docs/tips/)
  has an additional root image to check and resize.
  [Mobian, 2021-03-17](https://blog.mobian.org/posts/2021/03/17/update-2021-03-17/)
  reports kernel update space pressure. Compared to our directory layout
  and kernel exclusion only. No other handset was tested.
* The [UFS DBD issue, 2019-11-13](https://lkml.iu.edu/1911.1/06438.html)
  could conceal write cache support. S1 shows WCE and FUA, but only the
  VM demonstrated actual flush submission here. Lore searches were
  complemented by indexed patch mirrors. No device-specific power-loss
  guarantee or applicable new silicon erratum was established.
* [ML069](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md)
  needed journal replay despite readable files. [Prior APT work](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md)
  found an installed service after losing release. [Lean evidence](S22PLUS_LEAN_RUNS_2026-12-23.md)
  separates contact loss, Android closure and guest outcome. Preserve
  those distinctions even if the displayed service is healthy.
