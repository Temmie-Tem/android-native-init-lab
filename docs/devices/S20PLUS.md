# Samsung Galaxy S20+ 5G

**English** · [한국어](S20PLUS.ko.md)

## The phone

- Samsung Galaxy S20+ 5G (`SM-G986N`, `y2q`, `y2qksx`), firmware `G986NKSS8IYC2`.
- Qualcomm SM8250 (`kona`), sold as Snapdragon 865.
- Kernels in this project: mainline Linux 7.3.11 for the current base, 6.18 and
  7.2.11 before it. Android keeps Samsung's vendor Linux 4.19.113.
- Android is rooted with Magisk. A TWRP recovery is installed as well.

This phone is the quick test bed. Long server stays belong to the
[S22+](S22PLUS.md). [GOAL_S20PLUS.md](../../GOAL_S20PLUS.md) tracks the open points.

## Where it stands on 25 December 2026

Every run sends one image to the BOOT partition, watches it for a fixed time,
then puts the original BOOT back and checks Android. Mainline Linux is not
installed permanently, and everything Debian writes is in RAM. The results
below come from separate runs. No single run has shown all of them together.

### What works on mainline Linux

| Result | What the run showed | Evidence |
| --- | --- | --- |
| Our own PID 1 | First on 29 November, over USB after a cable replug. | [USB exchange](../reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md) |
| USB without a replug | One gated write to the USB switch chip was enough. | [Run 4](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-4-usb-on-mainline-without-a-replug) |
| Debian on Linux 7.3.11 | 30 minutes with SSH and a web service answering at every five-minute sample. | [Run 57](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-57-v14h-the-base-on-linux-7311-for-30-minutes) |
| Debian without help from the PC | A nine-minute run set its own clock, used `apt` and brought its services back after a kill and 20 s without Wi-Fi. | [Run 52](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-52-ct4-no-help-from-the-pc-every-step-passed) |
| Longest stay | About one hour with the panel off. | [Run 33](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-33-base-v12-stays-one-hour-with-the-panel-off) |
| Wi-Fi | Three times 100 MiB each way at 11.2 to 11.5 MB/s, no stall. | [Run 27](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-27-the-unified-base-on-linux-7211-works-on-its-first-run) |
| Storage reads | 803.6 MiB/s for 60 s, and recovery after a stop we forced. | [Run 43](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-43-u9-recovery-after-a-forced-stop-and-804-mibs-for-a-minute) |
| Panel off | The maintainer saw the screen go dark while Debian kept running. | [Run 23](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-23-the-panel-went-dark-while-debian-kept-running) · [Run 31](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-31-panel-off-confirmed-on-7211-one-hour-stay-refused-by-a-gauge-limit) |
| Memory speed | 12,663 MiB/s with one display clock kept on, 245 without it. | [Run 21](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-21-one-display-clock-keeps-memory-fast) · [Run 22](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-22-gating-that-one-clock-alone-makes-memory-slow) |
| Finer timers | A 20 ms sleep is 57 µs late instead of 4 ms. Timer wake-ups fell by 89 %. | [Run 47](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-47-o1a-high-resolution-timers-faster-waits-and-the-same-power) · [Run 48](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-48-o1b-89--fewer-timer-wake-ups-and-still-the-same-power) |

### What does not work yet

- **Linux has no storage of its own.** No mainline run has written to the disk.
  The [recommendation](../reports/S20PLUS_DISK_SERVER_H0_2026-12-25.md) is one
  pinned file inside Android's data area. It awaits the maintainer's decision.
- **Idle power stays near 240 mA at the USB input.** Fewer timer wake-ups did not
  change it. Neither did three of the four switches in [Run 54](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-54-v13p-four-idle-power-switches). The fourth
  showed that Wi-Fi power saving already helps.
- **A hang needs a person.** The [hardware watchdog](../reports/S20PLUS_G986N_WATCHDOG_RETURN_H0_2026-12-23.md)
  is not armed. In [Run 30](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-30-u4-froze-the-phone-right-after-the-trigger-nothing-learned-about-ufs) a wrong address in our own code froze the phone,
  and only the physical keys brought it back.
- **A dark panel needs a person too.** The guest extends its stay only after
  someone has looked at the screen. [Run 55](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-55-v13h-cut-to-the-short-form-because-nobody-confirmed-the-dark-panel) was cut to nine minutes because
  nobody answered in time.
- **More than one hour has not been shown.**

### Next step

Six hours, attended the first time. Then the source of the idle power, and the
decision on storage. [Current experiments](../operations/CURRENT.md) has the live state.

## How mainline got this far

