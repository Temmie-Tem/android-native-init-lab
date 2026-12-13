# S22+ FYG8 CPU clocks, DVFS and bounded throughput, December 14, 2026

## Baseline

The [current-policy run](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-14/task-1/closed.json) verified all eight CPUs and three qcom-cpufreq-hw policies running schedutil. CPUFreq and TSENS were already enabled in the retained kernel, so the next comparison tests a transient governor choice. No broken frequency table was observed. Additional idle-power tuning is on hold.

| CPU group | CPUFreq and policy range MHz | Before short work MHz | After short work MHz |
|---|---:|---:|---:|
| 0–3 | 307.2–1785.6 | 307.2 | 614.4 |
| 4–6 | 633.6–2496.0 | 633.6 | 998.4–1113.6 |
| 7 | 806.4–2841.6 | 806.4 | 1401.6–1497.6 |

The 27 periodic driver samples in this boot were at the minima. Separate reads immediately after each pinned computation captured the increases. Five samples had median CPU 0/4/7 times of 68.713, 13.344 and 9.888 ms. The hottest reading across 17 zones was 37.6 °C. All five SSH reads succeeded. The watchdog disarmed after 25 progress acknowledgements. The original owner restored BOOT automatically and closed healthy with seven verified captures and matching hashes for all four monitored partitions.

## Verification

The [service observer](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_actor.inc), [guarded governor selection](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_owner.inc) and [trace decoder](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_report.py) were reviewed as patch `cee9eecdab85ebb09528fa0d36130e344d9512b389b6c9c34ae0621e1650f82d` against `a4aee20629`. The implementation is in `c7d3185732`. The v164 host binding, recovery, watchdog and guardian are unchanged. Only qualified native SESSION images on the existing deep-idle service with retained r4 panel shutdown and current clock profile are used. Neither the clock cleanup operation nor panel reference release was selected.
