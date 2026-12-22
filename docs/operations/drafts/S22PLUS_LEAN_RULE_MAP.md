# S22+ lean rule map

**Inactive proposal for new FYG8 runs only. No text or session has been approved.**
The proposed cutover leaves the shared details in place for other targets.
Open owners keep their original recovery terms. No legacy operation reopens.

## Operator decisions on dropped protections

**These removals can cause permanent damage or loss of recovery. Decide before activation.**
Each row describes a residual risk even when both APs pass inspection.

| Existing protection | Proposed treatment | What the operator would accept |
| --- | --- | --- |
| SESSION mechanical denylist and independent review of undecidable effects | Drop | A BOOT archive can contain code that writes UFS, changes rails or disables protection. The host checks the envelope and trusts the selected code. |
| Fixed panel command list and visual darkness check | Drop | Stock limits and panel-off remain mandatory. A reported shutdown sequence alone cannot prove darkness or prevent a dangerous command. |
| Mandatory W3 sequence, exact watchdog configuration, fault matrix and signed re-entry refusal | Drop | Even a demonstrated return can miss an early stall, reset loop or different failure class. The exact image still needs relevant handset evidence for unattended use. |
| Mandatory authenticated service observer on every image | Drop | The optional BV21 path authenticates its permits and shutdown. In ACM-only trials the host can lose visibility when the kernel stalls. |
| Heartbeat and automatic takeover after host loss | Drop | The operator must invoke recovery explicitly after process death. An uncertain restore permits only health checks. |
| Historical global AP consumption ban and daily session limits | Drop | A fresh call after healthy closure can repeat an image or accumulate flash wear. An unresolved transfer never authorizes another attempt. |

## Disposition by group

Read against the [root](../../../AGENTS.md), [common details](../DEVICE_ACTION_CONTRACT_DETAILS.md),
[FYG8 target](../targets/S22PLUS_FYG8_TARGET_CONTRACT.md), [Process v2](../DEVICE_ACTION_PROCESS_V2.md),
[profile index](../S22PLUS_PROFILE_ROUTING_INDEX.md) and [base v2](../S22PLUS_BASE_V2_CAPABILITY.md).
“Move to code” identifies where the check belongs. Guest requirements still depend on the selected image.

| Rule group | Disposition | Reason |
| --- | --- | --- |
| Exact handset, firmware, isolation, physical Download fallback | Keep | An ambiguous endpoint can send BOOT to the wrong handset or prevent recovery. |
| BOOT-only transfer, UFS and other partition exclusions, immutable hardware protections | Keep | Boot rollback cannot undo damage elsewhere. Separate operator approval is required for other writes. |
| G2, ext4, Debian installation, APT, R1, package changes, L2 storage and L4 rescue exceptions | Drop | None conveys write authority to the lean runner. |
| Stock clock, rail and brightness limits, panel off beyond ten minutes | Keep | The guest must enforce these even when the host loses visibility. |
| Battery and time reserve before departure | Keep | Check the task’s minimum battery percentage on the same boot and allow time for transfer, return and final health. |
| Charger and PMIC protection, thermal stop | Keep | Allow charging on/off only and stop when readings are unsafe or lost. |
| L3 voltage decrease exception | Drop | Even a decrease changes the setpoint. |
| Credentials, identifiers, raw logs and personal data | Keep | Sensitive material stays local and private. |
| One operator grant, attendance, cancellation and expiry | Keep | Bind a finite scope to one device across many runs. |
| One-shot approvals, separate D0 freshness receipt, enrollment and daily scheduling | Drop | One call checks the live session and proceeds directly from D0. |
| V1/V2 pilot, USB, LAN, soak and native trial-specific predecessor chains | Drop | Historical ordering gives no evidence about the next boot. |
| Policy digests, source census, fixed builds and image pins in rules | Drop | Image swaps and fixes change task inputs without rewriting the contract. |
| Independent review of changed charger, PMIC, write, recovery or watchdog code | Keep | Review changes to hazardous behavior once. |
| Other review triggers, repeated reviews, operation receipts and fixed qualification matrix | Drop | Routine development can use focused tests. |
| Shared runner lock, pending owner, intent before effect and no uncertain retry | Move to code | Serialize control and retain the unresolved owner across process loss. |
| AP size, digest, single member, decoded BOOT digest and demonstrated restore | Move to code | Check task and retained profile bytes and existing recovery evidence before D0. |
| Current health, battery, LOW, Type-C binding, departure and fresh Download generation | Move to code | Check the physical route while the action is still preventable. |
| Per-image automatic return for unattended operation | Keep | The operator identifies an earlier attended hands-off return that closed healthy for the same device, scope and image. |
| Bounded waits, original restore, changed boot and full Android health | Move to code | The same pending owner can finish after interruption without replaying an uncertain transfer. |
| Independent diagnostics, raw-first captures and private result | Move to code | Save passive ACM and transport observations independently of the experiment outcome. |
| Sensor freshness, watchdog, charge controls and storage restrictions at runtime | Move to code | The guest must enforce these during loss of host contact. |
| Signed mux receipt, same-boot permits, LAN registration and service trace | Move to code | BV21 binds the measured LAN interface through station collection and verifies USB samples and shutdown. |
| Deployment, public access and general remote administration | Drop | Neither path grants these capabilities. |
| Required timeline vocabulary, per-run report commits and goal updates | Drop | Keep private evidence and report failure without a paperwork dependency. |

## Scope of the implementation

The [runner](../../../workspace/public/src/scripts/revalidation/s22plus_lean.py) keeps
ACM independent. A task can add `station` with the path, size and SHA-256 of
its private BV21 delivery. The measured interface index stays fixed for that run.
Loss of station evidence never gates return. A reported thermal trip holds
automatic restoration until the operator makes the hardware safe and invokes
`recover()`. Set `min_battery_pct` for the workload. BV21 needs `return_seconds`
of at least the service duration plus 1,487 s for startup, watchdog reset,
refused re-entry and Download detection. The host cannot enforce guest limits
or force a wedged guest to reset.

A repeat can reference the retained `closed.json` by path and SHA-256 in
`repeat_from`. It takes handset and recovery inputs from the bound task and
checks the requested delivery, AP and BOOT hashes. Old grants stay consumed.
The operator can restrict a session to one image with `ap_sha256`.

After host process loss, `recover()` uses only the pending lean owner, the
saved physical lane and original BOOT. A confirmed pre-spawn refusal or
complete, path-matched local parse rejection proves the transfer never began.
A timeout, lost result or partial output does not. After possible transfer,
require a different Android boot. If neither transfer was attempted and the
original Android is still running, recheck it without rebooting or flashing.
Only fresh healthy Android closes an owner. Never restart the experiment to recover.

Operator custody of the private session file, actual attendance and the absence
of physical intervention are trusted inputs. File permissions alone cannot prove
authorship. The shared target lease requires the existing execution checkout's
registry. The activation patch changes root bytes, so existing consumers that
pin that file may go stale even though the other target rules are unchanged.
