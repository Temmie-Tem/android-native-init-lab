# S22+ FYG8 · storage consent before away use · 24 December 2026

**Host proposal only. Away writes remain blocked.** [Revision 176](../operations/proposals/STORAGE_AWAY/apply.patch)
would make bounded file writes eligible for operator consent. The [runner change](../../workspace/public/src/scripts/revalidation/s22plus_lean.py)
in `aa9c2e87f6` checks the new fields. Neither supplies a reviewed delivery, consent,
a storage recovery result or a new way to restore BOOT. No AP or phone run is included.
See the [operator summary](../operations/proposals/STORAGE_AWAY/SUMMARY.md) and
[reasons](../operations/proposals/STORAGE_AWAY/REASONS.md).

## What the phone established

| [FYG8 lean runs](S22PLUS_LEAN_RUNS_2026-12-23.md) | Observed | Limit on inference |
| --- | --- | --- |
| 23–24 | Verified entry 41 read-only. The first write window ended with error 117 before RW mount. | [S2b](S22PLUS_DISKROOT_S2B_H0_2026-12-24.md) found two independent read-only controls on the board. The VM had modeled one. Missing samples cannot exclude a flush. |
| 25–27 | A 64-byte file cost 15 writes, 22 blocks and 10 flushes. Run 26 never reached the worker. Run 27 matched the file and map with zero writes or flushes. | The corrected run 26 account places the timeout before USB network opening. Healthy Android and no storage observation can coexist. |
| 28 | Six hours in RAM, 71 samples, no Wi-Fi drop, operator login with a runtime key. | The earlier 4 h 40 min account was interim. No disk persistence trial. |
| 29 | Created two trees with 691 writes, 113,424 blocks and 18 flushes. Read both back. | Same-boot readback gained a cold comparison only in run 31. The old installation stayed in place. |
| 30 | Thirty minutes on 7.3.11 with comparable RAM and network results. | No storage test. No transfer of storage qualification from 7.2.11. |
| 31 | Both trees matched. Disk ready at about 105 s. At 519.98 s the CPU hit 65,700 m°C against 65,000. The close drained 264 commands, 38,603 blocks and 24 flushes. | Trial B was discarded. A remained closed. No committed package, abrupt mid-write failure or proof of the proposed unattended path. |

