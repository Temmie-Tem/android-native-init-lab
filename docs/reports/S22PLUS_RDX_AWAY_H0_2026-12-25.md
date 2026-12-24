# S22+ FYG8 · RDX and away runs · operator draft · 25 December 2026

**Recommend A. Keep revision 176.** Restore the 173 MiB reservation in a new server5-73 RAM image.
Six-hour runs had ample spare RAM. The reset tests left firmware use unresolved.
No revision 177 patch, grant, AP or device action. Four away runs missed the rule, including two scheduled read-only checks.

## Images and runs

For [runs 1–35](S22PLUS_LEAN_RUNS_2026-12-23.md) through `47c2517f5f`, I matched task and result AP hashes,
verified each single-member AP and decoded BOOT hash, then parsed its embedded DTB and reservations.
All 34 transfers had LOW preflight. Run 6 sent no candidate. Table hashes are DTB SHA-256 prefixes.

| Runs | Images | RDX |
|---|---|---|
| 1–4, 7, 9–11, 13, 18 | BV2, panic, A, armed, Debian, backup and load variants | Kept · `2c9f4152421d` |
| 5, 12, 14–17, 19–21 | B, server1–3, server-net P/Q/W | Released · `72dd97150211` |
| 8 | C | Released plus a separate 44 MiB split · `6fe628894ed4` |
| 22–25, 26–27, 29, 31 | server4, diskroot S1/S2/S2b, coldb, S3, server6-short | Released · `5212c760db37` |
| 28, 30, 32–35 | server5, compare73, server5-73, restart1, stall1, server7 | Same released tree |

[server4](../../workspace/public/src/platform/base_v2/resident_ram/server4.py) overlays B and verifies the deletion
(`ce4755d3a1`). [server5](../../workspace/public/src/platform/base_v2/resident_ram/server5.py) copies that tree.
[7.3.11](../../workspace/public/src/mainline/kernel73_h0/s22/server573.py) and [reset trials](../../workspace/public/src/platform/base_v2/restart_trials/build.py)
pin it (`1744375fef`, `be0f29cc38`). [server7](../../workspace/public/src/platform/base_v2/diskroot/package_s1.py) ran attended with storage consent.
By source, [restart2](S22PLUS_RESTART2_WIFI_H0_2026-12-25.md) and [server5-73m](S22PLUS_SERVER573_MEMORY_H0_2026-12-25.md) inherit it too.

