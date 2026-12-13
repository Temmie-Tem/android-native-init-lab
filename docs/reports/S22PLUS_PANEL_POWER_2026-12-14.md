# S22+ FYG8 display consumer release, December 14, 2026

## Question and scope

Does the display consumer still need its own register-bus bandwidth and runtime power reference after the inherited DSI0 shutdown finishes? The [preceding unused-resource comparison](S22PLUS_SERVICE_PERF_2026-12-14.md#resource-evidence-and-limits) found no eligible transition. Here each boot used the current benchmark mode, the same deep-idle kernel, DTB, read-only services, watchdog, guardian and recovery. The only intentional experimental variable was the compiled display level. Every boot had fresh credentials, package and task. Both ignore-unused flags stayed set.

## What release means

The [fixed overlay](../../workspace/public/src/mainline/s22plus_root_handoff_h0/resident/g0q_dsi0_panel_off.dts) connects the panel device to RPMhPD index 6 at NOM (256) and cpu-cfg from the AP to display configuration. The retained driver asks for a 74,000 kB/s peak. The [derived module](../../workspace/public/src/mainline/s22plus_wdt_h0/session/panel_build.py) preserves the four commands and overlay bytes. After active watchdog confirmation it probes synchronously and waits for DONE, 4/4 packets, drain, restore, region release, unmapping and unlock. The [post-probe code](../../workspace/public/src/mainline/s22plus_wdt_h0/session/panel_votes.inc) checks a single active reference and NOM before changing anything.

Level 1 sets only this client's bandwidth to zero. A zero-bandwidth handle stays allocated because icc_put would issue another unchecked update. Level 2 also checks ICC success and rechecks the reference before one pm_runtime_put_sync_suspend. An error consumes the put too. The code never requests a shared-domain shutdown, adjusts a clock rate or changes a regulator setting.

In the tested 7.2.11 tree, drivers/interconnect/core.c restores previous constraints on reported failure. drivers/pmdomain/core.c drops the device's performance state during runtime suspend and saves the previous value for resume. The Qualcomm RPMhPD implementation combines peer requests and may clamp pending sync_state. These are consumer-level observations. They do not establish physical rail voltage, a firmware acknowledgement, display clock gating, visual panel state or whole-device power savings.

## Verification

The independent code review covered patch `316d127551d998b99b14cb2250fe136c5fa4e7df61526ea4b8b3abf6e1f4a309` against `356bf906ec`. [v163](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v163_review.json) changed only the watchdog observer and session receipt. The resident worker sources stayed fixed. The historical panel frame records the lease at DCS completion. [PP1](../../workspace/public/src/mainline/s22plus_wdt_h0/session/panel_power.py) records the subsequent device observations in the same bounded authenticated message. It makes no control decisions.

FYG8 checklist coverage included ARM64 ABI, display sequence, framing and timing, proof, recording, registration, source and artifact checks, host paths and return. Three separate module builds were byte reproducible. The AArch64 model exercised 16 conditions per level including a mapping still present, excess references, an ICC failure, a failed PM put and a missing saved vote. The first three guest suites failed the five-read check because the temporary host layout could not resolve the two retained fixture files. Those records remain under vm-incomplete-host-root. Recreating the expected layout with matching fixture hashes yielded all 24 VM cases and 15 verified reads. The first attempts for the hold and ICC candidates could not create a result directory under the read-only verification mount. Each exact AP received its separate no-device Odin capture before read-only verification. The first two qualifications ran again with no manifest or payload changes. Each sealed candidate also had a fresh normal guest run, dual package match, isolated Odin acceptance, four mechanical checks and an independent Gemini PASS for eight classes plus its specific new ELF over 35 reviewed files. No handset data or keys were sent. QEMU models panel state, idle and the meter. A host response fixture took 0.917 s under concurrent load against 0.6 s. The isolated test and the full 378-test rerun passed without changing limits.

## Interrupted control return

[Owner 11](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-11/task-1/closed.json) completed the display hold observation, five benchmark samples and five authenticated SSH responses. Disarm followed 27 acknowledged steps. During the return wait, [sequence 0](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-11/task-1/operation-0001/io-mainline-auto-recovery/endpoints/diagnostics/odin-diagnostic-failure-000000.json) recorded usbfs-endpoint-departed at initial-inventory-before-enumeration. No snapshot was persisted and no original BOOT intent existed at the stop. This record cannot identify which USB node disappeared. A transition to Download is consistent with the timing and the operator saw Download. No physical button, power or cable action was reported.

The operator ran the attended recovery for the same owner. The only original BOOT transfer was through that route, followed by a new Android boot, seven verified health captures, four matching hashes, and durable closure. The failed automatic request remains recorded. The experiment was never repeated. Automatic recovery was not demonstrated by this boot.

The earlier station exception was restricted to its own schema. The [automatic observer](../../workspace/public/src/scripts/revalidation/s22plus_mainline_auto_recovery_v1.py) now allows the existing sealed first-inventory retry on a launched automatic SESSION with its recorded claim. It preserves the diagnostic and an exclusive spent marker before a new observation. A second initial disappearance, missing durable evidence or an expired deadline cannot select the target. A fresh measured generation and matching identity are still required. No change was made to transfer, candidate selection, or the grant. The operator explicitly requested resumption for the other two fresh candidates after the fix and review. No new permission or duration was recorded.

The independent host review returned PASS_GO for `b4a159b43e4909e5d0a47531577fba6023dd65908d407f226e52160b524ff6e1` against `99a0fb3d4b`. [v164](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v164_review.json) updates only the automatic return observer and session receipt, preserving the worker pins. The 160 focused checks included a fresh ticket after one disappearance, an expired deadline with no ticket, repeated disappearance, missing diagnostic capacity and legacy policy isolation. No deliberate USB fault was introduced on the phone.

## Hardware results

All times are KST. Each owner closed once with one candidate and one original BOOT transfer. Seven rooted health captures proved the fresh Android return with matching boot, vendor_boot, dtbo and recovery hashes. No watchdog fault was forced. The display state at panel shutdown was not visually confirmed.

| Profile | Review | Qualification | Closed owner | Time | D0 / preflight °C | ACKs | Raw captures |
|---|---|---|---|---|---|---:|---:|
| Hold both | [PASS](../../workspace/private/outputs/s22plus-session-display-h0-20261214-1/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-display-h0-20261214-1/cycle-qualify/attempt-0002.json) | [11](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-11/task-1/closed.json) | 04:31:32–04:37:04 | 26.6 / 26.6 | 27 | 606 |
| Drop ICC | [PASS](../../workspace/private/outputs/s22plus-session-display-h0-20261214-2/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-display-h0-20261214-2/cycle-qualify/attempt-0002.json) | [12](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-12/task-1/closed.json) | 04:44:24–04:48:36 | 28.0 / 28.0 | 27 | 782 |
| Drop ICC and put MMCX | [PASS](../../workspace/private/outputs/s22plus-session-display-h0-20261214-3/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-display-h0-20261214-3/cycle-qualify/attempt-0001.json) | [13](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-13/task-1/closed.json) | 04:49:42–04:53:55 | 30.8 / 30.4 | 27 | 780 |

| Profile | ICC return | PM return | Usage | Active → suspended | Device vote | Saved resume vote |
|---|---|---|---|---|---|---|
| Hold both | unrequested | unrequested | 1 → 1 | remained active | 256 → 256 | 0 → 0 |
| Drop ICC | 0 | unrequested | 1 → 1 | remained active | 256 → 256 | 0 → 0 |
| Drop ICC and put MMCX | 0 | 0 | 1 → 0 | yes | 256 → 0 | 0 → 256 |

The control retained the original state. The second boot withdrew only the ICC request. The combined boot reported an accepted zero-bandwidth request, a successful runtime put, active to suspended, and the NOM request saved for a later resume. No resume or display wake was tested. All 15 authenticated SSH requests succeeded. The two later boots returned automatically without using the new initial-inventory marker. The failure branch was exercised offline only. Verification rechecked 2,168 raw captures across the three boots.

## Performance and idle

The [workload](S22PLUS_SERVICE_PERF_2026-12-14.md#measurements) ran five times per boot. The values below are medians with ranges. Direct reads repeat a 128 KiB region of an existing executable. SSH includes a new TCP connection and a verified read-service response. The last row subtracts TCP per request before taking the median.

| Metric | Hold both | Drop ICC | Drop ICC and put MMCX | Last vs first |
|---|---:|---:|---:|---:|
| CPU 0 ms | 68.649 (66.239–69.138) | 69.039 (67.648–69.819) | 68.764 (67.505–70.802) | +0.17% |
| CPU 7 ms | 12.118 (11.583–12.219) | 12.050 (11.852–12.488) | 12.075 (11.898–12.511) | -0.36% |
| Memory MiB/s | 10,500.860 (10,312.790–10,666.480) | 10,506.780 (10,484.100–10,668.700) | 10,473.030 (10,426.550–10,505.260) | -0.27% |
| File MiB/s | 36.290 (35.390–69.550) | 37.190 (36.340–45.350) | 36.240 (34.990–37.860) | -0.14% |
| TCP ms | 30.961 (21.416–51.653) | 62.264 (59.485–119.406) | 86.696 (81.161–118.289) | +180.02% |
| SSH ms | 267.611 (237.311–452.784) | 294.864 (284.086–356.012) | 322.978 (315.771–359.145) | +20.69% |
| After TCP ms | 237.595 (185.658–431.368) | 234.854 (224.601–237.314) | 234.610 (232.982–272.449) | -1.26% |

| Profile | Duration ms | Deep core time | Entries | Rejected | Battery °C | Net battery mA |
|---|---:|---:|---:|---:|---|---|
| Hold both | 60322 | 98.107% | 2169 | 15 | 27.8 → 28.1 | 350.8 → 335.2 |
| Drop ICC | 60271 | 97.848% | 2219 | 11 | 29.0 → 29.2 | 384.4 → 337.5 |
| Drop ICC and put MMCX | 60278 | 97.825% | 2170 | 16 | 30.6 → 30.6 | 353.1 → 327.3 |

With both requests released, CPU, memory copy and direct-read medians differed from the hold boot by at most 0.36%. Fresh SSH latency rose 55.367 ms (+20.69%). TCP connection latency rose 55.735 ms while the median of paired post-connect intervals fell 2.985 ms. These measurements show connection variability and do not isolate a slowdown in server work. Deep core residency fell 0.282 percentage points. No improvement in deep residency was observed.

All eight CPUs entered deep idle in each observation. The denominator includes benchmark time. Two USB-connected battery endpoints include charging and do not measure input energy. The comparison has one sequential boot per profile, with different starting temperatures. Within-boot repetitions cannot distinguish a small effect from boot order or temperature. The release remains an opt-in profile. Removing either boot flag or assuming an entire shared domain can be gated would exceed this evidence.
