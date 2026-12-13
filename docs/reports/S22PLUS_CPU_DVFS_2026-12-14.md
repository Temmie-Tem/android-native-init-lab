# S22+ FYG8 CPU clocks, DVFS and bounded throughput, December 14, 2026

## Interpretation

DVFS is active and the policy ranges match the CPUFreq ranges exposed by this kernel. The short-test speedup is consistent with removing clock ramp latency. It does not justify a permanent high-frequency setting. Keep schedutil. A controlled burst is a candidate for latency-sensitive jobs if an end-to-end test including transitions also benefits.

The four continuously busy little cores averaged 1,185.9 million iterations/s. Pacing the four larger cores in addition raised throughput to 1,507.5 million/s (+27.12%) and raised the peak reading from 45.5 to 50.6 °C. Neither completed run showed a sampled drop in the policy ceilings. The last eight seconds differed from the first by +0.11% and −1.58%, respectively. A single brief 8-worker interval under full load is not a sustainable throughput result. Longer service, repeated runs at matched initial temperature and an application benchmark are still open. No factory thermal throttle threshold or trigger was established.

## Baseline

The [current-policy run](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-14/task-1/closed.json) verified all eight CPUs and three qcom-cpufreq-hw policies running schedutil. CPUFreq and TSENS were already enabled in the retained kernel, so the next comparison tests a transient governor choice. No broken frequency table was observed. Additional idle-power tuning is on hold.

| CPU group | CPUFreq and policy range MHz | Before short work MHz | After short work MHz |
|---|---:|---:|---:|
| 0–3 | 307.2–1785.6 | 307.2 | 614.4 |
| 4–6 | 633.6–2496.0 | 633.6 | 998.4–1113.6 |
| 7 | 806.4–2841.6 | 806.4 | 1401.6–1497.6 |

The 27 periodic driver samples in this boot were at the minima. Separate reads immediately after each pinned computation captured the increases. Five samples had median CPU 0/4/7 times of 68.713, 13.344 and 9.888 ms. The hottest reading across 17 zones was 37.6 °C. All five SSH reads succeeded. The watchdog disarmed after 25 progress acknowledgements. The original owner restored BOOT automatically and closed healthy with seven verified captures and matching hashes for all four monitored partitions.

## Verification

The [service observer](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_actor.inc), [guarded governor selection](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_owner.inc) and [trace decoder](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_report.py) were reviewed as patch `cee9eecdab85ebb09528fa0d36130e344d9512b389b6c9c34ae0621e1650f82d` against `a4aee20629`. The implementation is in `c7d3185732`. The v164 host binding, recovery, watchdog and guardian are unchanged. Only qualified native SESSION images on the existing deep-idle service with retained r4 panel shutdown and current clock profile are used. Both the unused clock cleanup and optional panel-reference release remained inactive. The display-off sequence and deep-idle measurement stayed the same for all five boots.

## Short governor comparison

[Owner 15](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-15/task-1/closed.json) applied the built-in performance governor to all three policies around each of five probes and restored schedutil five times. The read-back verifier saw all three governors match during the probes and return to schedutil. The timing starts after the governor request. It excludes the cost of changing governors and does not measure an application-wide speedup. The median fresh SSH transaction took 266.782 ms in the baseline and 282.837 ms in the burst trial. Those network probes ran on a separate schedule.

The CPU 0, 4 and 7 medians were 14.286, 5.101 and 4.453 ms, down 79.21%, 61.78% and 54.97% respectively from the hold control. Post-work driver readings reached 1785.6 and 2841.6 MHz in all five measurements on groups 0 and 7. Group 4 reached 2496 MHz four times and 2419.2 MHz once. The five pre-work request samples were already at the upper limits, although some driver readings still lagged. The group 4 dcvsh interrupt count rose by 14. Neither an interrupt nor a mismatch at the transition identifies the cause. The highest TSENS reading was 38.5 °C. Five authenticated SSH requests, 27 watchdog acknowledgements and the original boot return completed successfully.

## Full load and protective stop

[Owner 16](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-16/task-1/closed.json) ran eight low-priority pinned schedutil workers. At entry the hottest interval reading was 38.6 °C. After 1.993 s the interval peak was 65.7 °C. At 3.594 s the monitor observed 70.1 °C in cpu7-middle-thermal and withdrew work permission (error 60). Per-thread CPU time ranged from 3.564 to 3.590 s. The one complete work interval finished 68,758 chunks, each 131,072 dependent xorshift64 iterations. The other 48-second samples do not exist. No successful sustained result is assigned to this run.

