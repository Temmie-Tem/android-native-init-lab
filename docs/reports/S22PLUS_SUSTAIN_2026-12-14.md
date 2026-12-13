# S22+ sustained CPU and Wi-Fi service experiment

SM-S906N / g0q / FYG8 · 14 December 2026 · KST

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

The approved host first verifies an authenticated SSH identity and current boot over the lab LAN. It then reads one 1 MiB temporary object at a time from the phone over Wi-Fi, with a new on-link TCP connection for every request. Each completed HTTP 200 body must match the expected size and SHA-256 including the same boot ID. There is no redirect or retry. The host records monotonic times, local port and digest for each response. The offer ends at the fixed time, an error, late heartbeat, cancellation or 65,536 completed responses. Five SSH reads are verified independently of the series.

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
