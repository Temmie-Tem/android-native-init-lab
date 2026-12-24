# Why limit the first away writes

[Run 28](../../../reports/S22PLUS_LEAN_RUNS_2026-12-23.md) proved six hours of RAM service.
Runs 29 and 31 proved that two installed trees survived a restart. Run 31 drained I/O
at the heat stop and abandoned B. It never proved a committed upgrade or recovery from
a sudden stop. Both slots share one filesystem and one controller.

[The working copy](../../../reports/S22PLUS_SERVER7_DESIGN_H0_2026-12-24.md) keeps ordinary
writes across starts. Leave both verified closed copies untouched. A pending internal journal
can be normal after interruption. Only the kernel's writable mount may replay it inside the
same gate and budgets. Recorded filesystem errors or a refused mount mean RAM. No other fix.

Two VM cuts retained host caches. Away replay needs a working disk system after the same code
replayed the journal on this handset in an attended mid-write interruption. A watchdog reset
can test that path without proving survival of electrical power loss. No cut is approved here.

Within one run the same guest may restart writable services once after interruption if the
phone verifies clean kernel replay and a writable mount inside the gate. Otherwise use RAM.
The restarted part gets one run's block and flush ceilings, with no extra time. The runner
cannot see this. The caller checks the sealed image and run record. If a run ends without
close proof, any new away run with writes needs operator clearance in `checked_runs`.
An uncertain write or flush stops away writes. Never retry it or bypass a session stop.

**What the runner can check.** The optional consent and the task's declared scope and
ceilings must agree. A lower consent cannot reprogram a larger compiled gate.
The caller still has to verify the sealed code, real limits, clean and interrupted
runs, independent review and uncleared storage stops. The host cannot instantly revoke
a disconnected writer. Until the phone enforces loss of authority, use RAM.
The [host report](../../../reports/S22PLUS_STORAGE_AWAY_H0_2026-12-24.md) gives the evidence gaps.

**If the phone is lost or stolen.** Assume someone with the phone can read or copy
the working copy, both closed copies, home files and application secrets. No verified protection
at rest is established here. A signed record detects changes but does not hide data.
Restoring BOOT cannot erase those files. Keep irreplaceable data backed up elsewhere
and revoke exposed credentials from a trusted device.

## Later, for goal steps 5 and 6

A resident server would need an independently verifiable healthy service state without Android.
It would need local supervision across hangs, panic and power loss, bounded restart attempts,
a RAM rescue path independent of disk and network, and a safe stop on heat or lost telemetry.
Evidence must survive reboot and distinguish a live server, rescue and unresolved failure.
Physical Download and the original BOOT must remain usable during long trials without USB.
This proposal keeps today's restore and Android health checks.
