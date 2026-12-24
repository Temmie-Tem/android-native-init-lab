# Why limit the first away writes

[Run 28](../../../reports/S22PLUS_LEAN_RUNS_2026-12-23.md) proved six hours of RAM service.
Runs 29 and 31 proved that two installed trees survived a restart. Run 31 drained I/O
at the heat stop and abandoned B. It never proved a committed upgrade or recovery from
a sudden stop. Both slots share one filesystem and one controller.

Keep the previous authenticated tree untouched. A dirty or refused disk means RAM and
zero automatic fixes. A host VM kill retains host caches. I chose an attended mid-write
watchdog reset on this handset as the acceptable alternative to actual power loss.
It must demonstrate independent RAM fallback and preservation of the closed tree.
It cannot establish flash survival after electrical power loss. Neither rehearsal alone
nor a healthy Android result qualifies. No interruption test is approved here.

**What the runner can check.** The optional consent and the task's declared scope and
ceilings must agree. A lower consent cannot reprogram a larger compiled gate.
The caller still has to verify the sealed code, real limits, clean and interrupted
runs, independent review and uncleared storage stops. The host cannot instantly revoke
a disconnected writer. Until the phone enforces loss of authority, use RAM.
The [host report](../../../reports/S22PLUS_STORAGE_AWAY_H0_2026-12-24.md) gives the evidence gaps.

**If the phone is lost or stolen.** Assume someone with the phone can read or copy
both trees, retained trials, home files and application secrets. No verified protection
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