[GOAL steps 1–4](../../GOAL.md#way-to-the-target) still separate heat control, retained package
and home changes, a PC-independent full system and away storage. The
[server6 rehearsal](S22PLUS_SERVER6_H0_2026-12-24.md) predates the physical results in parts.
Its modeled apt sessions and recovery cases do not close those steps. The [detached study](S22PLUS_DETACHED_SERVER_H0_2026-12-24.md)
is relevant to steps 5–6 only. No change here to Android restoration or to that study's hold.

## What the proposed check can decide

The [runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py) compares
`grant.storage` with `task.storage` before contacting a handset. Both must be present together
or both absent. The task declares the file operation and the actual image caps. It supplies
no permission. A storage declaration on a retained-image shortcut is not supported.
A task without a declaration cannot be treated as proof that an image is read-only.

| Input | Domain, enforcement and replay |
| --- | --- |
| Shape and scope | Grant keys are exactly `scope, blocks, flushes, end_unix, away`. Task keys are the first three. An exact nonblank scope identifies the allowed operation and files within entry 41. Parent target, session scope and optional AP binding still apply. Scope errors report mismatch without printing private text. |
| `blocks` and `flushes` | Strict positive JSON integers. Each task value must be at most its grant value. [RFC 8259 sections 3 and 6](https://www.rfc-editor.org/rfc/inline-errata/rfc8259.html) (December 2017) separates numbers from booleans and permits fractions. It prescribes no phone budget. Exact interoperable integers span −(2⁵³−1) to 2⁵³−1. Positivity, integer syntax and limits here are local policy. Tested equality, excess, zero, negative, boolean, string and float cases. |
| `end_unix` | Integer seconds, current time strictly below the field, field no later than the parent expiry. Both wall and monotonic deadlines apply to the existing return reserve and candidate admission. Expired, over-parent and insufficient-time cases were refused. There is no standard storage expiry or historical field to replay. |
| `away` | Literal JSON boolean. False excludes away. True preserves parent attendance, `hands_off`, AP and stop checks. In mixed mode integer 1 cannot assert presence. Changing false to numeric 0 at candidate intent suppressed that transfer and preserved restore. |
| Unchanged device inputs | No new battery, SCSI response, link speed or timing equality. S20+ [runs 31 and 35](S20PLUS_LEAN_RUNS_2026-12-23.md) reported 25,603 in 1/256 percent units and GOOD with 18 sense bytes. The [server6 device audit](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit) covers the unsigned 16-bit gauge domain and local sampling policy. Those observations cannot define a universal maximum or reply shape. |

Replayed the public counts from 25, 29 and 31 through the new comparator as synthetic
requests, once at equality and once with each ceiling reduced by one. All three equalities
passed and all six lower ceilings refused. Examples include `check=storage_blocks value=38603 limit=1..38602`
and `check=storage_flushes value=24 limit=1..23`. These numbers measure consumption.
Actual admission must use the worst case the sealed image can issue. Simulated objects
covered the new field, with no access to a real grant.

## Where authority ends

The [profile table](../../workspace/public/src/platform/base_v2/diskroot/server_profiles.py)
sets 1,048,576 blocks for 1,800 seconds or 2,097,152 for 21,600 seconds. The
[driver builder](../../workspace/public/src/platform/base_v2/diskroot/slot_driver.py)
specializes the [gate](../../workspace/public/src/platform/base_v2/l2/gate.h).
Unsigned counters track admitted 4 KiB blocks, including rewrites, and up to 16,384 LU0
flushes per window. S3 used a separate 524,288-block, 300-second window.
A profile or duration cannot authorize another run.
A smaller grant cannot lower a compiled maximum. The caller must reject that pairing.

For the exact image, compare named SHA-256 values for the kernel including ext4, UFS driver,
specialized gate, writer and close path with the independent review and the attended evidence.
These are source landmarks from `98b95dbe52aa` for review. They cannot identify a deployed binary.

| Source | SHA-256 |
| --- | --- |
| `l2/gate.h` before specialization | `d8c38c6b2cb343bc3f2a46c77a538fd96713337d4313438ab489c5ce671b1609` |
| `diskroot/slot_driver.py` | `10aef67b1c40ae591beef5cdcc08e4348017122430e7bd8a70104d7a431cdf2e` |
| `diskroot/slot_build.py` | `63448dc7ccb126d3a8275a935884cc69fac5cd9665beb472397235cc1b0d73d4` |
| `diskroot/slots/operate.inc` | `f2fc2d3ff9db8bd25052f4d36c86f9baf3af59bd3177bd8c3a4a409d06f280c4` |
| `diskroot/slots/health.inc` | `6251fec5d484ef962df49ea05e04e0232d6a75d5b24a808da83a6d75822a9c3c` |
| `diskroot/slot_read.py` | `8793beb40cc1fad0b33fd72a4004a84820c71d289dce728367f817d3fc4db47c` |

The [worker](../../workspace/public/src/platform/base_v2/diskroot/slots/operate.inc) checks the
device, map, clean state and space. It uses ordered ext4 with barriers, syncs, unmounts,
flushes under exclusive access, closes the window, reopens read-only without replay and verifies.
The [decoder](../../workspace/public/src/platform/base_v2/diskroot/slot_read.py) separates
command totals, missing samples and failures. The [phone health checks](../../workspace/public/src/platform/base_v2/diskroot/slots/health.inc)
still stop above the allowed temperature or on stale safety data. No new thermal threshold.

**Open work before any away write.** A declared limit does not attest to AP contents.
The caller must establish the named code match, eligible hands-off close, two untouched closed copies,
independent storage review and mid-write recovery on this handset. Neither the host parser
nor the generic away history scan validates those facts or detects storage uncertainty inside
a healthy Android result. Check storage evidence independently, including after an attended failure.
The runner cannot verify a restart inside a run. The caller checks the sealed image and run record.
A shared label or a mixed-mode return explanation cannot establish this. Demonstrate on-device
expiry, withdrawal, loss of required attendance and RAM fallback. This branch supplies no guest changes.

## Interrupted writes and the persistent working copy

[Server7](S22PLUS_SERVER7_DESIGN_H0_2026-12-24.md) writes directly to C. A and B stay untouched.
Its [VM supervisor](../../workspace/public/src/platform/base_v2/home_server/supervisor.c)
opens the gate before the writable mount. [VM checks](../../workspace/public/src/platform/base_v2/home_server/proof.py)
look for a pending journal, completed replay and a writable mount before the service checks.
Two VM cuts also used [package repair](../../workspace/public/src/platform/base_v2/home_server/inside.sh).
That repair and the offline fsck do not qualify as kernel replay. The prototype used A.
It did not prove recovery on C with both prior copies preserved. The board's
[`l2_clean`](../../workspace/public/src/platform/base_v2/l2/mount.inc) still expects a clean journal.
No new phone check, status parser or recovery action is implemented here.

| Storage event | Proposed outcome |
| --- | --- |
| Pending internal journal alone | Count kernel mount replay against the same write and flush ceilings. Away use needs the identical code to have replayed successfully and run the disk system in an attended interruption on this phone. |
| Interruption inside one run | The same guest may restart writable services once if the phone verifies clean kernel replay and a writable mount inside the gate. Otherwise use RAM. The restarted part gets one run's block and flush ceilings. No deadline moves. |
| Run ended without storage close proof | Before any new away run with writes, the operator must inspect and list that run in the new grant's `checked_runs`, even after successful replay or healthy Android return. |
| Recorded filesystem errors, failed replay or kernel refusal | RAM. No fsck, flag clearing, formatting, automatic repair or other fix while away. Preserve the original BOOT return. |
| Uncertain individual write or flush, missing Android closure or other session stop | No exception. A mount result cannot clear a stop or justify a retry. Operator inspection and the existing clearance rules still apply. |

**Replayed recorded values.** [Upstream ext4 superblock flags](https://docs.kernel.org/filesystems/ext4/super.html)
(accessed 2026-12-24) put the error bit at `0x0002` in `s_state` and recovery needed at
`0x4` in `s_feature_incompat`. Each bit may be clear or set. I compared the public
before/after tuples in [P439](S22PLUS_JOURNAL_RECOVERY_P439_RUN_2026-10-20.md),
[P443](S22PLUS_JOURNAL_RECOVERY_P443_RUN_2026-10-20.md), [P450](S22PLUS_JOURNAL_RECOVERY_P450_RUN_2026-10-21.md)
and [P454](S22PLUS_JOURNAL_RECOVERY_P454_RUN_2026-10-23.md). All four kept state 1 and orphan
head 0 while RECOVER went from 1 to 0. None used the proposed mount path. An observation
of either value cannot prove a working system. No new numeric threshold follows.

## Follow-up to the HOLD on `03fc2364b8`

Reproduced both runner defects with synthetic sessions before changing either runner file.
No sensor threshold, network retry limit or phone input domain changed.

- **Grant removal.** The real observer scheduled two waits after a simulated missing grant.
  `d823d942a1` translates authorization I/O failure in the station guard to `SessionError`.
  The same slot now ends on its first attempt, sends nothing and reaches one reserved restore.
  The regression also passed with just that commit's diff on main, without storage support.
- **Thermal stop.** Expired, withdrawn and malformed storage consent each turned a completed
  `THERMAL_STOP` into `NO_PROOF` and allowed automatic restore. In `9b717b85bd` the
  [station](../../workspace/public/src/scripts/revalidation/s22plus_lean_station.py) returns the
  hazard first. All three tests retain the owner without restore. A healthy report still loses
  proof on withdrawal and proceeds to reserved recovery.
- **Restart and summary.** The proposal separates the one writable restart above from clearance
  for a new run. The Korean summary covers the common attended interruption test, extra replay
  proof and offline stop limits. The risk timing and review of indirect changes are explicit again.

## Validation and scope

- Python compile passed. With `PYTHONPATH=tests:workspace/public/src:workspace/public/src/scripts/revalidation`,
  the S22+ suite passed 95 tests and the S20+ suite 103. The frozen legacy audit reported
  105 files, nine archived and no differences. Both actual selectors accepted the projected documents.
- The first S22+ run stalled in the route fixture. Its clock froze before the ten-second departure
  delay could end when setup took over one second. The suite passed on retry. With 1.25 seconds
  of injected setup delay, the frozen clock showed 9.186 seconds after launch. The advancing
  test clock in `05e24bb918` showed 11.016 seconds and the same route assertions passed.
  Live timing is unchanged.
- `git apply --index --check` passed. An isolated `git apply --index` against local main
  `4f63ec92267f` reproduced both proposed texts. Reversal recovered the original files and tree ID.
  S22+ went from 83 to 96 lines. Its hardware protection and entire run procedure are byte-identical.
  The Korean summary is 36 lines. S20+, A90, the old owners and the details remain unchanged.
  No live contract applied.
- The fixes await independent re-review and operator adoption. Before any adoption
  or reversal, check all three original recovery owners under the current root. Defer on doubt.
  No device, live session, kernel build, VM, external executable download, firmware or deployable AP was used.

## External evidence and limits

Public technical research checked 2026-12-24. Dates below are publication dates or
explicit access dates. Source comparisons use the tracked lab files above and the linked
reports, without executing third-party code. Direct lore.kernel.org searches yielded no usable
original for the cited series. The dated Linux list mirrors below identify patch proposals.

**Confirmed in local source.** [Linux 7.0 ext4](https://docs.kernel.org/7.0/admin-guide/ext4.html)
and [Linux 6.17 block cache control](https://docs.kernel.org/6.17/block/writeback_cache_control.html)
(accessed 2026-12-24) distinguish read-only mounts that may replay the journal from
`ro,noload`, and distinguish flush ordering from forced durable completion. Compared with
`operate.inc` and `gate.h`. A read-only mount flag alone cannot prove zero writes.
The semantics do not certify this controller through electrical power loss.

**Plausible on this platform.** [linux-next eb413c99c921](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/eb413c99c921f34ccb49044c884d540c025990d8/drivers/ufs/core/ufshcd.c)
clears software WriteBooster state after a successful device reset. The
[Android MSM vendor header f24e1ee001e0](https://android.googlesource.com/kernel/msm/%2B/f24e1ee001e0515f2a60ca6d97a75fcc0c532a07/drivers/scsi/ufs/ufs_quirks.h)
distinguishes vendor and model quirks. [Samsung UFS proposals, 2025-04-11](https://lkml.iu.edu/2504.1/07221.html)
address Qualcomm link timing and Hibern8 exit. Compared with the local
[S3 query and maintenance findings](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md#ufs-care-and-external-evidence).
No verified FYG8-specific erratum or controller persistence guarantee emerged. No tuning change follows.

**Other ports, scope comparison only.** [S22 r0q UFS, 2025-10-14](https://lkml.iu.edu/2510.1/05925.html),
[S20 FE, 2025-08-15](https://lkml.iu.edu/2508.1/11387.html) and
[S20, 2025-09-05](https://lkml.iu.edu/2509.0/10653.html) cover related boards.
The [SM8250 pin correction, 2025-10-02](https://lkml.iu.edu/hypermail/linux/kernel/2510.0/02277.html)
shows why sharing a SoC does not settle board wiring. Compared to our two model rows only.
The [Note20 Snapdragon community build, 2024-11-09](https://community.e.foundation/t/unofficial-builds-samsung-galaxy-note-20-c1q-20-ultra-c2q-snapdragon-for-e-os-u/62899),
[LineageOS Tab S7](https://blob.lineageos.org/preview/wiki/519000/devices/gts7lwifi/) and
[postmarketOS Tab S8](https://github.com/kubierend/sm-x700-linux) (last two accessed 2026-12-24)
are comparison leads. No matching code, hardware recovery or storage close was verified.

**Contradicted by local evidence.** Clean Android return did not imply a valid Debian tree
in [P450](S22PLUS_JOURNAL_RECOVERY_P450_RUN_2026-10-21.md) or
[P454](S22PLUS_JOURNAL_RECOVERY_P454_RUN_2026-10-23.md). The latter cleared recovery flags
but left ten unaccounted entries. The [100 S3 and eight S4 cuts](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md#execution-evidence-and-limits)
preserved host caches and used disposable extracts. They do not establish on-phone recovery.
The [S20+ log](S20PLUS_LEAN_RUNS_2026-12-23.md) records cold startup in 37, cold gear 1
at about 0.6 MB/s in 38, warm reads in 39 and 7.3.11 in 40. U8 in 41 reached 707.6 MiB/s
cold at depth four. Run 43 recovered a read test. None tests an FYG8 write interruption.

## Useful later

- [Linux dm-log-writes, 6.5](https://docs.kernel.org/6.5/admin-guide/device-mapper/log-writes.html)
  and [dm-flakey, 6.0](https://docs.kernel.org/6.0/admin-guide/device-mapper/dm-flakey.html)
  (accessed 2026-12-24) offer flush-boundary replay and dropped-write fault models for
  disposable host images. Compared to the VM cut method only. Neither was run here.
- [Asahi recovery flow](https://asahilinux.org/docs/platform/introduction/) (accessed
  2026-12-24) distinguishes paired and fallback recovery. Compared with our detached
  RAM rescue design. No equivalent independent early boot fallback is proved on FYG8.

## Traps seen elsewhere

- [linux-next 6ccf996a0dec](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/6ccf996a0dec1852dab94ad865f27b4904750e12/fs/ext4/super.c)
  and [Android MSM 6a232e65d8d8](https://android.googlesource.com/kernel/msm.git/%2B/6a232e65d8d8355b4e94732c3d49a94d303621cd/fs/ext4/super.c)
  handle prior journal errors during mount. Check for recorded errors before allowing the
  mount. A successful return alone cannot show the original error state. Compared with the
  local VM supervisor and board checks, without matching either external kernel to FYG8.
- A [2026-08-12 ext4 patch discussion](https://lkml.iu.edu/2608.1/07067.html) reports fast
  commit replay failing on a read-only mount. The proposed allowance covers writable
  startup only. Compared with our read-only `noload` path. No such phone failure is established.

- [postmarketOS initramfs discussion, 2024-06-18](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/5238)
  considers running fsck before a writable root. Compared with our worker. Automatic repair
  would write outside this proposal and could erase evidence of the failed trial.
- The [FYG8 gate study](S22PLUS_DISKROOT_H0_2026-12-24.md) corrected a historical 128 GiB
  description using both GPT copies. Verify entry 41 and its exact extent, never a similar
  size or an inherited device name.
