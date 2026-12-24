# Samsung Galaxy S22+ FYG8

**English** · [한국어](S22PLUS.ko.md)

## The phone

- Samsung Galaxy S22+ (`SM-S906N`, `g0q`), firmware `S906NKSS7FYG8`.
- Qualcomm SM8450, sold as Snapdragon 8 Gen 1.
- Kernels in this project: mainline Linux 7.2.11 and 7.3.11 today, Samsung's
  vendor Linux 5.10.226 before that.
- Storage: Android keeps a 32 GiB data partition. Linux has its own ext4
  partition, `native_data`, of 191.458 GiB.

The goal is a Debian home server that runs from a charger and home Wi-Fi
without a PC. [GOAL.md](../../GOAL.md) tracks the steps.

## Where it stands on 25 December 2026

Every run sends one image to the BOOT partition, watches it for a fixed time,
then puts the original BOOT back and checks Android. Mainline Linux is not
installed permanently. The results below come from separate runs. No single
run has shown all of them together.

### What works on mainline Linux

| Result | What the run showed | Evidence |
| --- | --- | --- |
| Debian server from RAM | Six hours, twice, without a Wi-Fi drop. Once on 7.2.11, once on 7.3.11. | [Run 28](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-28-server5-a-six-hour-debian-server-with-the-operator-logged-in) · [Run 32](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-32-six-hours-on-linux-7311-with-nobody-at-home) |
| Long observation | 12 hours in one boot, three times, with regular health checks. The first answered all 721 web and 721 SSH checks. | [18 Dec](../reports/S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) · [19 Dec](../reports/S22PLUS_BV2_12H_RUN2_2026-12-19.md) · [20 Dec](../reports/S22PLUS_BV2_ACM_12H_2026-12-20.md) |
| Debian from the phone's own storage | About 28 minutes with the disk open in a 30-minute run. Login, `apt` and a clean close worked. | [Run 35](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-35-server7-a-separate-debian-on-the-phones-own-disk) |
| Files survive a restart | The next disk run found the same file and the same package, then installed another. | [Run 38](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-38-server7-30b-the-same-debian-after-a-restart-of-the-phone) |
| Wi-Fi under load | 407,046 packets and 54 of 54 transfers in 30 minutes, about 11 MB/s. | [Run 19](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-19-packet-id-0-reserved-plus-a-dma-barrier-no-stall-in-30-minutes) |
| Memory speed | 18,048 and 18,731 MiB/s with automatic requests. An earlier run without any request read about 2,850. | [Run 22](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-22-server4-automatic-memory-speed-and-the-wi-fi-fix-together) · [Run 15](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-15-memory-is-slow-because-nobody-asks-for-speed) |
| Return after a self restart | Wi-Fi was back and the rescue login open 60.9 s into the second boot. No PC answer, no key. | [Run 36](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-36-restart2-wi-fi-and-a-login-after-the-phone-restarts-itself) |
| Return after missed watchdog feeds | A new boot followed when feeding stopped. It ended after 47 s, before a login. The log does not name the reset source. | [Run 34](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-34-stall1-the-hardware-watchdog-brings-the-phone-back) |
| Linux 7.3.11 | Same speed as 7.2.11 in a 30-minute comparison from RAM. | [Run 30](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-30-first-boot-of-linux-7311-on-this-phone-equal-to-7211) |

### What does not work yet

- **It still needs the PC.** The PC sends the image and restores Android. In
  disk runs it also renews a short write permit every 45 seconds.
  A stay on a charger with no USB host has not been started.
- **An interrupted disk write is untested.** The [recovery test](../reports/S22PLUS_SERVER7_CUT_H0_2026-12-25.md)
  is on hold at the design stage. All disk writes so far were attended.
- **The disk server still uses 7.2.11.** The [7.3.11 storage port](../reports/S22PLUS_SERVER7_STORAGE_7311_H0_2026-12-25.md)
  has passed host tests only.
