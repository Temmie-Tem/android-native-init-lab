# S22+ FYG8 server7-cut · attended recovery design · 25 December 2026

**HOLD at design. No cut AP, import, phone run or new VM trial.** At `daf1ee5f0d` no existing mechanism meets [revision 176, Damage prevention](../operations/S22PLUS_LEAN_CONTRACT.md#damage-prevention) while retaining the reviewed gates.

> Require attended recovery with that code on this phone without PC help after power loss or a watchdog reset mid-write.

> An ordinary writable start may replay the internal ext4 journal only through the kernel's
> own mount inside the reviewed gate and its ceilings. Away replay requires the same code to
> have replayed it and started a working disk system at least once in that attended phone test.

## Operator decision

Keep [server7-30](S22PLUS_SERVER7_IMAGE_H0_2026-12-24.md) for its first ordinary attended run. Its scope expressly excludes reset tests. BOOT alone grants no storage. No action or approval for a cut now.

**Target one dual-mode BOOT image, two attended runs.** Prove ordinary C operation, clean close and hands-off return on the exact reviewed code first. Then interrupt once and have that same installed image restart once into its ordinary recovery path **before** Download, stock restoration or any PC answer. The PC may observe and later restore BOOT. No second transfer between the two boots. No extra time.

**Consent count.** Recommend two operator decisions, one for ordinary writes and one explicitly accepting the reset and exact cut workload. No prompt per reboot. One attended grant could cover both if both tasks declare the identical combined scope and caps. The current [scope](../../workspace/public/src/platform/base_v2/home_server/profiles.py#L40) cannot.

Away use separately needs `away=true`, all exclusions cleared, independent storage PASS_GO and matching clean `hands_off` evidence. Match named kernel/ext4, UFS, gate, writer and close hashes across review, image and run. Requalify changed code.

Keep the 1,800 s deadline from first promotion and every earlier stop. Though the restarted part may have one run's ceilings, budget both parts together at 524,288 written 4 KiB blocks and 16,384 flushes. Reserve recovery capacity before arming. Total elapsed time is unknown. Stay awake at home with physical Download access through Android health.

## Why today's paths fail

| Candidate | Decisive evidence and worst outcome |
|---|---|
| Pull charger or data cable | Battery can sustain operation. Lost observation or lease expiry is possible. No controlled electrical cut or autonomous cold return is proved. Never provoke depletion or a thermal trip. |
| Operator stop, timed return, lease silence | These drain. Silence closed C 32.003 s before expiry in the retained repeat. A failed close can leave dirty ext4, with no proof of a qualifying reset. |
| Withdraw during I/O | Emergency denial froze submissions in the synthetic apt and idle cases. In-flight I/O can remain uncertain. No clean proof, no permission to continue, no reset evidence. |
| Panic, ordinary restart, process death | [Run 2](S22PLUS_LEAN_RUNS_2026-12-23.md#run-2-one-deliberate-kernel-panic) re-entered BOOT, failed admission at 40.867 s and reached Download. A container death can leave the filesystem mounted. Neither proves a bite. Upload, a loop or manual recovery remain possible. |
| Stop feeding | The sealed RAM guardian and storage worker both reject a 15 s feed gap. The [W12](S22PLUS_W12_LIFECYCLE_2026-12-13.md) timer is 32 s. Download or closure can win first. A late bite may interrupt shutdown. |
| Reuse [stall1](S22PLUS_RESTART_TRIALS_H0_2026-12-24.md) | Different RAM-only 7.3.11 stack, no UFS writer. Its special 38 s guard and late Download inhibition change return behavior. A missing bite can strand the operator. Restart1 is a plain restart. Neither trial's live state was consulted. |
| Cut AP then ordinary AP via PC | Two APs, two scopes and two departures. Even perfect replay after the second transfer would depend on PC help. Android health alone cannot establish recovery. |

**Even a genuine bite would strand C.** [consume_route](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py#L429) spends the sole route before replying. The board needs it before activation and storage.
[lease.py](../../workspace/public/src/platform/base_v2/home_server/lease.py#L48) pins one owner and boot. [permit.py](../../workspace/public/src/platform/base_v2/home_server/permit.py#L17) checks a fresh challenge. The RAM mailbox disappears and BOOTTIME restarts. A 180 s lease renewed every 45 s with 12 s freshness cannot cross this reset. The worker already waits 30 s after promotion and can need a fresh renewal even on an ordinary boot.

[Admission](../../workspace/public/src/platform/base_v2/home_server/storage.py#L57) needs the permit before journal replay. A marker on dirty ext4 cannot authorize its own mount. UTC alone proves no remaining consent. Killing the manager cannot reset the single-use window.
[The packager](../../workspace/public/src/platform/base_v2/home_server/phone.py#L139) admits job 6 only. The [board](../../workspace/public/src/platform/base_v2/home_server/board_runtime.inc#L101) refuses `S7_CUT` as `cut_unqualified`. There is no station switch to turn on.

The [runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py#L475) can hold one owner through disconnect, restore once and verify health. NO_PROOF or BOTH_LOST cannot attest a restart. On danger isolate power. On ambiguity keep that owner pending, reserved recovery only. Never retry uncertain effects.

## Confirmed locally

Read the retained ordinary AP `527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c` in memory. These SHA-256s identify the baseline only. No current code runs the proposed cut.

| Component | SHA-256 |
|---|---|
| Linux 7.2.11 with built-in ext4 and JBD2 | `9dcea78f01c8cf57a5cab1d6a8b4313516cfbc0b258c6421f8f3272451edeb42` |
| UFS driver including submission gate | `c47aa3fab632277e4b07d9d2980b219bfca21695d7e851d78ab5b72fc311b42b` |
| RAM init including writer and close | `c4d62d7ab264572f7c7fc3b8bce8b4d8a698ccfc6c8e2fa13187e5865d54d224` |
| C manager | `3456104938810e84ab54d23c7cac101fae90085f73d7de4ddc77155bfa722c7a` |

Matched the 855-member archive, retained 1,800.023 s VM log and eight station, heat and consent log hashes. The normal VM used 59,302 blocks and 116 flushes. Its [adapter](../../workspace/public/src/platform/base_v2/home_server/sealed_boot.py) replaces init, supplies sensor and permit peers and starts on fresh media. The 21 publication cuts tested C creation, separately.

**Containment argument for guest submissions.** [Binding](../../workspace/public/src/platform/base_v2/diskroot/draft.py#L19) fixes the handed-over HBA and LU0. [Window](../../workspace/public/src/platform/base_v2/diskroot/window.inc#L38) pins the physical disk, queue, live partition object 41, capacity, length, block size and both GPT digests. No by-name substitution. MCQ writes are disabled.

Before the doorbell, under the submission lock, [s2_ring](../../workspace/public/src/platform/base_v2/diskroot/window.inc#L187) rechecks owner, object, queue, LU, bio, tag, direction, lease, counters and composed command. [l2_admit](../../workspace/public/src/platform/base_v2/l2/gate.h#L32) admits only WRITE(10/16) with exact byte count and the [fixed range](../../workspace/public/src/mainline/s22plus_ufs_upstream_h0/g0q_ufs_gate.h#L81).
For 4 KiB LBA L and count N require 12,115,456 ≤ L ≤ 62,305,023 and 1 ≤ N ≤ 62,305,023 − L + 1. This subtraction avoids integer wrap. Only zero-payload LU0 SYNCHRONIZE CACHE flushes pass. No other LU writes, discard, firmware writes or GPT changes.

[Earlier virtual UFS negatives](S22PLUS_DISKROOT_H0_2026-12-24.md) covered wrong disk, remap, cross-end, whole-disk bio, LU1, GPT, discard, firmware and timeout. The eight model receipts record unchanged exterior bytes. No cut-path proof exists. A whole-LU flush can persist prior cached data. The gate cannot guarantee controller behavior on electrical loss or preserve A/B against shared filesystem damage.

## Missing capabilities and proposed proof

Verify A and B against their closed manifests without writing. [Run 31](S22PLUS_LEAN_RUNS_2026-12-23.md#run-31-server6-short-first-debian-from-the-phones-own-disk-ended-by-our-heat-limit) used B as a discarded trial. [The writer](../../workspace/public/src/platform/base_v2/home_server/working.inc#L1) does not certify B. Never refresh B as part of this test.

1. Independently qualify an attributable watchdog expiry **during** outstanding writes with all stop and return protections intact, or a controlled power-loss mechanism with proved autonomous return. Require independent reset cause, boot transition and correlated live I/O evidence. A scheduled reset or lost console is insufficient. [W3](S22PLUS_W3_USB_2026-12-13.md) did not resolve reset cause.
2. Establish an independently reviewed, one-use local continuation authority available before journal replay. Bind the handset, image, C generation, run and new boot. Enforce the original deadline, budgets, revocation and attendance across reset. No second station decision, self-issued permit, deadline restart or assumed persistent RAM. [The standalone counter](S22PLUS_STANDALONE_H0_2026-12-24.md) has no such trust anchor. If unavailable, stay in RAM and return.
3. Keep the ordinary path free of automatic faults. Only an explicitly armed first boot with existing verified C may create a fresh C-only test directory. Durably spend the cut before interruption and spend the restart before replay. Missing, torn, duplicate, already consumed or uncertain state never triggers a cut. A second crash or torn debit means RAM only, with no cleanup or retry.
4. Proposed load in `C/var/lib/server7-cut/` uses four 64 KiB regular files and a separate tail capped at 256 × 64 KiB. Derive each block from a sealed test vector, run challenge, file and index. Bind expected lengths and hashes independently of C. Fsync the four files, their directory and its parent. Record success before starting the unsynced tail. Stop at the live budget or deadline. If it finishes before interruption, record a missed cut.
5. After reset recheck all identities, both GPTs, volume, features, internal journal map, CRC, error flags and live authority. Only the gated ordered ext4 mount may replay, with barriers and no discard. Require authenticated kernel evidence of successful replay of committed work, no errors, RW mount, the same C selector and operator record, and intact known files **before** starting services. RECOVER alone or an empty journal earns no replay credit. No fresh C creation. Keep heat, charge, gauge, panel, watchdog and independent return live throughout.
6. Verify every synced byte and length. Report the tail's surviving complete records, short final record or missing suffix separately. Never count unsynced data as durable. Unexpected contents, failed mount, corruption, missing C, wrong selector, exhausted caps or inconclusive verification mean RAM and preserved evidence. Worst case is loss of C or the entire shared filesystem. No fsck, repair, flag clearing, reformat or retry.
7. Require local disk systemd, SSH, sudo and a fresh service response with no PC dependency. Stop cleanly, sync, unmount, flush exclusively, close the gate, prove no denied, pending or failed I/O and verify read-only. Preserve signed records for both boots and the interrupted interval. The [ordinary receipt](../../workspace/public/src/platform/base_v2/diskroot/slot_read.py#L32) alone lacks this chain. An unclosed run needs inspection and operator clearance in `checked_runs` before any new away write.

## Deferred whole-image VM matrix

Use the sealed payload with a member diff, one locked VM (≤2 GiB), disposable multi-LU UFS and no external NIC. Preserve media and original deadline across reset. Remove the simulated PC before reset and prove no second permit, power cycle by host or replacement initrd is needed.

The old [model](../../workspace/public/src/platform/base_v2/home_server/supervisor.c#L132) freezes the workload for an emulated PCI watchdog. Its [recovery script](../../workspace/public/src/platform/base_v2/home_server/inside.sh#L59) configures dpkg and fixes packages. Exclude both shortcuts from qualification.

Plan 96 seeded trials, 32 per row. Capture actual boundaries, reject missed injections and keep each failure. Per row use 16 watchdog trials and 16 offline cache-loss snapshots, each with a fresh clone. Only the automatic watchdog sequence can model autonomous recovery. Require QMP WATCHDOG followed by reset and a new boot on the same disk.

| Injection | Required distinction and worst case |
|---|---|
| File creation, sync, directory sync, tail | Only acknowledged durable files are mandatory. Earlier cuts can leave no durable name. Never arm again on ambiguity. |
| JBD2 descriptor, data, commit in flight, commit durable before checkpoint | Match journal mapping, transaction sequence and commit I/O submission versus completion. Drop volatile writes separately. Missing commit can discard the transaction. Bad replay means RAM. |
| Signed local apt install during unpack, status replacement and configuration | Identify actual I/O within the package phase. Use tree from the pinned Debian index. Expect a possible half-installed package or failed service. Preserve dpkg state and surface interruption. No automatic recovery configuration or fix-broken. |

For every trial check all backend offsets, CDBs, flush ordering and all LU bytes outside entry 41 against the pristine model, including holes and GPTs. Check A/B contents and metadata. Repeat wrong-disk, remap, wrong-boot, expiry, withdrawal, stale sensor, failed flush and second-reset negatives. Demand zero illicit submissions. Host process death alone leaves host caches alive.

## Real-device limits

Replayed 793 authenticated samples from [runs 28, 29 and 31](S22PLUS_LEAN_RUNS_2026-12-23.md) plus the separate 65,700 m°C terminal event. Route ages 40,711 / 40,105 / 40,821 ms fit the existing local [32,000, 85,000) ms policy. Runs 29 and 31 consumed 113,424/18 and 38,603/24 blocks/flushes respectively. No new handset checks. Timing limits are local policy.

Keep the [device audit](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit) and [S2b controls](S22PLUS_DISKROOT_S2B_H0_2026-12-24.md). Raw SOC spans unsigned 0–65,535 in 1/256 percent. Accept 25,603 and display saturated percent. GOOD can include sense. Distinguish disk, part0 and partition read-only holds. Do not treat one observed transfer size as a limit.

Ext4 error and recovery bits are independently clear/set. [P439](S22PLUS_JOURNAL_RECOVERY_P439_RUN_2026-10-20.md) had state 1, orphan 0, RECOVER 1→0 yet failed full admission. [P454](S22PLUS_JOURNAL_RECOVERY_P454_RUN_2026-10-23.md) used a separate strict writer. No same-code handset cut trace exists. Before implementation replay each proposed check against captured legal values and boundaries. Every refusal must retain boot, stage, check name, measured value, limit and errno, including unsampled state.

## Useful later

External pages checked 2026-12-25. Dates below are publication dates where known. No external result is handset proof.

* [JBD2](https://docs.kernel.org/filesystems/ext4/journal.html), [ext4 fields](https://docs.kernel.org/filesystems/ext4/super.html), [Linux-next flush and FUA](https://docs.kernel.org/next/block/writeback_cache_control.html) and [fsync, 2026-02-08](https://man7.org/linux/man-pages/man2/fsync.2.html). Confirmed against local 7.2.11 commit.c, recovery.c and the staged publication code. Require directory sync and a valid journal commit.
* [QMP watchdog events](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html) match lab.py. [Log writes](https://docs.kernel.org/admin-guide/device-mapper/log-writes.html) describes flush/FUA ordering for an offline model, untested here.
* [Gunyah patch, 2026-03-11](https://www.spinics.net/lists/kernel/msg6090597.html) programs equal bark and bite times, matching local gunyah_wdt.c. [Linux-next watchdog](https://docs.kernel.org/next/watchdog/watchdog-api.html) and local watchdog_dev.c show why closing can ping.
* [SM8450 UFS, 2021-12-09](https://lkml.iu.edu/2112.1/01652.html), [S22, 2025-09-19](https://lkml.iu.edu/2509.2/08090.html) and [S20 FE, 2025-08-15](https://www.spinics.net/lists/kernel/msg5807382.html) checked against local SoC and sibling DTS files. [Android Qualcomm host reset, f0d4324c](https://android.googlesource.com/kernel/common/%2B/f0d4324c86ecc122390e1e82764f751c64f4cb87/drivers/ufs/host/ufs-qcom.c) matches local host/PHY reset logic. None establishes phone reset provenance.

## Traps seen elsewhere

* **Plausible only.** [Asahi](https://asahilinux.org/docs/hw/soc/wdt/) inherits an armed timer. W12 observed disabled before open. [LineageOS S20 FE](https://lineageos.github.io/lineage_wiki/devices/r8q/variant1/) describes manual Download. No transfer to FYG8. Searches of lore, S20, Note20, Tab S7/S8, vendor sources and errata yielded no applicable guarantee.
* **Contradicted.** [Ext4](https://docs.kernel.org/admin-guide/ext4.html) can write on a read-only mount. Checked against local super.c and the guarded noload path. [postmarketOS, 2022-06-12](https://postmarketos.org/edge/2022/06/12/ppp-initramfs-not-found/) lost boot filesystem support in packaging. Different hardware, no local reproduction. Test the sealed archive.
