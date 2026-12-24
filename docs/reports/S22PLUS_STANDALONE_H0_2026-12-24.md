# S22+ FYG8 standalone recovery · 24 December 2026

**H0 PASS. Resident HOLD.** A counter can bound Debian starts after RAM takes control. [ML003](S22PLUS_MAINLINE_ML003_RUN_2026-10-30.md) looped before proven PID 1. No earlier attempt limit or safe power isolation is proved. A rescue in BOOT cannot repair that gap. Keep stock RECOVERY and PC restoration.

## 1 · Which stage wins

[Recheck](../../workspace/public/src/platform/base_v2/standalone_h0/evidence.py) matched the stock BL archive, ABL, XBL, config and UEFI hashes. **Plausible route.** XBL → UEFI → ABL when reached. No full trace for every reset. ABL can select BOOT → loader → Linux → RAM, or divert. [PON](S22PLUS_FYG8_BOOTLOADER_REBOOT_REASON_AND_RETAINED_MEMORY_STATIC_RE_2026-07-11.md) normal 0x14 and Download 0x15 differ. A failed handoff can also reach Download. Stock sec_qc_rbcmd.h also names panic and thermal. Neither proves a destination. [Boot reasons](https://source.android.com/docs/core/architecture/bootloader/boot-reason) are clues only. Compared 24 December with [stale reset reports](S22PLUS_MAINLINE_ML003_RESET_PROVENANCE_H0_2026-10-30.md).

| Event | Confirmed and still unknown | Smallest attended BOOT-only RAM observation |
|---|---|---|
| Panic | [Run 2](S22PLUS_LEAN_RUNS_2026-12-23.md) recorded the trigger at 360.335 s, a second kernel banner, refused service and Download. No panic text. A five-second disconnect fits panic=5. Upload remains possible. | Use run 2 first. Any repeat after promotion needs separate panic review. Never trigger RDX. |
| Bite or hang | [P437](S22PLUS_P437_BOOT_REQUIREMENTS_WATCHDOG_H0_2026-10-19.md) recorded bite, expiry, warm reset and another candidate boot. Older stack. [W12](S22PLUS_W12_LIFECYCLE_2026-12-13.md) verified 32 s, 14 feeds and disarm. [W3](S22PLUS_W3_USB_2026-12-13.md) saw another boot refused 86.122 s after pending, cause unproved. | Trial 2. Record last feed, reset reason, next boot and screen. |
| Ordinary PSCI restart | [Android](S22PLUS_FYG8_P362_REBOOT_DOWNLOAD_PATH_ANALYSIS_2026-09-07.md) rebooted normally. [P458](S22PLUS_DEBIAN_REBOOT_P458_SUCCESSOR_RUN_2026-10-25.md) booted Debian twice. Linux psci_sys_reset selects SYSTEM_RESET or supported warm SYSTEM_RESET2. Current neutral route unknown. | Trial 1. Distinguish plain restart from [explicit Download](../../workspace/public/src/mainline/s22plus_canary_h0/download-return.h). |
| Hardware heat trip | Run 31 stopped in software at 65.7 °C. Off, cooldown, restart or Upload remain open. [M21A](S22PLUS_PMIC_PON_ABNORMAL_RESET_IS_THE_WALL_2026-07-09.md) showed PMIC abnormal reset in RDX, no proven heat link. | Inject hot readings only. Inspect a natural event if available. Never provoke a trip. |
| Charger removed or cell cut | Linux may stay on battery. Cutoff loses RAM. Run 28’s 99–100% proves neither ride-through nor automatic restart. | Observe input loss above floor and controlled cool shutdown, separately. Never deep-discharge. |
| Side held | Side alone unknown. Live stock DT and sec_crashkey_long.c pair Side and Down at 6.6 s with debug-dependent panic. Physical Download recovered P437. | Observe Side alone separately. Record warning, BOOT or Upload. |
| Plug while off | [ABL](S22PLUS_CHARGE_LIMIT_PERSISTENCE_H0_2026-12-17.md) has low-voltage wait, cooldown and charger-mode BOOT paths. Forced kernel arguments can hide LPM. Automatic service unproved. | Compare cable present at shutdown with later insertion on a cool pack. Capture mode before forced arguments. |

**First two experiments.** After proving physical recovery, let the PC spend one permit bound to the first boot of each attended trial. First request one neutral restart. Next exercise one W3-style stall after a verified feed. On re-entry deny new work even if the PC is silent. Require a new boot identity, timely Download, one stock restore and a changed healthy Android boot. Preserve independent observation and the bound cable. Changed recovery/watchdog needs review. Cable changes need separate terms. No unattended experiments.

**Human override.** When safe and no transfer is active, use firmware keys independently of Linux. [Side + Down](https://www.samsung.com/us/support/troubleshoot/TSG10013246/) is a restart lead. From off hold [both volumes while connecting PC USB](https://lineageos.github.io/lineage_wiki/devices/r0s/), release at Warning and [briefly press Up to Continue](https://technastic.com/samsung-download-recovery-mode/). Never hold to unlock. Family guidance checked 24 December against stock DT. Warning timing and autonomous passage unproved. Preserve custody and recovery owner. Download cannot prove a pending bite cleared. Stop on uncertainty. Restore hash-verified original BOOT once through Download only, then verify new Android health.

<div style="break-before: page"></div>

## 2 · Server7 recovery design

1. [Server7](S22PLUS_SERVER7_DESIGN_H0_2026-12-24.md) RAM owns sensors, panel-off, storage and [early watchdog](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md). Feed every 5 s for local progress only. At probe age 5 s stop writers. If safe, quiesce and reboot within budget. A hang stops feeds. The 32 s backstop may reset into BOOT. Start without PC, permit or radio. Retry Wi-Fi/DHCP without reboot, even before [Air60](S22PLUS_AIR60_H0_2026-12-24.md) would promote. Replace finite meters.
2. Alternate two 4 KiB ext4 records outside A/B/C on verified LU0 entry 41 native_data. Authenticate owner, volume, release, generation and phase. Require independent rollback protection. Spend before startup, flush, reread. Never retry uncertain I/O. [RAM](S22PLUS_FYG8_BOOTLOADER_REBOOT_REASON_AND_RETAINED_MEMORY_STATIC_RE_2026-07-11.md) failed retention once. PMIC spare ownership is unknown. Reasons cannot count.
3. Allow two unconfirmed starts across slots, then debit one RAM rescue. Clear consecutive failures after ten continuous healthy minutes including storage progress. Never clear the four-start trial ceiling without renewed consent. Missing or torn record, absent disk or lost authority means inhibit and wait for keys. Broken C with intact ledger permits rescue. Preserve A/B.
4. Unmount disk. Offer pinned home Wi-Fi lab SSH with an independent operator key. At ten minutes even offline, on handback or after a rescue crash, persist the spent handoff before requesting Download armed. Further entry stays inhibited. Safe indefinite Download dwell is unproved.
5. Keep [server7 heat rules](S22PLUS_SERVER7_IMAGE_H0_2026-12-24.md). Three sustained readings ≥68 °C start a 10 s drain. Three ≥70 °C stop immediately. Battery ≥45 °C, ≤35% or lost readings override recovery. Isolate input, request safe off and inhibit until inspected. Cable power may restart LPM. Keep charging off. Verify it separately after reset. [MAX77705](S22PLUS_CHARGE_STOP_H0_2026-12-23.md) buck-only does not establish bypass. Before enabling at ≤60% and stopping at ≥80%, verify source, mode, current, temperature and independent cutoff through hangs and firmware reinitialization. Never change setpoints.

[QEMU suite](../../workspace/public/src/platform/base_v2/standalone_h0/replay.py) passed. 32 isolated ARM64 boots, Debian 6.12.94, 640 MiB. Killed guests on disposable ext4. Verified two starts, rescue with disk unmounted, pinned SSH before and after AP loss, offline timeout, spent handoff, rescue hang, clearing, torn debit and clear. Checked 28,672 prefixes and 793 rows from runs 28/30/31. Run 31’s separate 65.7 °C selected maximum cooling. SOC display 0–100, [raw](S22PLUS_AIR60_H0_2026-12-24.md) unsigned 0–65,535 in 1/256%, saturate above 100. Thresholds are local. Simulated time, health and Download. No safety threshold changed. Redundant pages lack authentication. Host caches survived. No UFS or hardware reset proof.

### Proposal only · NOT IN FORCE

- Require separate attended resident consent, duration, exact AP and pinned stock restore.
- Reserve one durable owner and exclusive target lock across resets and PC restarts.
- Independently review and prove early escape, thermal isolation, interrupted storage recovery and key recovery.
- Require fresh authenticated boot, disk, counter, watchdog, telemetry and service proof through the healthy interval.
- Only after operator acceptance and durable handoff, end the trial as SERVER_LEFT_RUNNING and defer restore. This proves neither Android closure nor hands-off eligibility.
- Enforce expiry and revocation locally or refuse admission. Keep recovery pending on any uncertainty.
- On exit or failure restore once when safe. Release only after verified original BOOT and fresh Android health. Never replay uncertain effects.
- [Revision 175](../operations/S22PLUS_LEAN_CONTRACT.md) still requires restoration. [STORAGE_AWAY](../operations/proposals/STORAGE_AWAY/REASONS.md) would allow one same-guest restart under conditions. It is pending. Require separate bounded cross-boot storage authority or stay in RAM.

## Useful later

Public comparisons below checked 24 December 2026 against ABL, kernel sources and W3. [Android A/B](https://source.android.com/docs/core/architecture/bootloader/updating) spends retries, [systemd-boot 257](https://www.freedesktop.org/software/systemd/man/257/systemd-boot.html) blesses success, [U-Boot 2024.10](https://docs.u-boot-project.org/en/v2024.10/api/bootcount.html) offers alternate commands and [OpenWrt routers](https://docs.mossdef.org/luci-app-advanced-reboot/) can switch partitions. [Asahi](https://asahilinux.org/docs/platform/introduction/) has paired recovery. No equivalent proven here.

## Traps seen elsewhere

**Contradicted.** P437 re-entered BOOT, ruling out guaranteed direct Download. [postmarketOS SDM845](https://gitlab.com/postmarketOS/pmaports/-/blob/master/device/community/linux-postmarketos-qcom-sdm845/config-postmarketos-qcom-sdm845.aarch64) builds QCOM_WDT as a module. Server7 disables it and uses Gunyah. [Earlier phones, 2023-10-11](https://lists.openwall.net/linux-kernel/2023/10/11/1187) showed load-sensitive expiry. Compared with W3, timing alone cannot identify reset. [PMK8350 RFC, 2026-09-07](https://lists.openwall.net/linux-kernel/2026/09/07/2361) disputes legacy spare layout. Leave PON alone.
