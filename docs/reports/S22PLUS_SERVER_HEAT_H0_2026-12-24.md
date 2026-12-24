# S22+ server6-short heat rehearsal · 24 December 2026

**HOLD for phone use. H0 only, SM-S906N g0q FYG8, Linux 7.2.11.** A sampled 65.7 °C requests maximum cooling and allows work to continue. Sustained handset performance is unknown. Only the 30-minute server6 profile changes thermal policy. The six-hour study retains its pinned kernel and 65 °C stop because its [host observer](../../workspace/public/src/platform/soak12h/classify.py) requires that ceiling. Version that observer before expanding.

## What ended the run

**Confirmed.** The sole export preserved only minute 0 (448 bytes, uptime 62 s, 38.6 °C CPU, 29.4 °C cell, 233 ms maximum probe). The 361-entry minute history lived in RAM. The authenticated +300 s ring pull preserved eleven 30 s snapshots from 61.131 to 361.131 s, CPU 37.9–40.7 °C and cell 29.4–30.6. CPU6 bottom, CPU7 middle and CPUSS1 tied at 39.3 °C in the last row.

At 519.983 s, S4_END reported **65,700 ≥ 65,000 m°C**. Printk followed 6 ms later. The 1,536 ms age belongs to the service probe. The CPU loop sleeps up to 200 ms between sweeps, checks the previous loop start against 750 ms and requires a complete sweep in under 200 ms. The decision preceded the post-read freshness check. Hardware age and scheduling delays are unknown.

**Inferred.** The 26.4 °C rise over 158.852 s averages 0.166 °C/s. The preceding successful sweep had to be below 65 °C. Burst speed is unknown. The terminal 17-channel maximum lacked an index and never reached the minute ring. CPU7 middle peaked [on a different run](S22PLUS_CPU_DVFS_2026-12-14.md). Sensor and cluster here are unknown. Apt is operator context. No S4_COOL appeared in 304 console lines or the early journal. The kernel rate-limits these transition messages. A burst could outrun the 250 ms worker. Cooling action remains unproved.

**Closure.** Verified the service HMAC without accessing the S3 receipt. The window ran from 101.046 to 520.104 s, with 38,603 blocks, 24 flushes, zero failed or pending commands and read-only flags 7→4→7. Phase 4, stopped 1/0, release and verification both zero and release state 4 exclude verified promotion. The operator reports A stayed selected. Both links were lost. Android closed healthy.

## Limits for the operator

| Control | Previous | Short rehearsal |
|---|---|---|
| Kernel poll after initial 4 s delay | 250 ms | 50 ms plus work and scheduling |
| Raise at °C | 58 / 60 / 62 / 63.5 | 50 / 54 / 58 / 62 |
| Remaining nonboost span above minimum, policies 0/4/7 | 70 / 45 / 20 / 0% | 60 / 35 / 15 / 0% |
| CPU7 ceiling when cool | Released | 1,800 MHz maximum at every level |
| Release one level per 2 s | Below 54 °C | Below 47 °C |
| CPU stop including startup | One ≥65 °C | Three consecutive valid maxima ≥70 °C, 50 ms between scans |
| Active disk drain | None | Three consecutive maxima ≥68 °C, ≥50 ms apart. Up to 10 s to close |
| Battery, gauge, watchdog, missing CPU sensor | Stop outside [0,45) °C or SOC ≤35%, gauge age <35 s, feeds every 5 s, ping age <15 s, failed sweep stops | Unchanged |

The kernel rounds [ceilings](../../workspace/public/src/platform/base_v2/resident_ram/server_heat.h) down to available nonboost rows. A missed reading also requests minimum. No hardware trip, charging, feed or recovery change. Thermal sysfs reports m°C. TSENS v2 encodes signed 12-bit tenths (−204.8…204.7 °C representable). The station accepts 1,000…125,000 m°C inclusive and fails on a missing channel. These are lab limits. Q8.8 SOC still saturates at 100% across the full unsigned 16-bit range.

**Orderly close.** A latched drain refuses new work and lets an in-flight package return. The shell relay and login banner show `Thermal shutdown check=cpu_mc` with the measured value and limit. Expect a hangup. A hard stop may beat the message. Normal exit still needs the package probe, sync, hash, live check immediately before publication, unmount and verification. A timeout after rename cannot undo selection. Verify the slot on return, even if apt finished. The terminal cause records `cpu_drain_mc` or `cpu_mc`. A confirmed high also logs the zero-based zone index and scan duration. No extra time on a battery, watchdog, sensor or hard CPU stop.

## What the vendor actually configured

FYG8 live FDT under /soc/thermal-zones agrees with the [sensor census](S22PLUS_THERMAL_SENSOR_CENSUS_H0_2026-09-13.md). Four CPUSS maps target CPU0 and nine CPU4–7 channels target the shared cluster voltage device at 80 °C with 2 °C hysteresis. The four little CPU zones lack that trip. Core emergency entries are 110/10 °C with pause maps for cores 0–3 and 5–7. Reset monitor is 115/5, engine and HAL 125/1, all tagged passive. These do not establish a silicon reset temperature. EPSS exposes three DCVSH IRQs. Vendor qcom-cpufreq-hw.c polls the limit at 4 ms during mitigation. No numeric LMH thermal setpoint was recovered.

