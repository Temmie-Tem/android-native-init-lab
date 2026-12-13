# S22+ headless CPU service comparison, 2026-12-14

## Scope

SM-S906N, FYG8. The [previous CPU trial](S22PLUS_CPU_DVFS_2026-12-14.md) measured working schedutil on three policies. Eight continuously busy workers reached the experimental 70 °C cutoff at 3.594 s. This comparison excludes that load and holds the existing CPU limits, display-off module, deep-idle profile, original storage protections, kernel, DTB and v164 return path fixed. Further power optimization stays on hold.

The question is whether the faster background workload leaves the installed services responsive and whether throughput holds beyond 48 s. The endpoints are one fixed file and one forced SSH command. They measure responsiveness under contention. No client saturation or maximum HTTP requests per second is inferred.

## Loop

1. Verify status, open effects, the previous closed Android record, grant, capacity and single owner under the [session runbook](../operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md). Log the next question before building.
2. Consult Claude Opus 5.5 High on de-identified summaries. Its suggestions are advisory. Select a bounded comparison, implement and independently review changes. Use fresh artifacts for each candidate.
3. Check eight isolated VM cases and the real service binaries. The VM models the thermal sensors and worker counts. Run a separate staged Gemini review, denylist verification, independent VM confirmation, isolated Odin parse and sealing for each exact package. Require fresh device readiness and rollback binding.
4. Submit one prepared task to the reviewed autonomous terminal. Wait for closure. Re-derive the observation, validate all capture receipts and payload hashes, the five SSH bodies, the signed post-disarm record, original BOOT, fresh Android identity and rooted health. Never resubmit a consumed or uncertain candidate. A required physical intervention stops new work.
5. Record each comparison and its limitations, select a changed question only if justified, commit the closed evidence summary and update the frontier. Release the lease on a clean stopping point. These notes and the offline reductions convey no authority.

## Measurement

The installed lighttpd receives a new fixed GET every second at 1.6 through 78.6 s in the 82 s service window. Each request uses a Unix socket in a root-only temporary directory. No new IP listener is used. The existing host filter remains in effect. A successful trace requires 78 exact HTTP 200 responses with the expected 65-byte body. Times include connect, send, receive and EOF, rounded up to 10 µs. The host independently verifies five SSH reads on the LAN including the login UID, boot ID and file value. SSH timing includes connection setup. Its five-sample nearest-rank p95 is the maximum.

The workload runs from second 12 through 60 or 64. At the earliest second meter sample around second 65, a 52 s load is the longest complete 2 s schedule bracketed by both measurements with clearance. The decoder checks actual timing. The 70 s suggestion would overrun that interval. Every 200 ms the observer reads 17 CPU thermal zones. Entry requires CPU below 45 °C and battery below 35 °C. The load expires within 700 ms without renewal and stops at 70 °C. An HTTP error 107 disqualifies the run. Its 16-bit elapsed field can wrap late in the service and cannot establish the worker stop time.

CPU 0–3 continuously compute low-priority blocks of 131,072 dependent xorshift iterations. The staggered condition adds CPU 4–6 for up to 9 ms and CPU 7 for up to 7 ms in each 23 ms period. Aggregate throughput uses completed intervals and their actual elapsed times. Drift compares the first and last four 2 s intervals. The last 16 s trend is an ordinary least squares fit of eight interval peaks against their end times. Instantaneous clock readings cannot exclude brief throttling.

The offline [reducer](../../workspace/public/src/mainline/s22plus_wdt_h0/session/service_metrics.py) uses service and benchmark JSON from the same checked closure. The measurement patch a64ab54763 passed independent review (diff SHA-256 `50d150c2843e620450ca2657b197c9b7c07f5ba9e96130af9aa675ca5f2a667f`). Descriptive comparisons use 60 °C peak, at most +0.5 °C per 10 s late slope, ±3% throughput drift and unchanged sampled ceilings as screening values. Prior low-load SSH median and maximum were 266.782 and 306.493 ms. A median above that prior maximum or a maximum over 459.740 ms warrants investigation. These small samples cannot establish a service guarantee.

