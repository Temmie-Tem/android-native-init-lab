# S22+ FYG8 service performance and guarded cleanup, December 14, 2026

## What was compared

The operator requested a current performance baseline and a staged comparison of unused clocks and power domains. The control uses the previous [deep idle service](S22PLUS_REMOTE_IDLE_2026-12-14.md) with instrumentation, unchanged configuration and module ABI. Every arm uses the same instrumented Image `3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c`, DTB and fixed service. The generated owner differs only in its compiled profile. Each candidate has fresh keys and a distinct AP and task.

Both `clk_ignore_unused` and `pd_ignore_unused` remain set at boot. Linux normally processes these during late init, before the qualified userspace watchdog is active. Untracked users of clocks include the protected UFS path. This trial tests a bounded subset after watchdog activation and installed service startup. It does not qualify removing either boot flag, change clock rates or establish physical rail power.

1. **Current** reads the state of the selected resources.
2. **Clocks** additionally asks the common clock framework to gate eligible unused GCC leaves. Twenty names cover camera, video, SDCC and graphics. The filter excludes active, prepared, protected, critical, parent-dependent and non-leaf clocks. It leaves UFS, USB, PCIe, display and CPU clock resources outside the list.
3. **Domains** repeats the clock pass and asks the generic domain framework to suspend eligible media domains. The list contains 14 names. It excludes foreign parent chains and skips direct requests on domains with devices or active children. The kernel retains its own power-off checks.

The [kernel changes](../../workspace/public/src/mainline/s22plus_wdt_h0/session/guarded-unused.patch) expose a fixed sequence without arbitrary names or register arguments. The [owner](../../workspace/public/src/mainline/s22plus_wdt_h0/session/perf_owner.inc) reads the masks before, immediately after, and at the second idle sample. Interpret a disabled resource only when it was observed on first, observable in all three snapshots, and off in both later observations. An attempt by itself proves no state transition.

## Measurements

The [service observer](../../workspace/public/src/mainline/s22plus_wdt_h0/session/perf_actor.inc) samples five times per boot about 10 s apart. The summary reports medians. Each sample measures 4,194,304 dependent xorshift64 iterations on CPU 0 and CPU 7 separately with an exact checksum, four 16 MiB memcpy operations on prefaulted buffers, and sixteen direct 128 KiB reads from offset zero of the same existing lighttpd executable. The device is mounted read-only. This application-file microbenchmark cannot establish peak UFS bandwidth. MiB/s counts copied or read payload.

Five fixed read-service requests use the authenticated station address, retained SSH host key, LAN interface, installed UID, current boot identity and exact content. TCP latency covers the connect call and local validation. SSH latency starts immediately before connection and ends after the verified command transport returns, including client launch, authentication and the response. The timings apply to fresh connections. Neither interactive keystroke delay nor bulk throughput was measured. The Wi-Fi and CPU probes have separate schedules within the same service window. The idle counters include benchmark activity. The two USB-powered gauge samples per run cannot identify whole-system power savings.

## Offline checks

The initial three H0 builds emitted an early newline and failed the strict host frame check. Those builds never ran on hardware. Moving the terminator after all measurements corrected the producer. Independent review returned PASS_GO for patch `0efaf8862318f8f7e808e49bc5c0a5806f3040e22b6cd9db6f58f2afb6d3b481`. [v162](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v162_review.json) updates only the observer and its session receipt. Both worker pins are unchanged. One host response test exceeded its 0.6 s fixture threshold under parallel build load twice. The isolated test and a full 375-test rerun passed without threshold changes.

All three fresh APs reproduced byte for byte. Each passed eight ARM64 VM scenarios, a separate normal service confirmation with five verified SSH reads, isolated no-device Odin verification, four mechanical checks, eight recorded independent Gemini checks across 34 inputs and seal verification. QEMU tests the control flow and record handling with modeled idle and battery data. It has no physical SM8450 clock or power-domain providers.

## Hardware results