The last complete frequency sample showed CPU 0/4/7 requests of 1785.6, 2496.0 and 2841.6 MHz and driver readings of 1785.6, 2419.2 and 2841.6 MHz. The middle cluster reported one dcvsh interrupt and no policy ceiling changed. The experiment's own TSENS cutoff ended the run before any long plateau could be characterized. Neither this stop nor the one frequency discrepancy proves device thermal throttling. No thermal trip, voltage, frequency limit or boost setting was changed.

The service remained available and all five authenticated reads completed. After 26 acknowledged steps the watchdog was disarmed. A single automatic restore of the original BOOT and seven fresh healthy Android observations completed. All four partition hashes matched, and the 748 raw capture receipts were rechecked.

## Sustained comparisons

All three load conditions used schedutil. Each worker ran an integer chain with an exact result check after every block of 131,072 xorshift64 iterations. The counters exclude the five separate foreground probes. No arithmetic intensity, core type or request pattern here represents every server workload. The four-worker trial pins one worker per CPU on 0–3. [Paced execution](../../workspace/public/src/mainline/s22plus_wdt_h0/session/cpu_paced.inc) keeps these four active and adds staggered 9/23 ms windows on CPUs 4–6 and 7/23 ms windows on CPU 7. A block may cross an edge. No missed work is made up after sleep.

The first and last eight seconds below use four complete intervals at each end of the 48-second target. The rate is completed iterations per elapsed second summed across workers. Busy time divides measured thread CPU time by the wall time and the number of selected workers. A protective stop is excluded from full-window statistics.

| Trial | Active time s | Worker occupancy | Peak °C | First / last 8 s (million/s) | Change | Mean million/s |
|---|---:|---:|---:|---|---:|---:|
| Full | 3.594 | 99.71% | 70.1 | stopped | — | — |
| Little | 48.000 | 99.78% | 45.5 | 1184.7 / 1186.1 | +0.11% | 1185.9 |
| Paced | 48.000 | 67.21% | 50.6 | 1521.4 / 1497.3 | -1.58% | 1507.5 |

| Trial | Thread CPU times 0–7 (seconds) | dcvsh IRQ deltas 0/4/7 | Scans | Largest scan gap ms |
|---|---|---|---:|---:|
| Control | 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000 | 0 / 0 / 0 | 271 | 204 |
| Burst | 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000 | 0 / 14 / 0 | 271 | 202 |
| Full | 3.564, 3.587, 3.588, 3.588, 3.585, 3.590, 3.590, 3.577 | 0 / 1 / 0 | 29 | 202 |
| Little | 47.824, 47.914, 47.924, 47.921, 0.000, 0.000, 0.000, 0.000 | 0 / 5 / 0 | 271 | 201 |
| Paced | 47.825, 47.886, 47.910, 47.909, 18.287, 17.689, 17.347, 13.221 | 0 / 11 / 0 | 271 | 205 |

### Frequency interpretation

The retained kernel uses CONFIG_ARM_QCOM_CPUFREQ_HW, CONFIG_CPU_FREQ_DEFAULT_GOV_SCHEDUTIL and CONFIG_QCOM_TSENS. Its device tree selects qcom,cpufreq-epss with three domains and three interrupt lines. Linux 7.2.11 drivers/cpufreq/cpufreq.c reports the policy value through scaling_cur_freq on this configuration. In drivers/cpufreq/qcom-cpufreq-hw.c, __qcom_cpufreq_hw_get uses the EPSS domain state with the throttle interrupt path, and otherwise the requested LUT entry. The driver value is not a cycle counter. The observer reads related policy fields sequentially. A transition can occur between reads. Driver interrupts can indicate constraint activity but do not identify a thermal cause. Thermal-protection thresholds were never modified or intentionally targeted.

The following counts use in-load interval endpoints, excluding onset and idle cooldown. Each cell shows the number of driver readings below the policy request, the number of sampled policy ceiling reductions relative to entry, and the number of samples. A shortfall might reflect a transient transition. These observations do not establish that the CPU spent the entire interval at that frequency.

