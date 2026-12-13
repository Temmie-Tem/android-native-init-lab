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

## Short governor comparison

[Owner 15](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-15/task-1/closed.json) applied the built-in performance governor to all three policies around each of five probes and restored schedutil five times. The read-back verifier saw all three governors match during the probes and return to schedutil. The timing starts after the governor request. It excludes the cost of changing governors and does not measure an application-wide speedup.

The CPU 0, 4 and 7 medians were 14.286, 5.101 and 4.453 ms, down 79.21%, 61.78% and 54.97% respectively from the hold control. Post-work driver readings reached 1785.6 and 2841.6 MHz in all five measurements on groups 0 and 7. Group 4 reached 2496 MHz four times and 2419.2 MHz once. The five pre-work request samples were already at the upper limits, although some driver readings still lagged. The group 4 dcvsh interrupt count rose by 14. Neither an interrupt nor a mismatch at the transition identifies the cause. The highest TSENS reading was 38.5 °C. Five authenticated SSH requests, 27 watchdog acknowledgements and the original boot return completed successfully.

## Full load and protective stop

[Owner 16](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-16/task-1/closed.json) ran eight low-priority pinned schedutil workers. At entry the hottest interval reading was 38.6 °C. After 1.993 s the interval peak was 65.7 °C. At 3.594 s the monitor observed 70.1 °C in cpu7-middle-thermal and withdrew work permission (error 60). Per-thread CPU time ranged from 3.564 to 3.590 s. The one complete work interval finished 68,758 chunks, each 131,072 dependent xorshift64 iterations. The other 48-second samples do not exist. No successful sustained result is assigned to this run.

The last complete frequency sample showed CPU 0/4/7 requests of 1785.6, 2496.0 and 2841.6 MHz and driver readings of 1785.6, 2419.2 and 2841.6 MHz. The middle cluster reported one dcvsh interrupt and no policy ceiling changed. The experiment's own TSENS cutoff ended the run before any long plateau could be characterized. Neither this stop nor the one frequency discrepancy proves device thermal throttling. No thermal trip, voltage, frequency limit or boost setting was changed.

The service remained available and all five authenticated reads completed. After 26 acknowledged steps the watchdog was disarmed. A single automatic restore of the original BOOT and seven fresh healthy Android observations completed. All four partition hashes matched, and the 748 raw capture receipts were rechecked.