The FYG8 vendor image's thermal-engine.conf is 84 bytes of comments. Stock wired battery transitions are 42 °C warm and 50 °C overheat. The charger sensor uses 48/46 °C. Checked against sec_battery_dt.c and sec_battery_thermal.c. Stock runtime overrides remain unknown. Our 45 °C cell stop sits between the two wired transitions.

[SM8450 source](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/qcom/sm8450.dtsi) matches local 7.2.11 and the delivered DTB on 13 CPU zones with passive 90/95 °C (2 °C hysteresis), critical 110 (1 °C), no CPU cooling maps. Four CPUSS zones have 125/115 passive. A passive trip alone cannot demonstrate a cap. The [S20+ reference](../../workspace/public/src/mainline/s20plus_y2q_h0/base_v1/init/base.c) counts two 70 °C peaks around 200 ms apart.

## Validation

- [Compiled replay](../../workspace/public/src/platform/base_v2/diskroot/slots/heat_test.inc) accepted the 11 original rows. Substituting only the terminal CPU peak into the last healthy row selected level 4 without shutdown. Host and ARM64 builds passed. Host checks covered threshold edges, failed reads, release, expiry, battery, gauge and return states.
- Illustrative five-second Euler model, 5 ms steps, heat fraction 0.15 + 0.85 × squared frequency ratio. The eight-worker fit to 38.6→65.7→70.1 °C at 0/1.993/3.594 s uses a 1.154 s time constant, 32.96 °C rise and assumed 20/45/35% group weights. A deliberately fast prime burst assumes 40 °C start, 41 °C rise and 200 ms time constant. Peaks uncapped → controlled were 71.1→54.0 and 81.0→56.1 °C respectively. This omits heat soak, scheduling and OPP rounding.
- Server4 QEMU passed model and QoS release, isolated spike, confirmed heat and stale health with armed return. Server4 short and server5 floor/short require normal priority and refused this nice session. No timing qualification. Server5 and legacy storage donors reproduced.
- **Server6 suite failed its added verified-close case.** The original 32 service cases completed, including two cuts and recoveries. Injecting the drain latch during tree unpack displayed the warning and finished apt. The 10 s deadline refused late publication (12.356 s on the last run). Read-only fsck passed. Debugfs on the first refusal showed A selected, B pending and tree only in B.
- When the VM latched heat just before publication the selector still changed. Final readback exceeded 10 s on all three attempts (10.474 / 11.217 / 11.556 s). The last record had phase 6, error 110 and no pending I/O. Read-only fsck passed, B was selected with tree and no pending marker. Treat this as a completed change with a failed acknowledgment. Do not replay. The simulated clock separately tested an in-time verified state and exact expiry. Keep the bound. Measure hash and readback separately before reconsidering the reserve.
- Independent static review passed for short H0 after fixes to inspection cancellation, admission and deadline recheck. The unchanged configuration and symbol versions matched. GCC `-fmacro-prefix-map` from this `l2ro/src` to the original diskroot build path reproduced the exact pinned UFS module.

Private `workspace/private/server6/build-0wupxxwo/rehearsal-server6-short/` contains the kernel, DTB and **disabled** 22,706,730-byte archive. Verified 845 members, zero checkpoint key, loader receipt chain, 20 loader cases, 1,051 aligned copies, EL1–3 and two identical temporary packages. No seal, AP delivery, S3 receipt access or device action. Retained 74.1 MiB including logs. Before any phone run resolve the failed verification case, qualify timing at normal priority, then separately seal. Require attendance and [explicit storage approval](S22PLUS_SERVER6_H0_2026-12-24.md) beyond BOOT.

## Useful later

All external pages checked 2026-12-24. None establishes FYG8 safety.

- [Thermal ABI](https://docs.kernel.org/driver-api/thermal/sysfs-api.html) and [TSENS](https://github.com/torvalds/linux/blob/master/drivers/thermal/qcom/tsens.c) checked against local sysfs and conversion code. Capture per-zone temperatures, cap_kHz, qos_errors, actual policy ceilings, workload time, probe gaps, cell and input current. Compare cold and warm idle, tree install, single build and eight busy cores with cooldown. Check both links, selected slot and healthy return.
- [S22 r0q](https://github.com/cammo1997/SM-S901E-Linux-Part-Working), [Tab S8+](https://github.com/aaronsb/sm-x800-linux), [S20 FE](https://lineage-wiki.mainlining.org/devices/r8q/variant2/) and [Asahi, August 2026](https://asahilinux.org/2026/08/progress-report-7-2/) are leads only. Searches including Note20, Tab S7, linux-next and errata found no transferable g0q reset limit.

## Traps seen elsewhere

[CPUFreq documentation](https://docs.kernel.org/7.2/admin-guide/pm/cpufreq.html) and the [23 December readout series](https://lore-kernel.gnuweeb.org/all/20261223-qcom-cpufreq-hw-fixes-v1-0-5ac11efbcc23%40oss.qualcomm.com/) caution against treating a frequency request as delivered cycles. Our previous middle-cluster readings differed. That does not confirm the proposed driver defect here. [Server4](S22PLUS_SERVER4_IMAGE_H0_2026-12-23.md) also saw a 5,199 ms health timeout. Slower cores can consume probe margin. Preserve that stop.