| Load | CPU 0 | CPU 4 | CPU 7 |
|---|---|---|---|
| Full | 0 / 0 / 1 | 1 / 0 / 1 | 0 / 0 / 1 |
| Little | 0 / 0 / 24 | 0 / 0 / 24 | 0 / 0 / 24 |
| Paced | 0 / 0 / 24 | 0 / 0 / 24 | 0 / 0 / 24 |

### Foreground measurements

Median of five probes per completed condition. Lower times are faster. CPU 0, 4 and 7 each execute the same 4,194,304 dependent iterations in that order. Memory is a 64 MiB copy test. The application file test repeats a direct 128 KiB read from the same offset 16 times. It cannot establish peak storage throughput. SSH starts fresh each time at a separate cadence from the short governor changes. One boot per condition in fixed order means differences in starting temperature and network timing are possible confounders.

| Condition | CPU 0 ms | CPU 4 ms | CPU 7 ms | Memory MiB/s | File MiB/s | TCP ms | SSH ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Control | 68.713 | 13.344 | 9.888 | 10600.870 | 36.820 | 39.872 | 266.782 |
| Burst | 14.286 | 5.101 | 4.453 | 11241.630 | 43.470 | 42.491 | 282.837 |
| Little | 18.143 | 11.475 | 8.594 | 10741.260 | 106.780 | 67.877 | 266.079 |
| Paced | 14.146 | 9.165 | 6.209 | 11025.180 | 207.760 | 74.974 | 223.700 |

## Recovery and provenance

Across the five boots the verifier rechecked 3,777 raw captures, 130 acknowledged watchdog steps and 25 authenticated SSH reads. All times are KST. Each closed run used fresh keys, a different package and one original owner, one experimental BOOT transfer, a verified watchdog disarm, one automatic original BOOT transfer and a fresh Android boot. The seven rooted health captures and four partition hashes matched on each return. Each run had five authenticated SSH responses including the early-stop case. The workload stop did not end the read-only service. No physical panel observation or fault injection was needed.

| Trial | Candidate review | Qualification | Closed owner | Time | Battery °C | Watchdog ACKs | Captures |
|---|---|---|---|---|---|---:|---:|
| Control | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-1/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-1/cycle-qualify/attempt-0001.json) | [14](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-14/task-1/closed.json) | 05:17:51–05:22:04 | 28.5 → 28.7 | 25 | 788 |
| Burst | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-6/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-6/cycle-qualify/attempt-0001.json) | [15](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-15/task-1/closed.json) | 05:23:14–05:27:27 | 30.3 → 30.3 | 27 | 742 |
| Full | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-4/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-4/cycle-qualify/attempt-0001.json) | [16](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-16/task-1/closed.json) | 05:28:43–05:32:58 | 31.3 → 31.4 | 26 | 748 |
| Little | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-7/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-7/cycle-qualify/attempt-0001.json) | [17](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-17/task-1/closed.json) | 05:40:47–05:45:03 | 30.2 → 30.8 | 26 | 714 |
| Paced | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-9/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-dvfs-h0-20261214-9/cycle-qualify/attempt-0001.json) | [18](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-18/task-1/closed.json) | 05:46:01–05:50:17 | 31.8 → 32.2 | 26 | 785 |

The FYG8 checklist covered ARM64 ABI, host paths, service timing, framing, observer identity, packaging, restoration and recovery. The AArch64 fixtures checked late commands, governor rollback, battery admission below 35 °C for non-control work, worker self-expiry, the 45 °C CPU entry guard and 70 °C stop. Each active worker checks the 48-second cap and a 700 ms monitoring lease between blocks. The scheduled monitoring cadence is 200 ms. Battery readings bracket the service interval and are not continuous.

The first high-load VM fixture reset the modeled counters at worker exit. Its failed record was preserved, and the corrected candidate retains the count through cooldown. The original governor experiments before the deadline and freshness fixes and an incomplete paced build were never dispatched. After the timing changes, the stricter decoder also rejected successful non-control trials at or above the battery gate. The pace-only follow-up was reviewed as patch `787fb4169e2873c9111d9ad8525e8d12c74bb9e14163eae73171f0506c3e71f9` and committed as `9b276f6b14`. The final regression suite passed 509 tests. Each dispatched package passed eight virtual scenarios, an independent normal VM run, dual package comparison, isolated Odin validation and a recorded Gemini review of 35 staged inputs. Guest temperatures, clock readings and sustained counters in the system VM were simulated. The hardware tables use handset records only.