## Closed runs

All times are KST. Every row represents one new candidate and one original BOOT transfer, one permit, verified watchdog disarm and automatic return to a fresh Android boot. Each closure verified seven final health captures and the original boot, dtbo, recovery and vendor_boot hashes. The panel module reported four packets. The physical screen was unobserved. The fault recovery path was not exercised.

| Arm | Owner | Start–close | Acks | Captures checked | Review | VM and seal |
|---|---|---|---:|---:|---|---|
| A, staggered 48 s | [19](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-19/task-1/closed.json) | 06:10:14–06:14:28 | 27 | 748 | [PASS](../../workspace/private/outputs/s22plus-session-service-h0-20261214-1/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-service-h0-20261214-1/delivery.json) |
| B, staggered 52 s | [20](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-20/task-1/closed.json) | 06:16:17–06:20:32 | 25 | 784 | [PASS](../../workspace/private/outputs/s22plus-session-service-h0-20261214-2/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-service-h0-20261214-2/delivery.json) |
| C, CPUs 0–3 for 52 s | [21](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-21/task-1/closed.json) | 06:21:54–06:26:07 | 25 | 691 | [PASS](../../workspace/private/outputs/s22plus-session-service-h0-20261214-3/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-service-h0-20261214-3/delivery.json) |

## CPU comparisons

| Arm | Seconds | Mean M/s | First / last 8 s M/s | Change | Entry / peak °C | Late °C per 10 s | Sweeps / max gap ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 48.008 | 1511.732 | 1524.812 / 1498.662 | -1.72% | 36.2 / 48.2 | -0.660 | 271 / 204 |
| B | 52.003 | 1506.850 | 1522.780 / 1491.809 | -2.03% | 38.3 / 49.2 | -0.827 | 291 / 205 |
| C | 51.996 | 1185.998 | 1185.158 / 1186.560 | +0.12% | 39.0 / 47.0 | +0.137 | 291 / 201 |

## Application observations

Each boot completed all 78 verified local HTTP reads and all five authenticated LAN SSH reads. Times are ms. The SSH sample cadence is independent of the HTTP load. HTTP p95 uses nearest rank within the worker interval.

| Arm | HTTP before median | HTTP during median / p95 / max | HTTP after median | SSH median / max | TCP median | Battery start / end °C |
|---|---:|---:|---:|---:|---:|---:|
| A | 2.530 | 0.805 / 3.580 / 7.730 | 0.110 | 271.880 / 437.803 | 115.597 | 29.1 / 29.8 |
| B | 1.720 | 0.380 / 3.940 / 4.640 | 0.230 | 258.836 / 323.139 | 92.987 | 30.8 / 31.4 |
| C | 2.560 | 1.465 / 1.750 / 1.820 | 0.220 | 255.902 / 291.805 | 68.031 | 32.0 / 32.3 |

## Observation pins

- A AP SHA-256 `13838f626886c58add7ebc47b91d9c090b84454ae5ce292fd7d1fb90c3332ca4`, closure SHA-256 `c9d0bd67e8918ce9dcbd2eb1d4fbd528a84f4ad3128cc0a3377f960ef518be41`. Worker CPU times in ms `[47824, 47900, 47898, 47908, 18402, 17720, 17399, 13267]`. Policy ceiling decreases `[0, 0, 0]`. DCVSH IRQ deltas `[0, 15, 0]`.
- B AP SHA-256 `1ce7c5881802e1a43cae9e3da810887e2716186bbf6ef6e2ef3d547cedb5877a`, closure SHA-256 `b65bc2ff7e198ad83b9320d442b891491ed002a8460b3b7a37d1437cb9232f83`. Worker CPU times in ms `[51801, 51890, 51901, 51903, 19785, 19198, 18788, 14346]`. Policy ceiling decreases `[0, 0, 0]`. DCVSH IRQ deltas `[0, 4, 0]`.
- C AP SHA-256 `92f0d51bb33aca1c1309eacf4af572a87296337c817d38e011f2e1ce8d880355`, closure SHA-256 `ee7f4063034f1df29ffe65f737c9d967d9e2e178442152fd9b82d0ead2ecaebd`. Worker CPU times in ms `[51826, 51900, 51900, 51910, 0, 0, 0, 0]`. Policy ceiling decreases `[0, 0, 0]`. DCVSH IRQ deltas `[0, 3, 0]`.