- **Heat under full load is open.** Eight busy cores reached 64.6 °C in
  [Run 13](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-13-wi-fi-stops-answering-while-sending-cpu-load-runs-into-the-heat-stop). Our own 65 °C limit ended [Run 31](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-31-server6-short-first-debian-from-the-phones-own-disk-ended-by-our-heat-limit) during a package install.
  The [new cooling steps](../reports/S22PLUS_SERVER_HEAT_H0_2026-12-24.md) have
  run at normal load only.
- **A self restart does not bring the server back.** The rescue login closes
  after 120 seconds and the phone goes to Download mode. The design for
  [remembering a run across a restart](../reports/S22PLUS_SOLO1_H0_2026-12-25.md) is not built.
- **Wired LAN is planned, not tested on the phone.** A
  [host build](../reports/S22PLUS_USB_ETHERNET_BUILD_H0_2026-12-23.md) exists.

One rule was missed. [Run 26](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-26-cold-check-not-reached-usb-network-never-got-its-carrier), [Run 27](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-27-the-file-survived-the-reboot), [Run 28](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-28-server5-a-six-hour-debian-server-with-the-operator-logged-in) and [Run 32](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-32-six-hours-on-linux-7311-with-nobody-at-home) were away runs
with a memory reservation released. The contract forbids that combination. All four
closed healthy, and [the review](../reports/S22PLUS_RDX_AWAY_H0_2026-12-25.md)
led to an image that keeps the reservation.

### Next step

A six-hour stay away from home with the reservation kept. It started at 04:33 on
25 December. Its result was not recorded when this page was written. After that
come recovery from an interrupted write without the PC, and the disk server on
7.3.11. [Current experiments](../operations/CURRENT.md) has the live state.

## How mainline got this far

| Date | Turning point | Evidence |
| --- | --- | --- |
| 28 Oct | First mainline image. The boot logo froze and USB stayed silent. | [ML001](../reports/S22PLUS_MAINLINE_ML001_RUN_2026-10-28.md) |
| 4 Nov | First proof of Linux and USB, after one replug of the cable. | [ML021](../reports/S22PLUS_MAINLINE_ML021_RUN_2026-11-04.md) |
| 5 Nov | Debian in RAM answered one SSH command. | [ML026](../reports/S22PLUS_MAINLINE_ML026_RUN_2026-11-05.md) |
| 26 Nov | One write to the USB switch chip removed the replug. | [Route run](../reports/S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) |
| 28 Nov | First storage write. Stock Android and a second mainline boot read it back. | [ML060 and ML061](../reports/S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md) |
| 29 Nov | `native_data` mounted read-only, then one marker written. | [ML067](../reports/S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md) · [ML069](../reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) |
| 1 Dec | Wi-Fi joined the home network and reached an HTTPS server. | [Wi-Fi study](../reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-mainline-station-reach-a-public-https-endpoint) |
| 2 Dec | Installed Debian ran as PID 1 from a read-only disk, with SSH over the LAN. | [Installed network](../reports/S22PLUS_INSTALLED_NETWORK_2026-12-02.md) |
| 3 Dec | A common base image, and all eight CPUs. | [Base v1](../reports/S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) · [SMP](../reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md) |
| 13–14 Dec | Hands-off return after a deliberate stall. A dark panel seen by the maintainer. | [Stall trial](../reports/S22PLUS_W3_USB_2026-12-13.md) · [Panel](../reports/S22PLUS_SESSION_OLED_2026-12-14.md) |
| 23 Dec | Wi-Fi stall traced to packet ID 0. | [Run 20](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-20-id-0-allowed-again-stall-at-976-packets-cause-proved) |

[Project history](../overview/PROJECT_HISTORY.md) tells why the direction changed.

## Earlier work on Samsung's vendor kernel

From July to October 2026 this phone ran Samsung's Linux 5.10.226, first
with our own `/init` as PID 1 and then with Debian. That line ended when the
project chose mainline on 27 October. Its results stand, each within its own
run. Its open points are kept as they were.

