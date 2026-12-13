# S22+ FYG8 guarded CPU idle comparison, December 14, 2026

## Design

Compare two runs of the same screen-off service. The first keeps only architectural WFI available and the second permits the additional per-CPU PSCI state during measurement. Both use the same kernel, DTB, watchdog, service, r4 panel operation, meter and host. The [session code](../../workspace/public/src/mainline/s22plus_wdt_h0/session/idle.inc) differs in the value of `IDLE_DEEP` in the generated owner. Session credentials and archive digests are distinct. This tests CPU idle with the server running. Whole-system suspend and the earlier `cpuidle.off=1` kernel are outside the pair.

The [kernel patch](../../workspace/public/src/mainline/s22plus_wdt_h0/session/idle-default.patch) marks secondary PSCI states off by default. The forced command line drops `cpuidle.off=1`. The existing DT specifies `cpu-sleep-0-0` on CPUs 0–3 and `cpu-sleep-1-0` on 4–7. The owner checks the eight-CPU topology and the disabled state after watchdog activation. The deep run can then enable state 1 through its normal per-CPU disable controls. Both arms use an 82 s service window with about 60 s between two counter and battery samples. The owner verifies that it can run on every CPU at each sample and again after any attempt to enable and then restore the states. Uncertain restoration retains the armed watchdog without further keepalives.

The [decoder](../../workspace/public/src/mainline/s22plus_wdt_h0/session/idle_report.py) uses per-CPU counter differences. A CPU counts only with both successful entries and positive residence time in the interval. The pooled percentage is the sum of state 1 times divided by eight times the measured interval. It cannot establish cluster or physical rail shutdown. Waking each CPU also perturbs the measurement. Positive gauge current indicates net charging at the battery. Two endpoint readings under PC USB power cannot determine total system power or energy saved.

## Qualification

- Independent host review initially found that disabling a state alone did not establish wakeup. The scheduling checks above resolved that finding. Review returned PASS_GO on `2c9d108fa458c3c2348326ce73711a0502998cf2bf47cd5fffed1e78db956e0b`. [Terminal v159](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v159_review.json) updates the observer and its receipt with both workers unchanged. The 354 host tests passed.
- Both packages reproduced byte-for-byte on a second packaging pass. Each passed eight ARM64 service VM scenarios including seven failure paths. Idle counters and battery samples inside that service VM are modeled. Separate fault cases exercised missing CPU visits, partial activation and failed restoration.
- A [separate virtual driver probe](../../workspace/private/outputs/s22plus-idle-comparison-h0-20261214/virt-r2-rejected.log) verified WFI defaults, rejection counters, CPU visits and restored disable flags using the real guest sysfs paths. The FYG8 parameter did not register a driver on virt. A different synthetic standby probe timed out after enable. [QEMU 10.2.1 PSCI](https://raw.githubusercontent.com/qemu/qemu/v10.2.1/target/arm/tcg/psci.c) does not implement the target powerdown path. No virtual observation qualifies as a handset idle entry.
- Each automated Gemini review passed all eight reviewed classes. All 33 staged file hashes matched on each arm. Four mechanical checks passed separately. The staged owner differed by one mode definition. The original control qualification reached a passing VM and stopped when the isolated read-only Odin verifier could not create an output directory. Both exact APs were parsed with the existing isolated no-device helper, then checked in the read-only verifier. The first failure remains recorded and caused no device action.
- The [WFI qualification](../../workspace/private/outputs/s22plus-session-idle-h0-20261214-3/cycle-qualify/attempt-0002.json) passed on the second attempt. Both normal VM confirmations completed (82.218 s and 82.195 s of service). The [PSCI qualification](../../workspace/private/outputs/s22plus-session-idle-h0-20261214-4/cycle-qualify/attempt-0001.json) passed on the first attempt with 82.249 s. Each confirmed SSH, HTTP, a read-only seal and watchdog disarm.
- The prepared WFI task names the preceding [45 s panel closure](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-3/task-1/closed.json). Its first read-only readiness check passed all seven health captures, with LOW and 26.0 °C. This check involved zero device controls and zero partition transfers.

## Handset observations

Each task ran once and reached `AUTHENTICATED_SESSION_CANDIDATE` and `ANDROID_CLOSED_HEALTHY`. The second registered against the healthy first close. Both saw four completed panel packets with DONE. Screen appearance was unobserved in this pair. No continuous SSH workload was applied on the handset.

| Mode | Span | WFI | State 1 | CPUs entering state 1 | Entries | Rejected | Battery °C | Battery mA | Net battery W |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| [WFI](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-4/task-1/operation-0001/io-mainline-evidence/watchdog/idle.json) | 60.237 s | 99.969% | 0% | 0/8 | 0 | 0 | 27.2 → 27.7 | +401.6 → +358.6 | +1.742 → +1.555 |
| [PSCI enabled](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-5/task-1/operation-0001/io-mainline-evidence/watchdog/idle.json) | 60.435 s | 0.701% | 99.202% | 8/8 | 1144 | 34 | 29.5 → 29.5 | +384.4 → +325.0 | +1.668 → +1.410 |

| CPU | Successful entries | Rejected | State 1 time (s) | Share |
|---|---:|---:|---:|---:|
| 0 | 290 | 7 | 58.996 | 97.619% |
| 1 | 207 | 0 | 60.287 | 99.755% |
| 2 | 216 | 3 | 59.640 | 98.685% |
| 3 | 122 | 0 | 59.787 | 98.928% |
| 4 | 248 | 24 | 59.688 | 98.764% |
| 5 | 28 | 0 | 60.407 | 99.954% |
| 6 | 31 | 0 | 60.416 | 99.969% |
| 7 | 2 | 0 | 60.400 | 99.941% |

State 1 displaced most WFI time. The measured temperature rise was 0.5 °C on the control and 0.0 °C on the warmer second run. The gauge readings show the battery charging throughout the four samples. Starting temperature, run order and charge level were not controlled. The cause of the 34 rejections remains unknown. A power savings claim needs controlled USB input measurements and repeat runs at matched initial conditions.

## Return and health

| Run | Grant to healthy close (KST) | Preflight | Acknowledgements | Raw captures verified |
|---|---|---:|---:|---:|
| [WFI](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-4/task-1/closed.json) | 02:21:33–02:25:46 | 26.0 °C | 25 | 706 |
| [PSCI](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-5/task-1/closed.json) | 02:26:09–02:30:22 | 29.7 °C | 27 | 777 |

Each used one permit, disarmed the watchdog, reached Download automatically and returned through exactly one original BOOT transfer. Each final rooted Android check passed all seven observations on a new boot with the original boot, vendor_boot, dtbo and recovery hashes. The driver released its lease with no open effect. The [preceding three](S22PLUS_SESSION_OLED_2026-12-14.md#physical-service-and-recovery) plus these two give five consecutive normal returns without host recovery or continuation. The count covers normal return only. Neither trial induced a panic or a watchdog reset. Both candidates are consumed.
