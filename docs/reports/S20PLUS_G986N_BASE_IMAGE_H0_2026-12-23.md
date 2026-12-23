# S20+ RAM server base · 23 December 2026

**PASS_GO for the offline build only.** Use this SM-G986N / y2q / G986NKSS8IYC2 image for a future **attended** comparison. Keep **return_seconds = 660**. No run is authorized here.
It ships local CPU thermal protection, bounded EPSS scaling, conditional camera RAM release and a writable benchmark area.
**APSS watchdog omitted.** A hang can still require physical Download keys. Do not use this as an unattended server or a charging test.

The [run 6 baseline](S20PLUS_LEAN_RUNS_2026-12-23.md#run-6-first-ssh-login-on-mainline) worked on the phone. This derivative has only run in parts under QEMU.
No phone, physical USB, ADB, Odin, live session, grant or runner was used. The new kernel and released memory require attendance under the [S20+ contract](../operations/S20PLUS_LEAN_CONTRACT.md).
The panel and battery temperature are outside this CPU monitor. Check power and physical recovery separately. Stop and isolate power on known danger.

## Package and evidence

[Sources](../../workspace/public/src/mainline/s20plus_y2q_h0/base/) extend the [RAM SSH builder](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-ssh/).
Private root is `workspace/private/analysis/s20plus-y2q-usb-ssh-base-20261223/`. Only its top-level `packaged/` contains the selected pair.
Use its matching SSH credentials and link configuration. The old connection helper points at run 6. Do not mix the two.
Use `release-*`, `size-limit/`, `summary.json` and `audit.json` for results. Trial builds and preliminary logs are superseded.

| Measured artifact | Bytes | SHA-256 |
|---|---:|---|
| packaged/AP.tar.md5 | 11069481 | 5e5bdd2801911acc9880723d0ceff3fe9f39aa5031aec0fd1cfb882a5beb0599 |
| packaged/pair.json | 1661 | f558a2c94f26531150b6aa9d1f0d4ac05c7ee6f1184147d5ce60a43ac2b30908 |
| packaged/boot.img | 67108864 | 3e1674345457d2df90900abc495e605f1db06823209378088a04ce6af74f751d |
| Original rollback AP | 25835561 | 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2 |
| Original Magisk BOOT | 67108864 | d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc |
| Handoff | 11708424 | e890a2755338d1884ca9dfe3e68851a116f0a658b6e5c42f1550c59c535a4ea6 |
| Board DTB | 150215 | 5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced |
| Compressed initrd | 3460721 | fcb91e1045b90fe2c7c5edefdd08d33978701429c3061398633362de8d9c09e5 |
| /init | 598112 | 0901bb41bca16c7784378b06006e0448e8c2f025607a1e90e5ebe6004f0f9b5f |
| /bin/bench | 597920 | 9ad94fd3b6c8435f52cce904031315b2a3b6c25305d0151136508b58ee2551e5 |
| Board Image | 5933064 | a85dc6dfc63edd78e67d73c954c821335b73bc041580a8d1289ad7b9482f3c8f |
| Model Image | 6418440 | a2c43f463fe2f75203ff2716b7fd258e26a06785b8a72aafa65f3952ca0879da |
| Board .config | 73199 | 8300acb212fc6ea31d85ffec96224684b7ae5b827e30d5df14197168ac973dd1 |
| Model .config | 80421 | 5482d04630adcd6f0ad7f506f8a3445dcfcab35099f8b7141417ead66428985b |

**Measured on host.** Both AP trailers verified. Each has one regular boot.img.lz4. The candidate member is 11,061,808 bytes.
The rollback entry equals runs 4 and 6. Its actual AP, member and decoded image match their receipts.
The controller reader digest is unchanged. No new reader or guest storage driver was added.
Both ramdisk copies match the rebuilt 46-entry archive. The 4 MiB limit has 733,583 bytes spare.
Android components end at 16,756,736. AVB starts at 16,760,832 and occupies 2,112 bytes. Both fit the 64 MiB BOOT.
The arm64 runtime extents are 6,356,992 and 6,881,280 bytes. The builds ran sequentially with at most six jobs.
The new private directory measured 4.99 GB before cleanup and 1.05 GB afterward. Both source copies differed from the retained parents only in the Makefile, three base sources and trial header.
Cleanup kept the configs, images, symbol maps, logs and packages. Rechecking the retained package and evidence passed. No job-owned QEMU remained.
The kernel retains the original PON store, route witness, GENI and DWC3. The virtual peer and fault controls are absent from the board payload.

## Order at boot

Source-derived from [monitor](../../workspace/public/src/mainline/s20plus_y2q_h0/base/base.c), [EPSS](../../workspace/public/src/mainline/s20plus_y2q_h0/base/epss.h), [heap](../../workspace/public/src/mainline/s20plus_y2q_h0/base/heap.h) and [guardian](../../workspace/public/src/mainline/s20plus_y2q_h0/base/guardian.inc).
Only this partial order is guaranteed. The new hardware paths do not run on the synchronous driver probe path.

1. The original loader composes the board and stock reservations. Linux reserves the dynamic pools normally. The new late initcall starts a sleeping monitor and publishes a PID 1 status file. No APSS access occurs.
2. PID 1 arms the guardian and mounts runtime filesystems. The guardian's first status read wakes the monitor. It logs thermal start, maps TSENS0 TM only, checks controller faults, then samples IDs 1 through 14 in order.
3. The first valid cool sweep publishes a timestamp. Fourteen Linux thermal zones expose cached CPU and cluster samples. The guardian admits the existing gadget and mux path only on fresh success. ACM still links before NCM. Only a verified or already-USB route and configured UDC can admit Dropbear.
4. After zone registration the monitor queues EPSS, then RAM, on separate threads. Their actual first accesses and the admitted USB work can interleave. Each worker logs its start first. Neither owns the return timer.
5. EPSS checks DT, CPU topology and the XO and alternate clocks. It maps three domains. Per domain it reads enable, per-core mode, frequency and voltage rows, then inherited request indices. Only after all three pass does it vote minimum in domain order, checking readback, then register CPUFreq.
6. RAM checks the allocation and all page descriptors before writing. It fills the heap, waits one second, verifies the entire pattern, then releases it. Refusal or mismatch keeps it reserved.
7. The guardian polls cached status every 200 ms. It freezes the slot at 344 s and requests Download at 354 + 6 × slot seconds. A configured service uses 552 s even after disconnect. The [reference timing](S20PLUS_G986N_USB_SSH_H0_2026-12-23.md#service-and-return) estimates 591 s including firmware. This is not a bound.
8. On thermal stop or deadline, the guardian closes shared admission and signals all disposable guest processes before the single existing PON transaction. Only verified readback permits restart. No replay follows failure or uncertainty.

## What changes on the handset

**Thermal.** All six stock trees map the eight large-core sensors to cpu7-notify at 75 °C with 5 °C hysteresis and isolation at 110 °C. The [stock ledger](S20PLUS_G986N_SERVER_BASICS_H0_2026-12-23.md#minimum-monitoring-path) distinguishes those trips from user zones.
Use the [S22+ server](S22PLUS_SUSTAIN_2026-12-14.md) CPU entry and stop limits. Require **below 45 °C at entry**, warn at **60 °C**, stop at **70 °C**. A jump to stop never waits for another sample.
Every 200 ms check all 12 CPU and two cluster channels. Reject a missing valid bit after 20 ms per word, controller or sensor faults, values outside 5–120 °C, lost status or a sweep age of 700 ms. The first status has a three-to-four-second startup allowance.
The polling adapter uses the v2 signed 12-bit reading at 100 m°C per step. No SROT, QFPROM, IRQ setup, trip writes or second controller. It cannot detect a frozen converter that continues to assert valid plausible data. No thermistor or gauge safety claim.

**CPU.** The three policies cover CPUs 0–3, 4–6 and 7. The small `y2q-epss` driver uses the SM8250 hardware layout in 6.18 `qcom-cpufreq-hw.c`. The generic driver's early probe is disabled.
Only firmware LUT rows also present in the board OPP table qualify. Demand the expected 19.2 and 600 MHz clocks. Exclude single-core boost rows and the highest normal row.
The hard ceiling is the highest remaining row at or below **1,200 MHz and the lowest inherited vote in that domain**. A single surviving row pins that policy. The governor is `conservative`.
No new interconnect, voltage, regulator or boost votes. Any inadmissible domain prevents all initial writes. A failed write readback blocks further votes there. Registration failure after minimum votes can leave them in effect.
The actual tables, per-core mode, resulting caps, throughput and even successful registration are unmeasured. Reported frequencies describe requested rows.

**Idle.** Run 6 reports PSCI 1.1 and OS-initiated support. In 6.18 `drivers/firmware/psci/psci.c` requests platform coordination at initialization. Raw −3 means DENIED in `include/uapi/linux/psci.h`.
The later OSI topology message and failed cpuidle device creation are separate. The log does not identify which firmware precondition failed or show a CPU7 collapse. Retain `cpuidle.off=1`, ordinary WFI and no suspend.
Run 6 has four Cortex-A77 r1p0 cores. Both kernels enable CONFIG_ARM64_ERRATUM_1508412 for the kernel portion of erratum 1508412. It orders PAR reads. The complementary firmware mitigation is unknown. No claim that this resolves the FE hang.

**Watchdog.** The [watchdog analysis](S20PLUS_G986N_WATCHDOG_RETURN_H0_2026-12-23.md) found no demonstrated Samsung destination after a bite, retained one-use guard or independent rescue boot.
A normal reset could boot the still-installed candidate again. Firmware may instead enter dump handling, wait for keys or write storage. Attendance alone does not resolve that risk.
Keep WATCHDOG and QCOM_WDT off. No new secure call, early arm, reason pre-latch or panic writer. The existing SCM path is unchanged. The watchdog test models feed expiry only.
An attended trial of this **watchdog-free** image is reasonable with a verified original restore and physical fallback. A total kernel hang, fatal MMIO fault or stalled shutdown can defeat the timer.

**RAM.** Run 6 measured 10,619,680 KiB MemTotal. The ten “OVERLAP DETECTED” pairs are among the eleven reusable pools with “compatible matching fail” below. No evidence here justifies removing any fixed board reservation.

| Reservation | Requested | Cost inferred from run 6 and Linux 6.18 |
|---|---:|---|
| ADSP, SDSP, CDSP, dump, SP, user-contiguous | 96 MiB | Released |
| QSEE, TA, secure display, WLAN, default CMA | 352 MiB | Released |
| Mailbox | 128 KiB | Held, no-map, unchanged |
| Dynamic camera | 1,024 MiB | Held in run 6. Eligible for release only after this test |

CMA is off. `kernel/dma/coherent.c` rejects reusable pools. `drivers/of/of_reserved_mem.c` frees them on that error but keeps records for the later overlap check. Reused ranges explain the messages. A missing handler for camera instead leaves its allocation held.
The [RAM ledger](S20PLUS_G986N_SERVER_BASICS_H0_2026-12-23.md) and the six outputs agree on the dynamic request. It has no phandle, driver or compatible consumer. The image has no camera or ION client. External DMA inactivity is inferred, never proved by a short pattern test.
Only the exact run 6 location and geometry qualify. The worker checks 262,144 reserved, mapped, single-reference pages and compares 134,217,728 distinct 64-bit words while held. Logs give counts only. A successful release should add 1,048,576 KiB before other differences. This remains untested on the phone.

## Measured in QEMU

* 97 actual handoff cases passed. All 64 slots, six DT cases and four positive controls returned from unflatten. The other 23 refused as expected. A separate padded 4 MiB handoff passed six DTs and five refusals. It was never packaged.
* The payload fixtures use the real initrd with an isolated virtual peer and a separate model kernel. They exercise the return store, synthetic registers and a 2 MiB dynamic camera allocation. They cannot validate the phone's buses, firmware, charging or full heap.
* Entry at 45 °C returned at 0.835 s before service. A 60 °C warning preceded the 70 °C stop. Hot, missing and zero readings each requested return at 8.187 s. A stalled sampler triggered return at 8.799 s.
* Hot plus lost PON verification killed the service, attempted one write and never restarted. Missing PON had zero writes. Ordinary failed and lost writes each had one. The virtual 30 s timer expired 30,048 ms after its last simulated pet. It caused no reset.
* A normal heap verified 262,144 words and released 512 pages. A mismatch in the last word released zero. An invalid boost request refused scaling. A blocked probe still allowed the 552 s return.
* Additional combined fault test passed key-only login, PTY, negative authentication, ACM witness and benchmark with the frequency probe stuck and the heap retained after mismatch. That extra guest stopped after login checks.
* The normal login checked all 14 zones, three synthetic rows, a 1,171,200 kHz cap, conservative governor, one listener, no default route, UID 1000 and exit 37. Wrong keys, wrong server and passwords failed. The PTY returned 23.
* Configured route, already-USB, service crash, kill and hang retained 552 s. No UDC, wet, stuck bus and no enumeration retained 360, 546, 354 and 474 s. The full SSH guest issued its single request at **552.015 s** and restarted.
* Independent H0 review passed after removal of a duplicate CPUFreq attribute and shared termination across fork, including failed resets. Logs and hashes are private.

Run `bench` manually as lab over SSH. It uses one allowed CPU at a time, reports integer iterations per second, times 64 MiB of copying, checks 8 MiB and verifies a 16 MiB SHA-256 stream through static BusyBox. Pipe and startup costs count. No automatic benchmark. The alarm is 15 s.
The executable tmpfs is 32 MiB with sticky permissions, nosuid and nodev. VM tests copied and ran the benchmark there. BusyBox supplies ps, ip and top. This build lacks taskset. The benchmark sets its own affinity.

## External checks

All web material was read as public technical evidence on 2026-12-23. “Seen” dates identify undated or moving results. No downloaded code ran. Direct lore searches returned no usable pages. The mail references below use indexed mirrors.

| Assessment | Evidence and local check |
|---|---|
| Confirmed | [Arm DEN 0022C §5.17, 2015](https://documentation-service.arm.com/static/5f905b78f86e16515cdc1fca#page=54) permits denial when the other processors are not off on the OSI to PC transition. Checked against the run 6 return code and 6.18. Exact cause unknown. |
| Contradicted | [Unsupported PC mode patch, 2026-10-29](https://lists.openwall.net/linux-kernel/2026/10/29/2333) treats −1. That explanation does not match this firmware's −3. |
| Confirmed | [Arm A77 notice, 2022-10-20](https://documentation-service.arm.com/static/636935c54e6cf12278ad8999#page=4) and [Linux 6.18 errata](https://origin.kernel.org/doc/html/v6.18/arch/arm64/silicon-errata.html) match local Kconfig, cpu_errata.c and run 6 revision. |
| Confirmed | [Upstream SM8250, 24f91aae](https://linux.googlesource.com/linux/kernel/git/torvalds/linux.git/%2B/24f91aae050e10d3744a75bb3c93d357dd54f44e/arch/arm64/boot/dts/qcom/sm8250.dtsi) and [Android v2 fields, 0fc75219](https://android.googlesource.com/kernel/common/%2B/0fc75219fe9a3c90631453e9870e4f6d956f0ebc/drivers/thermal/qcom/tsens-v2.c) agree with the composed IDs and local valid bit. |
| Confirmed | [EPSS discussion, 2020-04-20](https://lists.openwall.net/linux-kernel/2020/04/20/1575) agrees with the actual board compatible and local hardware driver. [SM8250 bark, 2023-11-03](https://lists.openwall.net/linux-kernel/2023/11/03/947) concerns interrupt triggering. It gives no Download guarantee. |
| Plausible | [LUT readout proposal, 2026-12-23](https://lore-kernel.gnuweeb.org/all/20261223-qcom-cpufreq-hw-fixes-v1-3-5ac11efbcc23%40oss.qualcomm.com/) describes 288 versus 300 MHz at GPLL0. Checked 6.18's multiplier and alternate path. No phone rate observation. |
| Plausible | [S20 FE stage 14, seen 2026-12-23](https://github.com/ben443/r8q-linux) reports a CPU7 wake failure and disables deep idle on 4–7. Local DT has collapse states. No equivalent y2q failure was observed. |
| Contradicted | [Note20 Ultra port, seen 2026-12-23](https://github.com/Glaysia/c2q-arch) repeats the FE board and failure description. It supplies no independent c2q confirmation. [LineageOS FE inventory, seen 2026-12-23](https://lineage-wiki.mainlining.org/devices/r8q/variant2/) lists 4.19. Neither validates y2q 6.18. |

## Useful later

* [linux-next TSENS Kconfig, seen 2026-12-23](https://kernel.googlesource.com/pub/scm/linux/kernel/git/mda/linux-next/%2B/refs/heads/master/drivers/thermal/qcom/Kconfig) and [bin filtering proposal, 2026-10-02](https://lists.openwall.net/linux-kernel/2026/10/02/1033). Compare dependencies before enabling interrupts. Local 6.18 couples the full driver to QFPROM on Qualcomm. The proposal targets other SoCs.
* [postmarketOS SM8250, 2023-03-27](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/3981) and [Tab S7 6.18 port, 2026-10-13 baseline](https://github.com/Iamtianyuyang/steamos-tabs7). Compare downstream deltas before adding storage. Neither was tested here.
* [S20 x1q patch, 2025-09-05](https://lists.openwall.net/linux-kernel/2025/09/05/1793) and [SC-51A Debian, 2026-12-15](https://zenn.dev/yokotoku/articles/38d70b71781037?locale=en). The latter reports rapid throttling in the closed case. Local board identity differs. Measure sustained clocks and cell temperature separately.
* [Asahi Linux 7.2, August 2026](https://asahilinux.org/2026/08/progress-report-7-2/) distinguishes shallow and state-losing idle. The Apple mechanism is board-specific. Check local PSCI residency and wake behavior before any deep idle trial.

## Traps seen elsewhere

* [Tab S8+, 2026-09-22](https://github.com/aaronsb/sm-x800-linux) reports a reset loop tied to early copy alignment. [S22, 2026-10-18](https://github.com/cammo1997/SM-S901E-Linux-Part-Working) describes board-specific PHY fixes. These are peer reports. Our strict alignment and handoff cases passed. The y2q PHY was left intact.
* [S22+ sustain](S22PLUS_SUSTAIN_2026-12-14.md) lost control admission five times and had three incomplete LAN measurements. [Soak run 2](S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) distinguishes a banner from login. Keep witness, authenticated command, return and restored health separate.
* [S22+ DVFS](S22PLUS_CPU_DVFS_2026-12-14.md) found short burst gains and higher heat. A speed estimate here cannot set a sustained server limit. A healthy timed return proves neither hard-hang recovery nor charger safety.

## Phone result and fix

**Base2 supersedes the original image for the next attended comparison.** The operator reported healthy closure at 17:07 after no USB or ACM. Download took 41.8 s. Subtracting the measured 41.1 s overhead suggests a request near 0.7 s. This fits a first-sweep refusal. No surviving evidence identifies the branch.
[Run 8](S20PLUS_LEAN_RUNS_2026-12-23.md#run-8-first-readings-of-the-inherited-hardware-state) had 25 valid sensors at 34.5–38.3 °C around 10 s, with ready words 9 and 8. It did not sample the earlier instant or the critical interrupt word. Linux 6.18 tsens-v2.c lines 118–138 and tsens.c lines 576–585 separate interrupt status and clearing from sample validity. A stale interrupt, warm boot or incomplete conversion remains plausible.

[Base2](../../workspace/public/src/mainline/s20plus_y2q_h0/base2/) admits USB and SSH without waiting for TSENS. The first 14 raw words, controller status, ready word and peak go to the kernel log. ACM keeps the accepted prefix and appends `th` and cumulative hex `flags` (01 controller flags, 02 ≥45 °C, 04 sensor flags, 08 invalid, 10 ≥70 °C). Initial `th=0` means no stop latched. The observer can finish before a later reason appears.
Only two consecutive sweeps with a valid peak ≥70 °C can stop the first 20 s. Thereafter five seconds without a complete valid sweep or guardian status also ends service. Heat always takes priority. Observation loss stops workloads while ACM can still report the reason. Optional zone export, CPU and heap failures stay local.

| Reason | First request time in guest seconds |
|---|---|
| H · confirmed hot | Immediately, possibly before ACM |
| N · no complete sweep yet | 38 |
| L · previously valid, then lost | 44 |
| G · guardian status unavailable | 50 |

Later losses use the next slot of that reason, repeating every 18 s without extending the ordinary deadline. Configured return remains 552 s. Keep **return_seconds = 660**.
CPU ceilings are **1,804.8 / 1,862.4 / 1,862.4 MHz**. Only stock four-core LUT rows matching board OPPs qualify. Boot votes no longer cap the policies. Samsung's cpufreq driver writes EPSS directly. The upstream driver also votes DDR and L3 through OPPs. Base2 adds no separate bandwidth or CX vote. Sustained throughput and actual frequencies remain unproved.

Private output is `workspace/private/analysis/s20plus-y2q-usb-ssh-base2-20261223/packaged/`. AP SHA-256 `20858f0d7e1091e8f3cc7152b231345fdf9d86152d16013ff7c52bf0b7e40311`. Pair SHA-256 `ac99cf13d0f857adabafbbccdf63d6109ba16c056ebf7d54740877eb04c42211`. Use the adjacent base2 keys and link.env.

**PASS_GO for base2 H0 only.** Independent review and 32 complete payload cases plus impaired login passed. Sticky controller bits, 69.9 °C entry, sensor flags, delayed validity and one hot sweep all retained USB and the normal deadline. Two hot sweeps from boot requested return at 0.835 s. The authenticated SSH case reached 552.003 s of accelerated guest time. All 97 handoff and 11 size checks passed with the original rollback. The new image has no handset result.
