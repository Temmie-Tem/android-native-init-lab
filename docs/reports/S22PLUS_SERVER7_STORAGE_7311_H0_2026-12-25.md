# S22+ FYG8 · server7 storage on Linux 7.3.11 · H0 · 2026-12-25

**Read-only candidate ready for review. Retain the 7.2.11 write baseline.** No device action, import into main, live pin change or storage approval.
Baseline [run 35](S22PLUS_LEAN_RUNS_2026-12-23.md#run-35-server7-a-separate-debian-on-the-phones-own-disk) server7-30. Second-image study via `git show s22-diskroot-20261224:docs/reports/S22PLUS_SERVER7_SECOND_H0_2026-12-25.md`.
At `d7f3e9f104` the second branch changes the loader label, enrollment and user space. Its gate generator, lease header, window and block limits match. These tests cover run 35's route. They do not qualify the second-image migration or a writable AP.

## Operator handoff

Private output directories below are relative to `workspace/private/outputs`.
* `diskroot-cold73` · AP SHA-256 `8cda3ec23f8b1ab2a18a407c2e9abab9ef812f900f44ec197f87f419d7af71cd`. One BOOT member. No storage field.
* `s22plus-server7-73-inputs` · [bundle.py](../../workspace/public/src/mainline/kernel73_h0/s22/storage73/bundle.py) verifies 41 hashes and returns the 21 exact board members in `board_inputs(directory)`. The role map comes from the previous AP. Manifest `d79150ab18a9…`, role map `c9da61a16d2b…`. Keep the whole bundle together.
* Image `2f5167dff3a58a8a04878f40b767d0aa69455b5a8a1131a1cedbc5f5862a762d`, config `6b99af54a9302c658c30b8bfe230f5a93997f739266c4edb79d6d4dfe291d7bb`.
* Leased `modules/board.ko` `c7f534aa832de5aae201148400a5d93a58bc35d9934def22c149c8314fed6abc`. Only `cold.ko` goes in the first image. Keep `modules/pci.ko` and `vm/` off the phone.
* First run requires independent review of affected protection and return paths before use, then an **attended BOOT-only lean run**. Import under a fresh name, have the PC perform normal admission, keep the cable connected and observe Download, original BOOT restore and Android health. No shell work. 1,800 s service, 3,400 s return budget. This is the cold-b short profile. The [armed-shutdown verifier](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py) requires 1,800 s on hardware.
* Verify the closed run with `python3 -B observations.py cold RUN`. Require signed cold v3, matching original nonce and three Debian fingerprints, stable pre/post map, no writes or flushes and confirmed release. Do not compare the map with run 25 after later installs. Missing or conflicting proof, a dirty volume or changed identity means **hold**. No replay, repair or retry from this image.
* A later writer needs separate matching review, an operator storage grant, exact task scope and limits, and new writable-image qualification. No cut, away, hands-off or reset authority follows. Keep the server7 seal, timing and kernel pins unchanged until then.

## Confirmed on the baseline phone

Replayed signed station and storage records from runs 27, 29 and 35 with [observations.py](../../workspace/public/src/mainline/kernel73_h0/s22/storage73/observations.py). Times are kernel seconds from run 35.
* Overlay 91.168, rails 91.173, host 91.186, LU0 91.237, partitions 91.291, first RO 91.381 (213 ms after overlay). Cache enabled, DPO/FUA. Ordered RW 107.442, unmount 1781.884, three RO checks ending 1781.948. Normal timer finish 1871.965.
* Signed open +46.282 s, window 1,674.466 s, 1,036 writes, 108,845 blocks, 142 flushes. Seven steps, RO bits 7/4/7, 8,772 SCSI reads, 18 management accepts, seven refusals, no failed/pending/denied data I/O. Run 27 cold gave 274 reads, 18/6 management and zero writes/flushes.
* **The claim that the chip refused the attributes is contradicted.** `ufshcd_issue_dev_cmd` returns EACCES before `blk_execute_rq`. Replayed all ten WRITE ATTRIBUTE tuples through both compiled predicates, with positive read controls. Index 0 throughout. At 91.228 IDN 13 (exception events) ×3, 91.231 IDN 3 (active ICC) ×3, 101.353 IDN 15 (elapsed seconds) ×1, then 1872.134 IDN 13 ×3 **after** the snapshot. The chip never got these requests.
* **Plausible** · The shutdown START STOP error (mode 3, result 402, sense 5/20/00) also fits the local deny path. No fixed refusal count or exact timing test.
* [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md) measured HS-G4 B, fast, two lanes each way, zero PA/DL/startup/reset errors. Run 35 lacks that sample. Reaching systemd cannot establish the negotiated gear.

## What was ported

The original modules reproduced byte for byte using the retained 7.2 headers and the original header warning paths. The new generator applies each local delta without fuzz to 7.3.11. Only context at the management timeout changed. Kbuild adds the PHY include directory. No gate or limit was dropped.
* Same DTB `5212c760db37…`, same embedded overlay `df7df82b8841…`. Enable the SM8450 QMP UFS PHY and host after admission. PHY uses L5B / L6B, VCC L7B 2.504 V up to 1.10 A, VCCQ and HBA L9B 1.200 V, VCCQ up to 1.20 A. Preserve the S12B dependency. VCCQ2 absent, upstream assumes enabled. No new vote or forced gear.
* Start at uptime ≥60 s with eight seconds left strictly before 525 s. Bind the OF host then LU0, hold software RO, verify both GPTs and 62,305,280 × 4 KiB geometry. Entry 41 spans LBAs 12,115,456–62,305,023 inclusive. The media-read gate also admits GPT blocks 0–5 and 62,305,271–62,305,279. Leave clock gating/scaling, auto-hibernate, runtime autosuspend, write booster, auto BKOPS suspend, crypto and TX EQ off. Keep W-LU RPM forbidden.
* For writes require conventional UTRL, live RAM owner, one window, exact queue/partition/bio, no retry, free tag 0–31, matching direction and byte count. Test and account under the lock through the doorbell. Only LU0 WRITE(10/16), optional FUA, whole nonempty extent, or zero-argument LU0 SYNCHRONIZE CACHE(10/16). Block late, wrong-LU, wrong-partition, crossed bounds, MCQ and unclassified writes. Error paths stop admission. A bypassed completion stays uncertain.
* Same 524,288 × 4 KiB and 16,384 flush ceilings, 1,800 s hard cap, 12 s freshness, 180 s lease, 45 s renewals, 35 s drain. Withdrawal never reopens. Require sync, unmount, flush, RO readback, release and zero pending/failed/denied. Stop the transfer and task lists and disable HCE before SMMU teardown. Failure to resume or quiesce within the disable poll (1 s) parks with reset asserted where available.
* Wire fields and policy differ. [SBC transfer lengths, T10 03-348r1](https://www.t10.org/ftp/t10/document.03/03-348r1.pdf) use 16/32 bits, including zero, for WRITE(10/16). The lab requires 1–65,535 or 1–4,294,967,295 respectively before checking extent, remaining budget and transfer bytes. Checked both CDB decoders against source, not a device limit. Query opcode/IDN/index are bytes, not permission to set any attribute. Only NOP, descriptor/attribute/flag reads and volatile fDeviceInit with no payload pass. GOOD plus sense is legal. Check result and residual as in the [S3 device audit](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md). No gauge, charger, temperature or watchdog policy change.

## Confirmed source differences

Compared the actual two release trees, including headers and the generated composite. Links below identify corroborating changes checked against local source on 2026-12-25. None establishes a new hardware result.
* Image 44,308,992 → 45,255,168 bytes. 116 expanded config differences, no change to 4 KiB pages, HZ 250, SCSI, built-in ext4/JBD2 or external SD/UFS. Against server5-73 restored CFS_BANDWIDTH and NFT_CONNLIMIT, selecting GROUP_SCHED_BANDWIDTH and NETFILTER_CONNCOUNT. Rebuilt all modules, verified ELF, release, WREG2 literal, roles and symbol closure.
* ufshcd reserves a separate aligned management command descriptor, recalculates offsets/PRDT and RTT limits, handles RPM failures and AH8 errors and centralizes [outstanding-tag completion, Oct 20](https://lists.openwall.net/linux-kernel/2026/10/20/815). Keep [ms→ticks, Oct 25](https://lists.openwall.net/linux-kernel/2026/10/25/36). Default query 1,500 ticks → 375, NOP 50 → 13 at HZ 250. These are request budgets, not observed wall deadlines.
* ufs-qcom [restores startup mode on controller v6.2+, linux-next a3756f53](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/a3756f53baf1830c65149cfcb81cb96360976cf3), caches ESI, changes scaling differential 5→65 and FOM recovery. No established benefit here. Failed power change passes NULL, guarded by Qualcomm. Platform TX EQ and G6 precode parsing has no new property here. [Hawi PHY, August 2026](https://lists.infradead.org/pipermail/linux-phy/2026-August/034174.html) adds v7 tables. SM8450's SM8350 G4 tables are unchanged.
* SCSI changes host-state access and scan locking, [request cleanup, ef6c90a5](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/%2B/ef6c90a59d5ca5d2cb3ec02b11b65b3407d36a23), passthrough checks and sense→sense_key. SD changes remove-time PM/dead disk handling. No new command exception.
* ext4 changes writeback waiting in fsync, extent conversion, page I/O, xattrs and recovery teardown. JBD2 checks errors on [commit b8e62a68](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/b8e62a68c59fc6171c51e919beff5dff6e473f4e) and [checkpoint 40b2a37f](https://code.danielnagel.at/github-mirror/linux/commit/40b2a37f9a7e2264e7f62949ea5b27020a0eacb3) flush paths. Expect aborts on previously ignored errors. External journals, fast commit and orphan files are outside this layout.

## Paired ARM64 QEMU

Same verified S3 install on disposable sparse copies. No network outside the guest. One VM at a time under vm7.lock, up to 1,536 MiB. OS power loss is simulated by a watchdog or killing QEMU at a marked step. The host page cache can survive. Neither method proves NAND persistence or simulates UFS electrical loss.

| Observation | 7.2.11 | 7.3.11 |
| --- | ---: | ---: |
| S1/S2 two-LU command cases | 24/24 | 24/24 |
| Synthetic transaction, commands / 4K blocks / flushes | 22 / 22 / 9 | 22 / 22 / 9 |
| Cold v3 worker on populated S3, reads / writes / flushes | 186 / 0 / 0 | 185 / 0 / 0 |
| Leased C creation, blocks / flushes | 57,182 / 25 | 57,390 / 26 |
| Watchdog cut during unpack, recovery blocks / flushes | 25,046 / 99 | 23,537 / 99 |
| Return lateness / drain headroom, ms | 0 / 7,787 | 27 / 7,717 |
| RO refusals, media unchanged | 10/10 | 10/10 |
| Station SSH, sudo, TLS apt, blocks / flushes | 108,207 / 137 | 108,129 / 136 |
| Authenticated resume, blocks / flushes | 121 / 18 | 121 / 19 |
| Heat close idle / dpkg active, ms (10,000 limit) | 3,265 / 3,748 | 3,161 / 3,226 |
| Permit withdrawal before admission / idle / apt | 3/3 | 3/3 |
| Silent host, ms left at verified close | 31,815 | 31,826 |
| Publication interruptions with two subsequent boots | 21/21 | 21/21 |

* Command transcripts match exactly. S1/S2 uses the standalone PCI adapters for injection. Both reject changed disk and partition identifiers, bad CRC, dirty journal, crossed end, GPT write, whole-disk alias into the allowed extent, LU1, UNMAP, WRITE BUFFER and stopped admission. Trace checks cover actual requests and backend writes. These adapters alone cannot prove leased admission.
* Server7 uses the leased PCI twin. Synthetic receipts derived from run 29 passed at each ceiling and failed one above. Both watchdogs reset their guest (QMP events). Recovery proved journal replay, saved home and packages, unchanged A/B status, RO fsck, restart, OOM pressure and timed RAM return. Closed cases show zero pending and denied I/O. This cold resume used one additional flush and one recovery returned 27 ms later. Busy heat close also used 296 versus 275 flushes. All fit the same limits. These are single observations.
* A mismatched model UUID correctly stopped before writes. The original model initramfs supplied the matching GPT/UUID/nonce.
* **Baseline test defect** · The simulated second cut checked its spent marker only after RW mount. The byte-equality test caught that change. [VM-only fix](../../workspace/public/src/platform/base_v2/home_server/working.inc) checks inside the authenticated live generation on the RO pass, keeps exclusive creation, and reports `exists measured=1 limit=0`. Neither phone writer nor cold reader contains this test.
* Withdrawal froze commands at 0 / 1,056 / 1,259 on 7.2 and 0 / 1,053 / 1,314 on 7.3 (before / idle / apt). Emergency withdrawal leaves release unverified. On silence both drained before a single lease expired, RAM still alive.
* Cut points covered generation creation, partial copy, syncs, renames, enrollment, selector and final publication. **Both versions replayed on all 21 first boots and zero second boots.** At the first 20 cuts, even straight after the final rename, the worker created a fresh generation. After the parent fsync it reused the published generation. All second boots reused it. Two historical controls per kernel stopped at missing selector / missing operator. Keep the parent fsync.
* Loader and test receipts remain under `workspace/private/scratch/ufs73` and `workspace/private/home-server`. Both deliveries, retained source, logs and receipts total about 208 MiB. No VM disks or kernel object trees remain.
* Loader tests passed 20 cases and 1,051 aligned copies. QEMU admitted EL1 and EL2 and rejected EL3. Two packings matched. The isolated importer and archived station preflight passed. Compared all 701 cold-b archive members, including modes and owners. Only 15 modules and five fresh station identity files differ. Same signed-result worker and nonce. No lease endpoint, writer, PCI fixture or virtual watchdog in the cold AP.

## Reproduction and remaining uncertainty

Use [storage73](../../workspace/public/src/mainline/kernel73_h0/s22/storage73/) from a clean private staging area, with the existing 7.3 port seed and read-only donors. Keep an empty output location for new builds. Use `python3 -B` for Python.
1. `fixtures.py`, `bash kernel.sh` (takes kbuild.lock), then `reference.py`. Drop the private object tree when modules and pins are exported. The inherited bridge helper invoked `-j6` once. The wrapper now caps it at `-j4`.
2. For 72 then 73 use `bash matrix.sh VERSION core`, then heat (normal priority), lease and publication. Remove each completed disposable disk before switching versions. `cold_vm.py` uses the PCI read path on the retained seed. `results.py` replays both sides. Keep QEMU serialized and stage packaging separately.
3. For cold use `cold.py board prepare loader`, `bash entry.sh`, `cold.py package`, `audit73.py` and `import_test.py`. `bundle.py DIRECTORY` checks the manifest and board roles. Header diagnostic paths affect hashes. Never silently repin a rebuild.
4. **Unproved on 7.3.11** — live rail settling, negotiated link, clocks and PHY resets, DMA and IOMMU teardown, actual flush durability, battery and heat response, radio, Download and Android health. QEMU uses PCI and artificial identities. The signed cold record proves data-path and release fields only. Measure gear separately.

## Useful later

* Checked 2026-12-25 against local source and run 35. [S22 r0q UFS patch, Oct 2025](https://lkml.iu.edu/2510.1/05925.html), [Android common UFS](https://android.googlesource.com/kernel/common/%2B/refs/heads/android-mainline/drivers/ufs/host/ufs-qcom.c) and [query definitions](https://code.googlesource.com/linux/torvalds/linux/%2B/refs/heads/master/include/ufs/ufs.h). r0q supplies VCCQ2. Do not copy that rail. No applicable public FYG8 erratum established.
* Leads checked online 2026-12-25 only. [SM8250 S20 FE / S20 / Note20 / Tab S7 family split](https://lists.openwall.net/linux-kernel/2025/09/05/1791), [LineageOS r8q](https://lineage-wiki.mainlining.org/devices/r8q/variant2/), [S22 postmarketOS](https://github.com/cammo1997/SM-S901E-Linux-Part-Working) and [Tab S8+](https://github.com/aaronsb/sm-x800-linux). No settings transferred.
* Before sustained writes check actual [BKOPS status and exception handling](S22PLUS_DISKROOT_S2_H0_2026-12-24.md) across resets. Clearing a Linux capability does not establish the device’s maintenance state. Preserve the [ML054](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) lesson that a CFG1 readback alone cannot establish link failure.

## Traps seen elsewhere

* [ext4 documentation](https://docs.kernel.org/admin-guide/ext4.html), checked 2026-12-25 against both kernels and the worker. RO alone can replay. Keep RO plus noload and dirty-volume refusal. A change in query count alone must not veto a clean read.
* [Asahi boot dependencies](https://asahilinux.org/docs/platform/quirks/), checked online 2026-12-25 only. Audit the packed archive. Run 35's resolver permissions already differed from its synthetic fixture. Preserve the [S2b](S22PLUS_DISKROOT_S2B_H0_2026-12-24.md) distinction between driver protection and the owned software RO hold.
