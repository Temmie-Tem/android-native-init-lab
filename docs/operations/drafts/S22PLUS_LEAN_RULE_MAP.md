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
| FYG8 clock and rail tables, panel command list, brightness ceiling and mandatory panel-off result | Drop | An out-of-range setting or prolonged static display can damage hardware before rollback. The general damage prohibition remains. |
| Mandatory W3 sequence, exact watchdog configuration, fault matrix and signed re-entry refusal | Drop | Even a demonstrated return can miss an early stall, reset loop or different failure class. The exact image still needs relevant handset evidence for unattended use. |
| Independent authenticated observer throughout, service admission and immediate stop on lost telemetry | Drop | A passive console can vanish along with the kernel. Only the image can enforce thermal shutdown or return while the host is blind. |
| Fixed recovery reserve, heartbeat, parked recovery and automated same-owner continuation | Drop | Host failure or a short window can strand the handset. The pending owner blocks another run but this runner cannot resume it. |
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
| Per-image automatic return for unattended operation | Keep | The operator identifies hands-off handset results for the same device, scope and image. |
| Bounded waits, single original restore, changed boot and full Android health | Move to code | Expiry ends new work while recovery can finish. |
| Independent diagnostics, raw-first captures and private result | Move to code | Save passive ACM and transport observations independently of the experiment outcome. |
| Sensor freshness, watchdog, charge controls and storage restrictions at runtime | Move to code | The guest must enforce these during loss of host contact. |
| Exact mux sequence, service protocols, LAN filtering, deployment and remote access | Drop | This path starts no network service or remote management channel. |
| Required timeline vocabulary, per-run report commits and goal updates | Drop | Keep private evidence and report failure without a paperwork dependency. |

## Scope of the implementation

The [runner](../../../workspace/public/src/scripts/revalidation/s22plus_lean.py) covers
self-returning RAM trials with ACM independent of the experiment. USB or console
failure studies need another observer. A silent console leaves boot progress unknown.
The host waits for Download and verifies the restored Android boot. It cannot force
a wedged guest to reset. A verified return says nothing about feature success.

Operator custody of the private session file, actual attendance and the absence
of physical intervention are trusted inputs. File permissions alone cannot prove
authorship. The shared target lease requires the existing execution checkout's
registry. The activation patch changes root bytes, so existing consumers that
pin that file may go stale even though the other target rules are unchanged.