### Pictures

- [Display](S22PLUS_DISPLAY_VISUAL_EVIDENCE.md): photos and clips of P353 to P361, ordered as a comparison.
- [Boot HUD](S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.md): PID 1 drawing its own status text, P376 and P384.

### Proved

- **Rebuilt kernel.** A Full-LTO kernel built from Samsung's matching source
  booted the FYG8 Android.
  [R3C1](../reports/S22PLUS_FYG8_R3C1_LIVE_RESULT_2026-07-12.md)
- **Our `/init` accepted as PID 1.** The kernel executed it and left one exact
  marker. That marker alone did not show the first userspace instruction. The
  USB results below did.
  [R4W1-D](../reports/S22PLUS_FYG8_R4W1D_F1_LIVE_PASS_2026-07-21.md)
- **USB serial from PID 1.** First the
  [banner](../reports/S22PLUS_FYG8_P325_F1_ACM_PRIMARY_PASS_2026-09-02.md),
  then [two-way traffic and BusyBox](../reports/S22PLUS_FYG8_P326_F1_BIDIRECTIONAL_USB_BUSYBOX_PASS_2026-09-02.md),
  then [three framed commands](../reports/S22PLUS_FYG8_P327_F1_FRAMED_EXEC_FIXED_COMMANDS_PASS_2026-09-02.md).
- **Authenticated sessions.** [P3.30](../reports/S22PLUS_FYG8_P330_F1_AUTHENTICATED_COMMAND_PASS_2026-09-03.md)
  ran three commands. [P3.35](../reports/S22PLUS_FYG8_P335_F1_ATTENDED_RESIDENT_PASS_2026-09-04.md)
  ran three sessions with nine commands, all with exit status zero.
- **Read-only shell.** [P347](../reports/S22PLUS_FYG8_P347_OUTPUT_TIMING_PREPARED_2026-09-06.md)
  passed five sessions. [P348](../reports/S22PLUS_FYG8_P348_RETAINED_SHELL_PREPARED_2026-09-06.md)
  passed six sessions with 18 commands and a 120-second idle, then five later
  actions. Its last witness came 390 seconds after the start, not an hour.
- **Display control.** P353 to [P361](../reports/S22PLUS_FYG8_P361_REPEATED_FRAME_PREPARATION_2026-09-07.md)
  proved the commands and the rollback. The clean picture was observed by the
  maintainer and filmed, not read back.
- **Root console and status HUD.** [P375](../reports/S22PLUS_FYG8_P375_ROOT_CONSOLE_H0_2026-09-09.md)
  gave PID 1 an authenticated root command console.
  [P376](../reports/S22PLUS_FYG8_P376_BOOT_HUD_H0_2026-09-09.md) drew the status
  text beside it. The picture is again an observation.
- **Native round trip.** [P384](../reports/S22PLUS_FYG8_NATIVE_ROUNDTRIP_FOLLOWUP_V2_H0_2026-09-10.md)
  installed one image, went to Download, installed the same image again and
  returned to Android. What caused each arrival in Download is unproved.
- **First reusable native image.** [P385](../reports/S22PLUS_FYG8_NATIVE_BASELINE_V1_H0_2026-09-10.md)
  proved reconnecting within one boot, on two boots. It was not a permanent
  installation.
- **Thirty minutes of native PID 1.** [P386](../reports/S22PLUS_P385_EXIT_P386_F1_PREPARATION_2026-09-11.md)
  passed four authenticated checks over 30 minutes 25 seconds.
- **The storage split.** A native partition was
  [created](../reports/S22PLUS_NATIVE_GPT_128G_LIVE_2026-09-15.md),
  [enlarged](../reports/S22PLUS_ANDROID32_LIVE_2026-09-16.md) and
  [formatted with ext4](../reports/S22PLUS_NATIVE_EXT4_FIRST_RUN_2026-09-17.md).
  A test file survived into a fresh boot.