One unattended boot per profile, five samples in each. Times are KST. Each profile had one permit, verified watchdog disarm, four panel packets completed, automatic Download entry, exactly one original BOOT restoration and seven healthy rooted Android checks on a new boot. The boot, vendor_boot, dtbo and recovery hashes matched. The screen was not observed visually. No recovery continuation or fault injection was used. The final lease was released with no open effect.

| Run | Preparation / final preflight °C | Window | Watchdog ACKs | Captures | Battery °C | Deep idle |
|---|---:|---|---:|---:|---|---:|
| [Control](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-8/task-1/closed.json) | 26.6 / 26.7 | 03:33:16–03:37:25 | 27 | 735 | 27.9 → 28.2 | 97.985% |
| [Clocks](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-9/task-1/closed.json) | 30.0 / 29.5 | 03:38:22–03:42:35 | 25 | 674 | 29.9 → 30.0 | 98.087% |
| [Clocks + domains](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-10/task-1/closed.json) | 31.7 / 31.0 | 03:43:33–03:47:47 | 27 | 749 | 31.2 → 31.1 | 98.170% |

| Median (min–max) | Control | Clocks | Clocks + domains |
|---|---:|---:|---:|
| CPU 0 (ms) | 69.53 (68.30–70.53) | 68.66 (67.42–69.11) | 69.25 (58.03–70.80) |
| CPU 7 (ms) | 12.24 (11.93–12.49) | 12.05 (11.83–12.49) | 12.02 (11.62–12.47) |
| Memory copy (MiB/s) | 10,533.72 (10,408.71–10,622.13) | 10,481.06 (10,431.24–10,603.07) | 10,479.90 (10,401.22–10,666.48) |
| File reads (MiB/s) | 36.43 (35.41–39.93) | 36.38 (36.20–69.76) | 36.55 (35.31–41.69) |
| LAN TCP (ms) | 67.03 (3.03–94.09) | 105.67 (23.31–117.00) | 99.93 (89.30–114.52) |
| SSH (ms) | 325.08 (314.73–460.51) | 334.19 (282.74–375.84) | 354.66 (341.42–386.99) |

Subtracting TCP connection time from each corresponding SSH sample before taking the median gives 254.811, 256.167 and 247.293 ms. This includes process launch and SSH work. The rise in the overall SSH median does not isolate server processing. No subtraction of independent medians is used.

## Resource evidence and limits

No eligible resource changed state. In all nine snapshots the 19 observed GCC branches were off, as was the only observed eligible domain, `gpu_cx_gdsc`. Neither path attempted a disable. The twentieth branch, `gcc_ddrss_gpu_axi_clk`, has no disable operation in `clk_branch2_aon_ops`. The remaining 13 media domains were outside the observed set. Shared parent filtering or absent registration can each explain exclusion. Their state is unknown. No timing delta can be attributed to a clock or power transition. The three service runs give a repeatability baseline. They started at different temperatures and were not randomized.

The retained [panel driver](../../workspace/public/src/mainline/s22plus_root_handoff_h0/resident/g0q_dsi0_panel_off.c) holds its power and interconnect references for the boot lifetime. In all three panel records the lease flag was set, the interconnect request returned zero, and the display HF AXI clock was enabled at the panel observation. This does not determine later rail state. The experiment deliberately left that active consumer, storage and recovery dependencies intact. A follow-up should establish which consumers can safely release references after display drain before changing boot defaults.

| Candidate | Independent review | Qualification |
|---|---|---|
| Control | [34 inputs](../../workspace/private/outputs/s22plus-session-perf-h0-20261214-4/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-perf-h0-20261214-4/cycle-qualify/attempt-0001.json) |
| Clocks | [34 inputs](../../workspace/private/outputs/s22plus-session-perf-h0-20261214-5/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-perf-h0-20261214-5/cycle-qualify/attempt-0001.json) |
| Clocks + domains | [34 inputs](../../workspace/private/outputs/s22plus-session-perf-h0-20261214-6/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-perf-h0-20261214-6/cycle-qualify/attempt-0001.json) |