| Date | Turning point | Evidence |
| --- | --- | --- |
| 22 Nov | Mainline kernel and board file built. No phone run yet. | [Host bring-up](../reports/S20PLUS_G986N_MAINLINE_Y2Q_H0_2026-11-22.md) |
| 25 Nov | First kernel on the phone. No USB and no marker. | [Handoff study](../reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md) |
| 27 Nov | Our loader started Samsung's own kernel, and its marker survived the return. | [Loader control](../reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md) |
| 29 Nov | PID 1 answered a fresh question over USB, after a replug. | [USB exchange](../reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md) |
| 2 Dec | First replies about the storage controller. No storage command sent. | [UFS study](../reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md) |
| 3–4 Dec | USB with an untouched cable failed in several runs. Work paused here. | [USB trials](../reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md) |
| 23 Dec | USB without a replug, first SSH login, Wi-Fi, Debian and a dark panel in one day. | [Run 4](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-4-usb-on-mainline-without-a-replug) · [Run 6](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-6-first-ssh-login-on-mainline) · [Run 14](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-14-on-the-home-wi-fi-from-mainline) · [Run 16](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-16-debian-with-systemd-on-the-s20-on-wi-fi-by-itself) · [Run 23](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-23-the-panel-went-dark-while-debian-kept-running) |
| 24 Dec | First storage read, then a cold storage start and high speed. | [Run 32](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-32-first-storage-read-under-mainline-hash-matches) · [Run 37](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-37-u6c-first-cold-storage-start-up-on-this-phone) · [Run 41](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-41-u8-cold-start-plus-high-speed-708-mibs-read) |

[Project history](../overview/PROJECT_HISTORY.md) tells why the direction changed.

## Earlier work on Samsung's vendor kernel

From August to September 2026 this phone was a staged target for our own
`/init` on Samsung's kernel. That goal was never proved. P0, P1 and P2 all
ended without evidence of our PID 1. The mainline runs above did, on a different kernel.

### Proved

- **Identity and health.** The first connection
  [recorded the exact phone](../reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md)
  and sent nothing to the other two.
- **Stock files.** Firmware, BOOT, kernel source and configuration were
  [collected and checked](../reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md).
  A byte-identical rebuild of the stock kernel is unproved.
- **Root and the way back.** One [Magisk image](../reports/S20PLUS_G986N_MAGISK_BOOTSTRAP_F1_H0_2026-08-13.md)
  was installed and the stock BOOT restored after it. That run needed factory
  resets. A [later run](../reports/S20PLUS_G986N_MAGISK_RESIDENT_F1_H0_2026-08-15.md)
  installed Magisk for good.
- **N1 recovery.** The [N1 trial](../reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md)
  wrote its intent but no result. Its recovery then closed on healthy Android.
  This was a Magisk module, not our PID 1.
- **USB parts.** The stock kernel's USB controller is `a600000.dwc3`, and the
  [needed drivers](../reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md) are present.
- **TWRP recovery.** [Installed and kept](../reports/S20PLUS_G986N_TWRP_T2_CONNECTED_OWNER_H0_2026-08-31.md),
  then [qualified](../reports/S20PLUS_G986N_TWRP_BASELINE_QUALIFICATION_2026-09-08.md)
  as a starting and return point.
- **P0 transfer and return.** [P0 V3](../reports/S20PLUS_G986N_P0_PID1_ODIN_F1_OWNER_H0_2026-09-01.md)
  was sent once and rolled back once. Its result for PID 1 is `NO_PROOF`.
- **Classic fastboot.** Four fixed read-only questions
  [were answered](../reports/S20PLUS_G986N_FASTBOOT_GETVAR_CENSUS_2026-09-03.md).
  That does not show temporary boot.
  [A separate probe](../reports/S20PLUS_G986N_FASTBOOT_BOOT_SUPPORT_F1_H0_2026-09-03.md)
  did not establish it either.
- **Crash-log memory.** [The stock pstore setup](../reports/S20PLUS_G986N_PSTORE_READINESS_D0_2026-09-05.md)
  was confirmed on the phone.

### Failed or left open

- P0 V3 gave no USB banner in 180 seconds. It kept no record of its stages, so
  the place of the failure is unknown.
- The [PMSG marker trial](../reports/S20PLUS_G986N_PMSG_WARM_REBOOT_D1_TRIAL_FAILURE_2026-09-05.md)
  stopped on a script error before it wrote anything. It followed the
  [observation design](../reports/S20PLUS_G986N_EARLY_BOOT_OBSERVATION_H0_2026-09-05.md).
- [P1](../reports/S20PLUS_G986N_P1_RUN_RECOVERY_2026-09-08.md) was sent once and
  returned healthy. Its witness was never read.
- [P2](../reports/S20PLUS_G986N_P2_RAM_SNAPSHOT_H0_2026-09-23.md) was sent once and
  rolled back once. Its memory snapshot returned a shell error instead of data.
- N3-U0, a USB serial image, passed [its build](../reports/S20PLUS_G986N_N3U0_ACM_HOST_BUILD_H0_2026-08-16.md)
  and [integration tests](../reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md)
  on the host. No phone run is recorded.
- The [autonomous session design](../reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md)
  was tested on the host. No phone run is recorded.
- In the first custom-boot trials Android needed a factory reset after both a
  patched and a stock BOOT. The cause was not found.
- The [phased design](../plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md)
  for the vendor kernel was replaced by the mainline route.

## Where the rules are

The [S20+ lean contract](../operations/S20PLUS_LEAN_CONTRACT.md) governs new
runs. The [older target contract](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md)
is history. This page gives no permission to touch a phone.