- **Debian as PID 1 from that partition.** [P410](../reports/S22PLUS_DEBIAN_HANDOFF_P410_FIRST_RUN_2026-09-30.md)
  reached Debian's init but no service. [P456](../reports/S22PLUS_DEBIAN_MINIMAL_P456_RUN_2026-10-24.md)
  was the first full boot to SSH and watched services for 120 seconds.
- **Debian across a reboot.** [P458](../reports/S22PLUS_DEBIAN_REBOOT_P458_SUCCESSOR_RUN_2026-10-25.md)
  passed two boots, [P459](../reports/S22PLUS_DEBIAN_CRON_P459_RUN_2026-10-25.md)
  kept the result of a cron job, and [P462](../reports/S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md)
  kept an installed package.
- **Recovery that never repeats a transfer.** P3.19 closed healthy although the
  experiment gave no USB proof. On the host, its
  [USB plan](../reports/S22PLUS_FYG8_P319_SSUSB_UDC_PLAN_CLOSURE_H0_2026-08-24.md)
  was complete: 73 rows with no missing dependency.

### Observed, failed or left open

- Samsung's own USB serial worked in [stock Android](../reports/NATIVE_INIT_V3403_S22PLUS_O0_STOCK_USB_CONTROL_LIVE_2026-07-10.md)
  for 128 exchanges. It was the control for the later failures.
- P3.23 and P3.24 looked silent because of faults in the PC tools. P3.36 to
  [P3.39](../reports/S22PLUS_FYG8_P339_INITIAL_CAPTURE_INCIDENT_2026-09-05.md)
  showed banners but no authenticated session.
- P3.15 proved that its restart functions ran. It did not prove a USB connection.
- [P349](../reports/S22PLUS_FYG8_P349_RAM_WORKSPACE_PREPARED_2026-09-06.md), a RAM
  workspace, was only tested on the host. Both live attempts stopped before any transfer.
- P363, P364 and [P365](../reports/S22PLUS_FYG8_P365_ARM64_AND_PERSISTENCE_PREPARATION_2026-09-08.md)
  did not prove a native way into Download. In P365 the maintainer saw it happen
  without touching the phone.
- After P386, a [long native stay](../reports/S22PLUS_NATIVE_RESIDENT_D0_2026-09-14.md)
  stopped answering its serial console. The cause was not found.
- [P401](../reports/S22PLUS_DEBIAN_P401_FIRST_RUN_2026-09-23.md) and
  [P404](../reports/S22PLUS_DEBIAN_INSTALLED_BOOT_P404_FIRST_RUN_2026-09-23.md),
  the first Debian attempts, never appeared on USB.
- [P463](../reports/S22PLUS_DEBIAN_APT_P463_RUN_2026-10-27.md), `apt` over USB,
  failed because the PC tool could not read a Korean network name.
- Why write-combined framebuffers looked corrupted and cached ones did not is
  unproved. So is a full account of the USB start-up on the vendor kernel.

### Record keeping

- [Version, candidate and run names](../operations/S22PLUS_FYG8_VERSIONING.md)
- [Run ledger](../operations/CAMPAIGN_LEDGER_S22PLUS.md) · [evidence index](../reports/S22PLUS_FYG8_NATIVE_PID1_USERSPACE_EXPERIMENT_EVIDENCE_LEDGER_2026-07-22.md)
- [P3.19 USB audit](../reports/S22PLUS_FYG8_USB_COMPREHENSIVE_INVESTIGATION_AUDIT_H0_2026-08-30.md)
- P3.19 tools: [post-live decoder](../../workspace/public/src/scripts/revalidation/s22plus_fyg8_p319_postlive_decoder.py) ·
  [kmsg prototype](../../workspace/public/src/scripts/analysis/s22plus_fyg8_p319_kmsg_record_envelope.py)

## Where the rules are

The [S22+ lean contract](../operations/S22PLUS_LEAN_CONTRACT.md) governs new
runs. The [older target contract](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md)
is history. This page gives no permission to touch a phone.