Revision 174 (`4170fef4f9`, 23 December 14:49 KST) excluded released reservations before run 5.
Revision 175 kept the clause. Revision 176 (`d977eecbfd`) clarified it 18 seconds after run 32 started.
The original commit gives no RDX-specific motive. The [earlier risk assessment](S22PLUS_DT_RECLAIM_RDX_H0_2026-12-23.md)
explains the concern. Early reuse can fail before the watchdog arms or interfere with a reset, requiring a person.
The [runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py) checks prior results and AP limits. The caller missed the
[exclusion](../operations/S22PLUS_LEAN_CONTRACT.md#session) on **26, 27, 28 and 32**. Even an unchanged return path cannot waive it.
All four closed healthy without observed harm. Disregard the [earlier mixed-away advice](S22PLUS_SERVER5_7311_H0_2026-12-24.md).

**Confirmed.** Run 5 gained 176,804 KiB (172.7 MiB MemTotal) over run 3. Run 5 tested 38% of the pages briefly.
Run 8 held 61.8% for 25 minutes. Neither tested a crash. [28 and 32](S22PLUS_SERVER573_MEMORY_H0_2026-12-25.md)
ran six hours each without a Wi-Fi drop. Run 32's last hourly median available memory exceeded 6.4 GiB.
Run 2's [panic build](../../workspace/public/src/platform/base_v2/dtmem/panic.py) explicitly kept RDX.
It rebooted and reached Download 76 s after the trigger note. No panic text or reset-cause proof survived.
[Runs 33 and 34](S22PLUS_RESTART2_WIFI_H0_2026-12-25.md#reconstruction) were attended. Archived console hashes
matched. At 141.057 s restart1 requested a plain restart. At 140.914 s stall1 withheld watchdog feeds.
Both booted Linux again with new tags, reached Download without keys and closed healthy.
Re-entry ended near 47 s without rescue login. The stall fits a watchdog reset. Its cause remains unconfirmed.

**LOW and its limits.** I checked Samsung's local FYG8 kernel sources against the [stock evidence](S22PLUS_DT_RECLAIM_RDX_H0_2026-12-23.md).
In `sec_debug_main.c` LOW still honors forced upload. October showed it off. Lean preflight did not sample it.
At probe, `sec_qc_rdx_bootdev.c` can zero and free 44,288 pages when debugging is off. Otherwise it can
retain a digest and file extent map for dumps. Stock once freed all at 3.90 s. The released tree allows allocation from boot.
**Plausible.** Warm-reset firmware could read stale guest data as dump metadata, reuse the area or wait in Upload.
[An earlier abnormal reset](S22PLUS_PMIC_PON_ABNORMAL_RESET_IS_THE_WALL_2026-07-09.md) reached RDX at MID.
**Contradicted.** The forced-upload branch rules out treating LOW alone as proof that RDX is disabled.
No trial established exclusive page ownership or whether firmware reads or writes them after a fault.

## Operator choice

- **A** keeps the same kernel, RAM service, bandwidth monitors and protective limits. Rebuild and qualify a new
  loader with the default full reservation audit and fresh station identity. Never reuse the released-tree pins.
  Worst case the changed image hangs before watchdog arm or loses service under memory pressure.
  Physical recovery may be needed. Restoring the reservation cannot prevent every Upload stop.
- **B** would retain the RAM and limit any exception to the named release after an attended same-tree panic
  or watchdog return. The stall leaves cause open and the only panic kept RDX. Worst case a competing writer
  corrupts a live page, or crash firmware sees private data, loses the dump or strands the phone until manual recovery.
- For A, use an ordinary authorized **attended** BOOT-only first boot. Allow six hours plus setup and restore.
  Require the intact reservation at boot, service, hands-off Download, original BOOT and fresh Android health.
  Recheck all away conditions, including panel off (unconfirmed on 32). Only the operator edits contracts or grants.

[H0 comparison](../../workspace/public/src/platform/base_v2/dtmem/rdx_restore_h0.py) passed compilation and replay. Six parser and coverage tests passed.
Linux 7.0 headers, archived stock FDT and run 3 DTB yielded `4c475e32b3f38e605b2ea08e168114b172098a360b2674cf6d222369142bad3d`.
Only retained-6 changed. Removing it reproduced the exact DTB in 22–35. A synthetic restored input
matched the other direction. No new phone check or runtime change.

## Useful later

- [Linux-next NOMAP](https://docs.kernel.org/next/core-api/boot-time-mm.html) excludes direct mapping. [Linux SCM](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/refs/heads/master/drivers/firmware/qcom/qcom_scm.c) clears Qualcomm dump mode on clean shutdown. Checked 2026-12-25 against our DT and reset paths. Neither documents Samsung RDX.
- [S20/FE common tree](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/refs/heads/master/arch/arm64/boot/dts/qcom/sm8250-samsung-common.dtsi), [LineageOS Tab S7](https://lineageos.github.io/lineage_wiki/devices/gts7l/) and [Tab S8+ postmarketOS](https://github.com/aaronsb/sm-x800-linux) checked 2026-12-25 as board comparisons only. No matching FYG8 guarantee surfaced there, in Note20 leads, lore searches or errata.

## Traps seen elsewhere

- [S22 r0q patch, 2025-10-14](https://lkml.rescloud.iu.edu/hypermail/linux/kernel/2510.1/05926.html) moves misplaced audio and video reservations. Compared with our stock map. Avoid importing a sibling's layout.
- [IQ-9075 report, 2026-09-21](https://lkml.iu.edu/hypermail/linux/kernel/2609.2/12670.html) describes XBL stopping in dump mode even after orderly shutdown. [Asahi M1](https://asahilinux.org/docs/hw/soc/wdt/) inherits an armed timer (checked 2026-12-25). Compared with our re-entry and early-arm gaps only. Neither predicts this phone's reset cause.