## Decisions

A met the predeclared comparison criteria. Proceed to B with the same staggered workload, service cadence and recovery limits. The first launch of C's host-only socket plan check found A's port occupied. It stopped before any candidate review or device effect for C. After A's durable closure the same no-packet check passed. Serialize host port checks with live sessions.

B completed 52.003 s with no drop in the observed policy ceilings. Mean background throughput differed from A by −0.32%. The last eight seconds were 2.03% below the first eight within B. Its 2.1 °C warmer entry and the different boot prevent attributing the 1.0 °C difference in peak solely to the added four seconds. HTTP median improved while p95 rose slightly, so the single observations do not rank response times. The next comparison uses fewer worker CPUs at the same 52 s, to test whether extra compute work coincides with worse service latency.

C completed 51.996 s. Its workers on CPU 0–3 used 51.826–51.910 s each and the remaining four workers were absent. In B the same four workers used 51.801–51.903 s and the four extra workers used 14.346–19.785 s each. Compared at the same nominal duration, B completed 27.05% more background iterations per second. This ratio compares aggregate work across the selected CPUs. It is not a per-core speedup or an HTTP throughput measurement.

The faster CPU workload had a faster median local HTTP read but a longer tail. Over 52 loaded requests B had six above 2 ms and C had none. A had seven of 48. The 2 ms count is descriptive, chosen after observing the data. The reported p95 is the third slowest loaded request in each boot. B and C had SSH medians only 2.934 ms apart, with TCP medians 24.956 ms apart. Five exchanges per boot over variable Wi-Fi cannot establish an SSH benefit. Each condition ran once, with the battery warmer in each successive boot. There is no causal attribution for the tails.

The policy limits stayed at the recorded values. A small decline in work rate, individual driver frequency readings and DCVSH interrupt counts alone do not establish a thermal throttle. A brief event between samples cannot be excluded. The two negative late temperature slopes include isolated earlier peaks in their fitting windows. They do not establish equilibrium or sustained cooling. No 70 °C experiment stop occurred in these three runs.

## Operating recommendation and limit

Keep schedutil. For a latency-sensitive headless service, start by limiting **background computation** to CPU 0–3 at low priority. Keep all eight CPUs online and leave service threads eligible for normal scheduling. Consider staggered work on 4–7 for bounded compute jobs when the extra aggregate work justifies the measured tail. This is a proposed operating profile. No permanent change was made on Android or to a production service.

The final decision follows four advisory consultations with Claude Opus 5.5 High on summaries only, separate from the three Gemini package reviews. We selected 52 s instead of the proposed 70 s based on the actual meter and service bounds. We used C to distinguish background throughput from request latency and stopped after the three comparisons. The signed session and automated checks controlled execution. There were 513 regression tests and two VM stages per candidate. All 2,223 raw capture receipts and their stdout and stderr artifacts were checked across the three runs.

The second meter reading began 6.915, 5.077 and 2.860 s after the respective sampled load ends. The existing 82 s service window, service completion before 225 s uptime and 240 s coordinator cutoff do not permit a 600 s same-boot test. The longest measured worker interval here was 52.003 s. Neither combining runs nor extrapolating thermal trends validates ten minutes. A longer evaluation needs separate engineering of service duration, thermal observation, evidence width, owner timing and recovery reserve, plus independent VM and recovery qualification before any new live scope. Before adopting the higher-throughput profile, repeat the matched B/C comparison in reverse order at matched initial temperature and measure a representative LAN workload. Additional idle optimization remains paused.
