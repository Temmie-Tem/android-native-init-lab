# S22+ sustained CPU and Wi-Fi service experiment

SM-S906N / g0q / FYG8 · 14 December 2026 · KST

## Result at last healthy closure

The same-boot 600 s target passed on the handset. [Owner 32](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-32/task-1/closed.json) ran four low-priority workers for 609.996 s and concurrently delivered 2,397 complete 64 KiB responses in the central 600 s. The test offered at most 2.097152 Mbps. It establishes sustained service at that load. The maximum sustainable LAN rate remains unknown.

| Owner | CPU seconds | Verified LAN seconds | Payload Mbps | HTTP median / p95 ms | CPU peak °C | Battery peak °C | CPU change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 31 | 359.993 | 350 | 2.0942 | 13.240 / 17.442 | 45.3 | 29.8 | +0.051% |
| 32 | 609.996 | 600 | 2.0945 | 13.258 / 17.179 | 48.7 | 32.9 | +0.064% |

All 11 distinct experiments returned automatically to original Android with one original BOOT transfer, four partition hashes and seven final checks apiece. Five stopped before USB control admission. Three measured CPU work with incomplete LAN service. Three completed the combined measurement. Only owner 32 tested the 600 s interval. See the [final checks and limitations](#ten-minute-result-and-replay).

## Experiment

The [short service comparison](S22PLUS_SERVER_LOOP_2026-12-14.md) favored low-priority background work on CPUs 0–3 to limit slow local HTTP responses. This series keeps schedutil, all eight CPUs online and unmodified thermal protection. It runs four pinned integer workers concurrently with downloads from the installed lighttpd. It does not exercise eight continuously busy cores, uploads, a public server, storage writes or additional idle tuning.

Before collecting device results we selected 180, 360 and 610 seconds of work with respective 170, 350 and 600 second LAN measurement intervals. Each run has fresh credentials and a new AP. A single reviewed worker may submit it once. Proceed only after a verified original Android closure and rechecked measurements, including CPU peak at most 60 °C and battery samples below 35 °C on the preceding stage. A stopped experiment is retained separately. The session remains subject to [the runbook](../operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md).

## Recovery and guard timing

The old SESSION watchdog header named an 825 s fallback, but the actual installed-service reset owner was the linked R4 I/O object. Its absolute fallback was 550 s and B seal had to precede 555 s. Changing the visible service loop alone would have led to a reset. The new profiles bind only the closed [PC ten-minute reference](../../workspace/private/outputs/s22plus-pc-ten-attended-h0-20261207-1/task-1/closed.json) components. Its prior attended approval is consumed. These new runs rely exclusively on the current operator-recorded autonomous grant, their own review and their own Android readiness.

| Layer | Bound in seconds | Response |
|---|---:|---|
| Service admission | Before uptime 105 | A late start cannot begin the load. A single lease must cover at least 825 s without renewal. |
| Service window | Work plus 32 | The longest window is 642 s. Require the service to finish before uptime 749. |
| CPU supervision | Every 0.2 | Sweep 17 thermal zones. CPU entry below 45 °C, stop at 70 °C. Each worker checks a 0.7 s renewable deadline and its absolute end. |
| Battery supervision | About every 60 | The exact PC_TEN reader permits 11 readings. Check permission each second. Entry below 35 °C, stop at 38 °C, invalid data or staleness. |
| Watchdog | 32 | Same qualified hardware driver and single owner. Nominal 5 s progress, at most 154 guest steps. Require the pinned display-off completion report before continuing. |
| Owner / host | 760 / 780 | The host can stop the guest, never extend its budget. Only the sealed RAM PID 1 can complete release. |
| Storage | Before uptime 805 | Read-only B admission, normal unmount, exclusive reopen, clean superblock, original digest, zero written commands and blocks. |
| Download | 820 / 825 | Independent RAM owner. Download fallback and latest reset. No second candidate permit. |
| Host operation | 2,100 total | Preserve the original departure check including 240 for transfer, 120 for USB, 825 for guest, 105 for observation and 680 for original Android recovery. |

The ten-minute release module only extends the final check for clean B readback. Its initial storage admission cannot widen. Recompiling the actual PC_TEN I/O source reproduced the ARM64 object byte-for-byte. The exact matched group includes init, transport, UFS, gauge, display and DHCP. The live path rejects a mismatched seal or delivery, duplicate or mixed members, unexpected panel data and a changed panel decoder. Both newly selected modules remain unknown to the ordinary allowlist and need independent review for every package.

Implementation [17d8785da0](../../workspace/public/src/mainline/s22plus_wdt_h0/session/sustain.py) passed two independent reviews of patch `b3e4af2cc3b2014997cf8bd60df2f54c48409e738457f4eb169aed3427520f5c` and 522 tests. Terminal v165 selected the fresh backend without changing the resident worker. The FYG8 checklist was applied to ARM64 ABI, readback identity, storage seal, transport, thermal and timing checks, restoration and final health. Display packet success does not establish what the user saw.

## Measurement method

The approved host first verifies an authenticated SSH identity and current boot over the lab LAN. The initial trial then reads one 1 MiB temporary object at a time from the phone over Wi-Fi, with a new on-link TCP connection for every request. Each completed HTTP 200 body must match the expected size and SHA-256 including the same boot ID. There is no redirect or retry. The host records monotonic times, local port and digest for each response. The offer ends at the fixed time, an error, late heartbeat, cancellation or 65,536 completed responses. Five SSH reads are verified independently of the series.

The [offline reducer](../../workspace/public/src/mainline/s22plus_wdt_h0/session/sustain.py) uses the adjacent host watchdog acknowledgements that bracket the first gauge sample to conservatively align clocks. It selects the central interval with additional clearance and counts only whole verified bodies inside it. Mbps means decimal application payload megabits per second. Latency includes TCP setup through EOF. This measures one sequential download workload with a RAM file under concurrent compute. It does not measure Wi-Fi PHY capacity, concurrent clients, upstream traffic, disk speed, or a production SLA.

Every ten seconds the observer reports cumulative 131,072-iteration blocks, peak sensor readings and three policy samples. Throughput is total background iterations per elapsed time. Drift compares the first and last 60 seconds. Governor limits, instantaneous clock readings and the thermal curve are distinct observations. The battery series is sampled separately and may end before the CPU workers. Its coverage is reported explicitly.

## Offline evidence

Each selected candidate has eight isolated VM cases and an independent normal confirmation, a dual package build, a no-device Odin parse and a recorded Gemini review. QEMU uses synthetic worker counts, thermal sensors and watchdog, with actual guest services and two isolated virtual network interfaces. It never proves handset throughput, actual battery heating or physical recovery. A separate active-stop VM using the 610 s build ended after 1,090 verified responses and 26 progress records. No connection began after stop. The guest disabled the modeled watchdog and sealed B with zero writes, without issuing a successful completion.

The first draft lacked a verified SSH fixture in its isolated source tree. It refused LAN work. The zero-delay virtual LAN exhausted the fixed request cap before 600 s, so the unfinished trial was excluded. A 5 ms receive queue on the 610 s VM's LAN only allows a full-duration virtual check while keeping the same count ceiling. The two shorter confirmation scripts detected their older VM mirror. Those failed attempts were preserved and the wrappers were regenerated from the reviewed source before requalification. No failed VM produced a device transfer.

## USB discovery negative

[Owner 22](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-22/task-1/closed.json) sent the new 180 s candidate once. The [reviewed package](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-2/denylist-review.json) had passed both virtual stages. At guest 16.245 s one Wi-Fi switch permit was consumed. The listener answered once. Across 115 captures the expected NCM endpoint never appeared. The host ended collection 120.639 s after the switch record. No authenticated USB experiment permit, progress, CPU workload or HTTP series followed. This is NO_PROOF. It provides no temperature or workload result.

The previously tested discovery failure class returned through its own automatic Download route. One original BOOT transfer completed and the owner closed ANDROID_CLOSED_HEALTHY. Seven final checks, four original partition hashes, a different Android boot and 696 capture receipts were rechecked. This verifies that particular automatic return. It does not identify the cause of the absent endpoint or prove a watchdog bite. The AP and its permission remain consumed. The next comparison tests discovery after a confirmed automatic recovery with fresh credentials and a separately qualified 180 s control before any longer load.

## Post-recovery discovery control

[Owner 23](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-23/task-1/closed.json) used newly reviewed [candidate 6](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-6/denylist-review.json) with fresh certificates and binding. Its service and pre-permit code was identical to the first attempt. The station request was consumed at guest 16.255 s. All 116 host captures again lacked NCM. No USB experiment permit was claimed. The second NO_PROOF returned automatically with one original transfer, a different Android boot, exact four partition hashes and seven healthy rooted checks. All 736 captures were verified. The two misses precede arming, storage admission, the CPU service and the download workload. The switch receipt cannot distinguish a lost reply, gadget setup failure or a route condition. Do not extend the load based on these outcomes. The next question is which early milestone the guest actually reached.

## One-way diagnosis

After the second miss the control changed. Revision `f5e125d0ac` reuses the [W3 USB milestones](S22PLUS_W3_USB_2026-12-13.md) only on the additional 180 s ARM64 init `57141689d09eb264470464da349e31eaa17e19b892aaf755db701d004c5f4810`. Nine possible best-effort event types report existing state over the task-bound Wi-Fi channel. They cannot authorize an action or provoke a reply. A missing note cannot locate a failure. This change does not introduce an extra route write, reply, retry, or permit. The old 180 s and both longer profiles retain their earlier behavior.

Two independent read-only reviewers accepted patch `080408c658dd72590b1145c84e0e04f2d86de44ab8793138c9a36470134c460f` against `1b4ac66635`. One replayed all nine event types, their tampered counterparts and four actual initramfs archives. The changed host passed the 111 focused and 522 expanded checks. While the VM was busy the first expanded run had one host scheduling failure in the mock worker response test (674 ms with a limit of 600 ms). Individual tests under concurrent load also varied. After that VM finished, three isolated repetitions and a complete suite passed at the original limit. No runner timeout was changed. Each longer candidate's recorded review, qualification, AP, configuration, unchanged inactive diagnostic branch, module checks and VM overlap were rechecked with the v166 observer. The earlier 360 s synthetic request-cap failure was retained as a negative.

[Owner 24](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-24/task-1/closed.json) used [reviewed candidate 7](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-7/denylist-review.json). Both VM exercises passed the 170 s overlap. The actual trial produced seven authenticated events. The first grant was accepted at 19.784 s, adapter detected at 19.795 and gadget returned success at 19.826. At 20.030 the controller reported not attached. At 22.676, CC_STATUS0 differed from its starting value (0xa1 to 0xb1). BC_STATUS stayed 0x82 at those samples. At 23.083 the value was back to 0xa1 and the latched status-change decision 10 correctly inhibited the route write. The 120.155 s peer timeout still had zero writes. The original owner automatically restored Android with all four matching hashes, seven health records and 769 verified captures. No USB experiment permit, watchdog exercise or load. This NO_PROOF locates the immediate decision only on this trial.

In twenty earlier successful session records (owners 1–21 with a consumed permit), the first sampled controller state was also not attached, as required before the single route change. First requests occurred at uptime 9.907–19.328 s. Recorded CC values were 0xa1 throughout each retained trace. Writes followed adapter start by 3.297–3.317 s. The first recorded configured state followed at 4.116–4.338 s. All twenty had the same three initial auxiliary read errors as the diagnostic with no corresponding increase at its CC transition. This selected sample establishes neither a success probability nor a specific electrical cause.

Change the approach after the three USB misses. Test a single fixed delay before the first switch request, without extra probes or changes to an existing observation. Keep the full three-second stability test, any prior refusal, the 105/120 s admission boundaries and the entire original recovery reserve. A successful later request cannot prove causality.

## Later first request

Revision `2e64357cbb` adds exactly four statements before acquisition on the instrumented 180 s build. Sleep on absolute CLOCK_BOOTTIME until uptime 32 s. Reject sleep failure, an early wake, clock failure or a wake at or after 105 s. The original per-attempt cutoff still applies. The 360 s and 610 s versions use the same sequence, including the one-way diagnostics. They supersede the previously qualified, unused early-start versions for this comparison. No new hardware access, extra permit, new request retry or shortened stability requirement. A status transition during the three-second decision still prohibits a write. The clock floor targets a timing hypothesis and is independent of reported USB state.

Review originally found that a different local copy of the switch timestamp could shift the host cutoff. The corrected code calculates the deadline from the verified request frame and checks identity and exact integer equality against the copy. Proof also compares with the authenticated packet. Both reviewers accepted patch `a7e15d3e57e83f8a12f978426574ed306bbbb7382da1f400fa165dfd9334249a` versus `77d5c0acd5`. Replay preserved 23 handset and 70 VM deadlines and refused 372 timestamp mismatches. Live admission requires 32,000–104,999 ms for the three new exact images and preserves the legacy window for old images. The VM checks the guest timestamp after the fixture switch. Model tests separately exercised the live switch decision.

QEMU only gets an extra 23 s of emulator startup tolerance for the long profiles. The longer two profiles use 5 ms of virtual receive buffering to avoid saturating the host recording budget on a local tap. Neither change affects the handset, host LAN transport or device deadline. The second VM run uses the same boot image inputs with another isolated network namespace. Each fresh AP has its own recorded independent source and denylist review.

## Incomplete service interval

[Owner 26](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-26/task-1/closed.json) used [candidate 9](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-9/denylist-review.json) under the same 32 s first-request floor. It passed the USB gate, screen-off check and initial SSH identity. Four complete matching bodies appear in an unsealed fragment. The HTTP collector recorded a timeout 2.855 s after the service marker ACK, or 2.488 s after the first SSH completion. The request that timed out has no separate connect-stage receipt. The subsequent four scheduled SSH checks timed out before recording a TCP connection. The host network manager and kernel journal window from 70 s before to 55 s after the HTTP timeout contained no entries naming the test interface. The device-side link state and the reason for loss remain unknown.

The conservative overlap calculation places the HTTP timeout at least 7.0 s before the CPU load. Independent USB acknowledgements continued 84 times with a maximum gap of 5.103 s. The 359.996 s CPU interval alone reached 48.0 °C with battery readings 30.9–32.5 °C. The watchdog disarmed and the original owner restored a fresh Android boot with all four matching hashes, seven health checks, 759 rechecked captures and no manual recovery request. No service throughput, simultaneous work comparison or longer trial qualifies from that boot.

For the next 360 s comparison require a separate AP, independent review, at least 15 min in original Android after closure and a preflight battery reading below 29 °C. Keep the same service, 2 s HTTP deadline, no failed-request retry and identical CPU mode. Initial temperature is a comparison condition. This result does not identify heat as the cause.

## Additional module review

Real-device service loss on owner 26 prompted a separate cool-start comparison. [Candidate 11](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-11/denylist-review.json) received a recorded BLOCK for missing UFS implementation sources. The isolated host socket check had also refused while the earlier listener owned its port and succeeded only after that owner closed. Candidate 11 has no device dispatch. The earlier 610 s candidate 10 remained unused despite a prior PASS.

We rebuilt both ARM64 storage modules from the original local Kbuild and the complete set of 73 inputs. Both binary comparisons were byte-identical. The original module digest is `43cd65448c6f203bb9c8543d8c4d27c4ca7f5ad9b5740be404ddde89285bed4c`. The PC_TEN version is `da8a41d093dd77d085f437ba5b33add788d18fb3f272b0ec6f9b510c437964ec`. Only the release controller header changed. The board calls apt_bind_media for phase B, which rejects all other phases. The Kbuild omits G0Q_NATIVE_WRITE. Additional checks cover read-only admission, measured tree, media close and zero written commands and blocks.

New [candidate 12](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-12/denylist-review.json) and [candidate 13](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-13/denylist-review.json) carry fresh bindings and AP digests. Both received independent PASS verdicts with 112 review inputs each, including the module build sources, exact hashes and rebuild report. The staged copy withheld one filesystem UUID literal. The compiled module retained the original identity check. The reviewer received no BOOT image, handset log, private key or Wi-Fi credentials. The original BLOCK is retained.

## Cool-start control and changed offered load

[Owner 27](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-27/task-1/closed.json) started after 21 minutes of original Android cooldown. Battery preflight was 27.3 °C. The first request at 32.000 s, the single successful switch and USB identity all passed. Four complete bodies were followed by the same HTTP timeout 2.810 s after the service marker ACK. All four subsequent SSH probes timed out without connecting. Host link state was up while the cached neighbor entry for the designated service peer read FAILED at 09:09:29 KST. The failure preceded CPU load by at least 3.22 s. Retained estimates of first GET uptime were 68.41 and 72.46 s on the two failed runs and 72.42 s on the successful pilot. These episode times do not establish a fixed boot-time threshold. Cooling alone did not restore service. A shared link or address problem is possible. The cause and exact point of failure within the fifth exchange remain unknown.

CPU work still ran for 359.994 s, peak 46.3 °C, battery up to 31.1 °C. Disarm followed 84 acknowledgements. Original return, the complete seven-check health record and 743 captures were verified. This run also remains excluded from the simultaneous throughput results. The separately qualified candidate 13 was left unregistered. No 610 s device run was authorized by the shorter negative outcome.

In [revision e4afefadae](../../workspace/public/src/mainline/s22plus_wdt_h0/watchdog_owner.py) new 360 s and 610 s measurements use at least 250 ms between request starts. A slower request never results in a catch-up burst. The HTTP budget, stop checks, one-body-at-a-time rule, 2 s timeout and lack of retries remain unchanged. Two reviewers passed patch `40472e25d3fe09f5b85fcd4942a0ad76f0baa321b2b540c2678795dc7b0bc4ef` against `f1564c4c9c`, and 525 host tests passed. Every new paced interval must carry the exact matching period in the two observation records and satisfy the period on all individual raw request starts. A result at this rate would demonstrate service under this offered load only.

## Request size

[Owner 28](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-28/task-1/closed.json) ran [candidate 14](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-14/denylist-review.json) with 1 MiB responses and minimum 250 ms between starts. Seven matching bodies, separated as specified, preceded one timeout. The failed stream has no sealed throughput interval. Its end was 4.144 s after the marker ACK, at least 2.196 s before CPU work. All four subsequent SSH connections timed out. The cached peer entry changed from DELAY through REACHABLE, STALE and DELAY to PROBE. This observation is insufficient to identify the failed network component. No probes were added. CPU work lasted 359.994 s with a peak of 46.3 °C and battery up to 30.9 °C. The 84 acknowledgements, disarm, automatic Android return, seven final checks and 741 captures were verified. The separately qualified 610 s candidate 15 remained unused.

We retired the full-size comparison after the three service losses. For the same designated lighttpd file and peer the next test asks for the first 65,536 bytes, which include the complete boot identifier. It uses exactly the same minimum interval of 250 ms, 2 s total request deadline, no redirects or retries, full SHA-256 checks and the same SSH schedule. Both request and result identify the body size. The maximum offered payload rate is 2.097152 Mbps. This test cannot establish the maximum sustained speed or identify an electrical or firmware cause.

Offline build 16 did not package because the host temporary filesystem filled. Compilation moved to private scratch space. V169's 64 KiB request with HTTP/1.0 correctly failed evidence checks on the first response in the virtual guests for 17 and 18. The separate service-stop VM saw status 200 and 1,048,576 bytes for HTTP/1.0 versus 206, exactly bytes 0–65535 of 1,048,576 and length 65,536 for HTTP/1.1. Both these rejected candidates are excluded. No device operation was done with them.

The corrected 64 KiB request uses HTTP/1.1 and requires that exact 206, Content-Range, Content-Length and boot-specific digest. There is no fallback to 200. Independent reviews covered parser and accounting patch `eb226d9e5c1eb1bd9fa9d66e3826e39bb6a51851cba20413ebf4d1f6ebc868d2` and request version patch `82d002656cb7b10462026aa97f2232131018aa069de9746636381def6f7ce2c2`, including the mutable buffer and fragmented response regression.

Revision `a2478fdbf8` passed 528 checks in an isolated environment with its own tmpfs. The initial host runs encountered exhausted temporary storage, then the same timing-sensitive 600 ms mock response test under concurrent CPU load. The eventual full pass used the original time bound. [Candidate 19](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-19/denylist-review.json) passed the two virtual 350 s overlap tests. On [owner 29](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-29/task-1/closed.json) it reached USB initialization and latched another 0xa1 to 0xb1 and back transition at 33.293–33.702 s. Gate 10, zero writes, no USB permit or LAN test. The 32 s request floor did not eliminate this intermittent refusal. Automatic return, seven health checks, all four hashes and 759 captures were rechecked. For the next control, finish both local VM suites before the next device operation. Leave the USB stability gate, trigger timing and all limits unchanged.

## Verified concurrent pilot

Every row below uses a separate AP and an authenticated, continuously running boot. The power series covers only the quoted span. All five fixed SSH read responses per listed boot matched the UID, boot and expected body. Each returned to a new original Android boot automatically with one original BOOT transfer and seven verified rooted health observations. All four tracked partition hashes matched. USB refusals and incomplete service streams are excluded from these rates.

| Owner | Start–close KST | Work s | Sweeps / max gap ms | CPU M/s | First / last 60 s M/s | Change | CPU peak °C |
|---|---|---:|---:|---:|---:|---:|---:|
| 25 | 08:26:33–08:32:57 | 179.998 | 931 / 202 | 1148.601 | 1145.544 / 1150.092 | +0.40% | 48.4 |

| Owner | Concurrent s | Complete MiB bodies | Mean Mbps | First / last 60 s Mbps | Min / max 10 s Mbps | HTTP median / p95 ms | SSH median ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 25 | 170 | 1,662 | 82.011 | 80.111 / 83.187 | 78.014 / 83.886 | 100.516 / 112.466 | 240.936 |

| Owner | Battery first / last / max °C | Readings / span s | ACKs / max gap s | Captures | Review | Qualification |
|---|---:|---:|---:|---:|---|---|
| [25](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-25/task-1/closed.json) | 27.6 / 30.6 / 30.6 | 4 / 180.684 | 48 / 5.109 | 713 | [PASS](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-8/denylist-review.json) | [PASS](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-8/delivery.json) |

- Owner 25 had [0, 0, 0] sampled ceiling decreases on the three policies, worker CPU times [179679, 158574, 179657, 179731] ms, 1,907 complete responses across the full stream and a 8.108 ms maximum idle gap between counted requests. AP SHA-256 `f5f3c5ddae585e7e6b981fb89ea731d2f1969feb6bbcae6f2a0bf6a91c98a32e` and closure SHA-256 `7e081aaed7e0de0257717d43fad5854d9878dc571861a347b0c333a648aa2a66`.

## Interpretation

At first request uptime 32.000 s the pilot observed a stable decision and one route change at 35.345 s, followed by a configured controller and an authenticated peer at 36.838 s. The first 179.998 s run kept the CPUs 0–3 frequency at 1785.6 MHz at the interior samples. There was no sampled ceiling decrease. Other work can preempt the low-priority workers. The second worker accumulated 88.1% of elapsed time while the other three exceeded 99%. All time, heat, service, closure and recheck conditions for the six-minute test passed. This is a concurrent workload, with no isolated unloaded control.

## Repeat refusal with VMs stopped

[Owner 30](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-30/task-1/closed.json) used [candidate 21](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-21/denylist-review.json) after both QEMU suites had exited and original Android had run for over 15 minutes. Readiness battery temperature was 26.8 °C. The first switch request occurred at 32.000 s. Guest receipt of the permission, adapter identification and gadget preparation were confirmed. This was followed by a latched change and refusal. The 120.167 s peer timeout had zero writes. There was no USB experiment permit, service launch or CPU measurement. The original owner returned to a different Android boot and verified all four hashes and seven checks. All 694 capture receipts were rechecked. Concurrent QEMU execution is unnecessary for this symptom.

| Owner | CC field change at guest uptime | Refusal at guest uptime | Gate | Observed route writes |
|---|---:|---:|---:|---:|
| 24 | 22.676 s | 23.083 s | 10 | 0 |
| 29 | 33.293 s | 33.702 s | 10 | 0 |
| 30 | 33.889 s | 34.295 s | 10 | 0 |

The retained FYG8 kernel tree defines BIT_CCIStat as bits 5 and 4 in [max77705.h](../../workspace/private/work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel/include/linux/usb/typec/maxim/max77705.h#L155). Its [interrupt handler](../../workspace/private/work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel/drivers/usb/typec/maxim/max77705_cc.c#L471) decodes register 0x0a. The observed 0xa1 to 0xb1 and back changes CCIStat from 2 to 3 to 2, the 1.5 A and 3 A source advertisement levels. The sampled pin and sink state did not change. BC_STATUS was 0x82 and USBC_STATUS1 was 0x27 throughout those three sampled milestones in each trial. These are advertised levels, with no current measurement or determination of cable condition. Other changes between reports cannot be ruled out. The first two discovery misses had no equivalent device telemetry. Gating and recovery remain unchanged.

## CPU-only evidence and limitations

All three 360 s loads completed after LAN had already failed. We retained the CPU data and rejected the network intervals. No bytes from incomplete fragments count. Each row refers to one boot.

| Owner | Work s | Mean million iterations/s | First to last 60 s | CPU peak °C | Battery peak °C | Sampled ceiling decreases | Watchdog ACKs / max gap s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 26 | 359.996 | 1187.010 | +0.045% | 48.0 | 32.5 | 0 | 84 / 5.103 |
| 27 | 359.994 | 1187.032 | +0.035% | 46.3 | 31.1 | 0 | 84 / 5.033 |
| 28 | 359.994 | 1186.990 | +0.033% | 46.3 | 30.9 | 0 | 84 / 5.031 |

Each had 1,831 sweeps of 17 thermal zones with a maximum inter-sweep gap of 202 ms. The sampled policy maximum for the small cores remained 1785.6 MHz. The sampled current clock agreed at the interior samples. These results support stable performance at this specific four-worker load over approximately six minutes. They cannot exclude sub-sample limits or establish maximum all-core performance. Different worker scheduling and network activity prevent attributing the lower concurrent pilot rate to any single cause.

[Candidate 20](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-20/delivery.json) has two completed guest simulations at the 610 s setting. The CPU timer lengths were 609.998 and 609.999 s. Two central 600 s windows contained 2,397 and 2,396 verified 64 KiB responses at 2.0945 and 2.0937 Mbps. CPU work, clocks, thermals and the hardware watchdog are modeled in QEMU. These validate accounting, timing, guest service and control flow. They do not supply handset throughput or thermal data. This was the offline result before candidate 20 was registered for owner 32.

## Host link correlation

The Android transfer and the host LAN adapter use the SuperSpeed branch below the same host Type-C connector. The guest USB NCM control channel uses the companion high-speed branch, on a different logical USB root. All four service runs used the same recorded host interface index. The Linux kernel journal and the retained USB captures agreed on which four runs acquired NCM. The five pre-permit misses had no matching guest NCM enumeration. They supply no evidence about LAN throughput.

| Owner | HTTP collector end to verified disarm | HTTP collector end to USB disconnect |
|---|---:|---:|
| 25, complete | 7.174 s | 7.516 s |
| 26, timeout | 384.239 s | 384.615 s |
| 27, timeout | 380.465 s | 380.842 s |
| 28, timeout | 379.436 s | 379.700 s |

Owners 26, 27 and 28 recorded 77, 76 and 76 more CONT acknowledgements after the timeout. The respective last acknowledgements were 384.074, 378.206 and 376.861 s after that timeout. The longest gap between these acknowledgements was 5.103 s.

The end of the collector is a host timestamp. It does not identify the instant of radio failure. In all three incomplete streams the watchdog channel continued normally for more than six minutes after the HTTP timeout. Each observed NCM disconnect came after the verified disarm. No matching hub or host Ethernet disconnect, reset or link transition was found in the filtered kernel journal during these nine operations. A shared upstream USB reset is therefore a poor explanation for those three HTTP failures. Packet loss, wireless association, address resolution, and service availability remain unresolved. The next comparison should retain the exact approved topology and record the LAN and control timelines separately.

The host clock comparison used the same boot as all nine original owners. CLOCK_BOOTTIME and CLOCK_MONOTONIC differed by 1.7 microseconds at collection. The offline export contains only filtered event categories and timestamps. Its `host-link-events.json` SHA-256 is `68c3acac3bd8ef8582ccee6545792e970ea2bbfd0d1f7d1e6ae514544d31fbe8`. The derived `host-link.csv` SHA-256 is `23c9cced47ec8d844e9b2314818e2d84da4bad9f47f0071cbea47a2a60982ab8`. The local `recheck.sh` compares these to the original task windows, USB captures, HTTP collector ends and disarm records without communicating with the handset.

## Decision after owner 30

The host recorded three desktop crashes and the default temporary filesystem was full. A separate disk-backed scratch location allowed compilation. Regression tests ran in an isolated temporary filesystem. No unrelated crash files were removed or processes stopped. Neither the desktop failures nor the source-current transitions can be assigned as the cause of the network losses. The first network loss predates the three observed desktop crashes.

At that point the next qualifying comparison required a stable host and USB power path, a fresh reviewed candidate and a complete 360 s effort with 350 s simultaneous service before considering 610 s. Do not adjust the stability gate, delay an already refused operation, restore a spent authorization or infer approval from the H0 delivery. If host identity, grant or binding changes, recheck the current conditions before any launch.

For each linked registration, verify the original task and release, the unique AP hash, predecessor closure, independent verdict and VM receipts. Re-derive the USB proof, raw health projections, closed original transfer, partition digests, thermal trace, service identity and checksums. In the local evidence export, `recheck.sh` reads the original private receipts without opening a device or network session. At that stage it compared nine closures and 6,610 captures, replayed the two 600 s virtual intervals and checked the FYG8 bit definitions. It cannot regenerate the private evidence from a public checkout alone.

### Snapshot before the host cleanup

At this checkpoint the offline [360 s candidate 22](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-22/delivery.json) was distinct from autonomous owner 22. It passed both 350 s VM intervals with 1,398 complete 64 KiB bodies each. The longer [610 s candidate 20](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-20/delivery.json) could not advance on those simulated intervals alone. Both were unregistered and independently reviewed at that point. The lease was released after healthy original closure, with no open effect.

## Host and USB recheck

After the operator requested dump cleanup, nine core files were preserved in a private archive with checked hashes. The host temporary filesystem was 1% used. No new desktop crash or USB transition was observed in the preflight interval. The phone enumerated on the expected host link at 5 Gbit/s under Android. This is a negotiated USB link speed. The separately checked wired interface was up on the approved route. The reviewed v170 worker, same host boot, previous healthy closure, current grant and untouched safety gates were verified before resuming. These checks cannot identify a cause for the earlier LAN losses.

## First complete paced run

[Owner 31](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-31/task-1/closed.json) ran [candidate 22](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-22/delivery.json) once, 13:21:59–13:31:20 KST. Host records show the new USB control interface after the switch and its disconnect 0.298 s after disarm. There was no recorded hub or wired link event in the operation. The readiness battery was 25.3 °C and the preflight sample was 25.4 °C.

The 359.993 s workload averaged 1185.058 million iterations per second. First and last minute rates were 1184.562 and 1185.170, a change of +0.051%. All four workers accumulated at least 99.29% of elapsed time, rounded to two decimals. Interior small-core samples were 1785.6 MHz. No policy showed a sampled ceiling reduction. The 1,831 thermal sweeps peaked at 45.3 °C with a maximum gap of 203 ms. Seven battery readings over 361.710 s ranged from 26.7 to 29.8 °C.

Of 1,501 verified 64 KiB responses, 1,398 fell entirely in the central 350 s, giving 91,619,328 bytes at 2.0942 Mbps. The 35 ten-second bins ranged from 2.0447 to 2.0972 Mbps. Median, p95 and maximum HTTP times were 13.240, 17.442 and 32.821 ms. All five SSH identity reads matched, with median 150.834 ms. There were 84 acknowledgements, maximum gap 5.082 s, and a normal disarm. The single automatic return, fresh Android boot, hashes, health checks and 750 original captures were reverified. The local offline replay covered 7,360 captures across ten closures.

A deidentified Opus 5.5 High consultation concurred on proceeding only after these checks. The peak met the 60 °C progression limit and all battery samples were below 35 °C. The next comparison retains the same 64 KiB read and minimum 250 ms start spacing. The maximum nominal offered payload is 2.097152 Mbps. This test measures continuity under that limit. A single passing trial cannot establish reliability or explain the previous failures.

## Ten-minute result and replay

After the shorter result and original return were independently rederived, [candidate 20](../../workspace/private/outputs/s22plus-session-sustain-h0-20261214-20/delivery.json) passed a new readiness check at 30.2 °C with the original low debug setting. Its separate preflight battery reading was 29.7 °C. [Owner 32](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-32/task-1/closed.json) ran once from 13:33:20 to 13:46:52 KST. The same approved LAN endpoint, range read and timing applied. The four workers ran from guest uptime 79.192 to 689.188 s. The conservative service interval had 2.979 s to spare after accounting for clock alignment and guard margins. No other boot contributed.

- **Service.** All five SSH reads verified the boot identity. Their median was 173.625 ms. Of 2,500 checked responses over the stream, 2,397 were wholly inside 600 s. They contained 157,089,792 payload bytes. All 60 ten-second bins had 39 or 40 responses at 2.0447–2.0972 Mbps. HTTP times reached 35.383 ms. Ten-second p95 values ranged from 13.731 to 25.488 ms. The largest idle gap from the previous response end to the next request start was 240.019 ms.
- **Compute and heat.** The average was 1185.040 million iterations/s. First and final minute rates were 1184.347 and 1185.107. Worker CPU time covered 99.26–99.86% of elapsed time. The small cluster read 1785.6 MHz at all interior ten-second samples. None of the three policy ceilings fell below its initial value in the samples. There was no sustained slowdown at this load. Sub-sample throttling remains possible. The 3,081 sweeps of 17 CPU temperature sensors had a maximum gap of 202 ms. Eleven battery readings rose from 30.2 to 32.9 °C over 602.700 s. The last ended 14.453 s before work ended.
- **Return.** There were 134 watchdog responses, with a longest interval of 5.079 s. Verified normal disarm came 668.553 s after the first response. Host records place the control USB disconnect 0.184 s after disarm and contain no corresponding hub or wired link interruption. The original owner completed one automatic original BOOT return to a fresh Android boot. All four partition hashes, seven health checks and 784 captures matched. No forced fault or operator recovery was used in this run. The final Android USB link was back at 5 Gbit/s and the wired interface was up. The device lease was released with no open operation.
- **Limits and decision.** Stop this series here. This supports a paced single-client read service with four efficiency cores busy for ten minutes. It supplies no guarantee of day-long uptime, maximum LAN bandwidth, all-core cooling or reliability across boots. The 82.011 Mbps pilot had different pacing, response size and duration. Neither the earlier timeouts nor the successful runs isolate the effect of the host cleanup. A separate future capacity study would need controlled load steps and repeated independent boots.

### Reproduce the measurements offline

The private evidence export contains the full owner-to-candidate mapping in `replay.tsv`. From the original host and checkout, run `bash recheck.sh` in the export directory. It rederives the recorded identities, permits, closures, HTTP payloads and latencies, compares stored tables and checks the original host link timelines. This reuses no device authorization. Then run `python3 offline/series.py`, `python3 offline/summary.py` and `python3 offline/plot.py` in that directory to rebuild the charts. Raw captures, credentials and addresses stay private.

The final replay verified 8,144 captures across all 11 chained closures. It separately verified 18 VM receipts for candidates 22 and 20, including 14 non-completions and four normal cases. The 600 s handset figures come from the physical session only. Its AP SHA-256 is `6ccf3269231c51befaa7f68ad7e53c5b9ef11e1fb3b234e99107081234112966` and closure SHA-256 is `e5e5c30cf6a8cef2388a527171bfb854b9428101bf0fa8835960f770f7447f08`.
