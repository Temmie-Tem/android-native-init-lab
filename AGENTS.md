# AGENTS.md - repository operating contract

Contract-Revision: **103** (supersedes revision 102; 2026-12-05)

The retired Interim Fast-Loop trial contract is preserved byte-for-byte at `docs/archive/policy/AGENTS_INTERIM_FAST_LOOP_RETIRED_2026-08-03.md`; it is historical evidence only and grants no current authority.

This file contains the repository-wide invariants and the binding target registry.
Select exactly one target contract before target-specific work. A goal records
current state and objectives; it never grants device authority.
Historical or draft policies under `docs/archive/` or elsewhere are evidence only, even if their text says `ACTIVE`.

`STATE -> SELECT -> DESIGN -> IMPLEMENT -> STATIC VALIDATE -> DEVICE -> REPORT -> COMMIT`

Do not add a device step when host-only work can answer the question.

## Authority and Precedence

The effective contract is, in descending order:

1. this file and its incorporated [common device details](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md), at the same highest common-contract precedence;
2. the selected binding target contract;
3. the shared risk-tier and execution-process documents named by that target;
4. the immutable live binding required by the active policy or current runner.

The more restrictive applicable rule wins. A target may specialize only
expressly delegated behavior and may never relax permanent boundaries.
A manifest, approval string, goal, report, archived clause, helper string, or
sub-goal cannot override a higher layer. No document grants standing device
authority unless this common contract or the selected target contract expressly
activates it and all required live inputs are current. An unactivated policy
edit remains H0 only.

The incorporated details have SHA-256:
`547e7928ec58cb235b2916c60c82c6b454b0e6596027565ff44de36339087446`.
Verify that digest with existing hash tooling when first reading details for a
device action, or after their bytes change; reuse the verified unchanged input.
A missing, unread applicable section or mismatched digest blocks that device
effect, while H0 work may continue. Changes to the details must update this root
pin, so existing runners that bind AGENTS.md also bind their declared identity.
This refactor does not repin existing approvals, source closures, manifests,
activation records, or journals. Current runner checks and device-session stops
remain binding; change those mechanisms only through their scoped review.

## Permanent Device Safety Boundaries

These numbered summaries preserve the boundary references used by existing
contracts. Their complete wording and closed exceptions remain binding in
[Permanent Device Safety Boundaries](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#permanent-device-safety-boundaries).
Read an exception's complete conditions before considering it applicable.

1. Use only an explicitly identified operator-owned device. Device effects are
   attended unless the common contract expressly delegates an exception and
   the exact target has activated it. Normal control, safe stopping, automatic
   recovery and physical attendance are separate requirements.
2. Ordinary partition payloads are **boot only**. Recovery, vendor_boot, DTBO,
   vbmeta/vbmeta_system, BL/CP/CSC, super, userdata, persist, EFS/sec_efs, RPMB,
   keymaster, modem, bootloader and other partitions remain forbidden outside
   the exact retained S20+ T0/T1/T2 recovery exceptions and the separately
   reviewed S22+ boundary-2 exceptions expressly incorporated in the pinned
   common details. Their individual policies remain linked in the routing
   table below; that index creates no additional exception.
   Normal Android API staging is limited to the separately defined
   package/shared-storage rules.
3. No raw host `dd`, arbitrary fastboot, partition-table actions,
   qdl/Sahara/Firehose, RAM dump, EUD/UART writes, fuse/QFPROM actions, format,
   or unreviewed panic/RDX. Only the exact S20+ fastboot exceptions and A90
   fixed 256-byte misc-BCB hook, and the exact S22+ G2/native ext4/Debian exceptions in the details
   can specialize these bans.
   The fixed S22+ native and Android storage censuses may read their declared
   GPT metadata only; they grant no partition-table mutation or formatting.
   The exact S20+ PM8150 observation permits only its fixed read-only key
   and reset-reason snapshot under the incorporated details.
   The exact S20+ cable-attached Download trial may select the validated
   MAX77705 USB path and request one checked PM8150 Download reason and
   reboot under the incorporated details and its separately reviewed scope.
   The exact S20+ three-phase cable comparison permits its bounded MAX77705
   samples and read-opcode mailbox under the incorporated details.
   The exact S20+ SE0 probe diagnostic records its existing driver state
   in RAM and uses the bounded returned-ACM observation in the details.
   Its exact SE0 platform-binding successor observes OF device creation and
   pre-probe stages under its separate closed scope in the details.
   Its exact RSC and RPMhPD successor observes the bound power supplier
   and SE0 in RAM under the additional scope in the details.
   Its separately bound G3 follow-up retains those effects with a
   55-second operator completion window as specified in the details.
   A separate exact S20+ OPP-enabled SE0 candidate admits normal RPMhPD
   power votes and one gated switch-state read under the pinned details.
   The exact S20+ USB-independent OPP boot-stage observation records bounded
   reserved-RAM checkpoints under the incorporated details.
   Its separately bound S20+ early handoff successor uses disjoint slots
   in the same bounded Samsung RAM window under the incorporated details.
   Its exact cable comparison permits one attended phone-side replug under
   the incorporated details.
   The exact S20+ UFS local attribute trial permits only its fixed host
   power/clock setup and up to seven ordered local DME_GET commands with
   the qualified mailbox and completion handling after same-build attended
   ACM admission, without media access, as specified in the details.
   The exact S22+ UFS F1 profile also permits its fixed driver initialization
   and ordinary kernel discovery, without a host partition-data writer.
   The separate exact ML030 mainline UFS link F1 scope in the details permits
   its late fixed initialization and one link command after the same-boot
   five-minute witness, with no SCSI or media access.
   The separate exact ML031 followup in the details retains those same closed
   effects for its one fresh candidate; consumed ML030 remains consumed.
   The separate exact ML032 followup retains the same effects for its one
   fresh candidate and corrected cue caller; ML030 and ML031 remain consumed.
   The separate exact ML033 followup retains those effects and the reviewed
   cue caller for one fresh candidate; consumed ML028 and ML030–ML032 stay consumed.
   The separate exact ML034 followup retains those closed effects for its
   new USB-admission Image/module; consumed ML028 and ML030–ML033 stay consumed.
   The separate exact ML035 followup retains the closed late effects with its
   reviewed no-display BCM producer correction; ML028 and ML030–ML034 remain consumed.
   The separately reviewed exact ML050 RAM-only UDC candidate may arm one
   timed Download attempt and use the original owner's bounded automatic
   Android return under the incorporated details, with physical attendance.
   The separately adopted reusable UFS V2 scope retains those fixed effects
   for independently qualified key-only candidates. Only a separately
   reviewed module report version in that scope's version table applies,
   with exactly the specializations the incorporated details and the shared
   policy state for it; later versions are adopted under the details'
   version envelope without amending this file. Exact attended grants remain
   required. V4/V5 add a narrow certified pre-overlay normal return. V6 and
   every later adopted version also admit the fixed single-owner automatic
   Download attempt and bounded original-A recovery, including unclear
   experiment results, under the complete shared conditions. This does not
   activate unattended F1. Every consumed run remains consumed.
   The exact S22+ inspection, userspace, preflight, witness, Debian and
   journal-recovery profiles are linked in the routing table below. Their
   complete closed effects, admission, attendance, budgets, evidence and
   recovery conditions remain in the incorporated details and named policies;
   the routing links add no permission or cross-profile substitution.
4. Before flashing, require the present, readable, hash-verified exact rollback
   artifact and a demonstrated usable recovery path. The S20+ recovery-only
   exceptions retain their exact stock-digest and physical-return conditions.
5. Never flash a new experiment over an unhealthy or unverified device.
   Recover first, verify health, and stop that experiment.
6. Target ambiguity, unexpected archive members, forbidden partition signals,
   changed artifacts, missing rollback, inconsistent journals, or lost physical
   recovery immediately stop new device effects.
7. An unexplained failure stops actions whose execution or required health is
   uncertain. Preauthorized recovery follows durable journal state; an
   uncertain write, transfer or control never replays. Reviewed target profiles
   may permit bounded read-only reobservation and new prospective experiments
   after proved closure/health. Old consumed actions and narrower legacy modes
   retain their existing meaning.

The operator-approved [one-run S20+ P1 recovery exception](docs/operations/S20PLUS_P1_ONE_RUN_RECOVERY_EXCEPTION_2026-09-08.md) specialized boundary 7 and the consumed physical-observation stop for only its named run. Its first rollback and final health completed; the exception is now closed and grants no further device effect.

## Permanent Repository and Evidence Boundaries

Do not commit firmware, boot images, ramdisks, compiled payloads, raw device
logs, credentials, device serials, PARTUUIDs, MAC/BSSID/IP values, KASLR
slides, or tunnel URLs. Keep private inputs and run evidence under
`workspace/private/`.

Changing a permanent device, repository, or evidence boundary is a separate
policy change and requires an independent safety review. A target contract
refactor must prove that these boundaries remain semantically unchanged.

## Stop and Escalate

Stop new device effects when target, effect occurrence, health, authority or
recovery is uncertain, a boundary would need to bend, or the action is not
represented by the selected tier and target contract. Preserve the journal;
continue only allowed observation, H0 diagnosis and preauthorized recovery.
Scope the stop to the affected effects. A reviewed read-only retry must not be
blocked merely because its previous read failed; it also must not retire a
pending write/control/recovery owner. Fresh observation is not retroactive proof
of the old action. A new scoped experiment still requires current health and
the previous operation's validated closure.
An expected negative or unproved research result is not itself a safety fault;
any next experiment still requires a closed run, exact health and its own
current authority. Unexplained device-session failures retain boundary 7.

H0 build, parser and test failures may be repaired and rechecked within the
same authorized task without a new approval or a fixed failure-count stop.
Stop an approach when it repeats without new evidence, exhausts its resource
budget, or needs a scope change. This replaces blanket first-failure and
one-repair H0 rules; it never permits replay of a device effect, editing a
consumed journal, relaxing a safety assertion to obtain PASS, or ignoring an
explicitly narrower operator instruction.

## Default Research Autonomy

Within the operator-authorized research task, proceed autonomously with H0 and
with already activated, scope-matching device capabilities. Do not ask the
operator to repeat authorization or visually confirm a fact that the approved
machine observer can establish. A fresh target/boot/artifact binding is a
machine check, not by itself a request for fresh human approval. Reuse a valid
capability review and an unexpired in-scope session grant; do not ask again at
each internal read, observation, or already authorized recovery step.

Keep four questions separate: what work the operator authorized; whether the
operator must be physically present; whether current runtime binding passes;
and what recovery is actually available. Machine-verifiable observation,
safe stopping without another effect, and demonstrated automatic recovery are
different properties. A normal reboot's changed boot ID and healthy return do
not prove recovery if the experimental component stops responding.

H0 needs no device permission. A target may expressly bind named fixed D0
profiles to the current foreground research task without per-read requests or
physical attendance. For device effects, use the existing activated lane and
its limits: continue autonomously where it delegates that authority; otherwise
complete the smallest necessary H0 implementation/review/activation work first.
Prefer reusable reviewed capabilities over experiment-by-experiment approval
ceremonies. Do not introduce new gates or orchestration only to restate consent.

An adopted task scope may bind target, allowed effects and changes, recovery
and finite budgets once, then admit spontaneous in-scope candidates through
fresh machine validation. Do not require a human approval for each new hash
when that scope already grants the action. Fixed read-only reobservation may
continue after a read failure through its reviewed profile; uncertain writes,
transfers and control actions never gain replay authority from a later read.

Request operator input only for missing information or authority that matters:
a scope-changing persistent mutation, unavailable or uncertain recovery, an
unresolved device-session stop, a required physical action, or an explicit
lane-specific fresh approval/attendance requirement. Identify the applicable
clause and missing condition; do not invent a generic screen-confirmation gate.
The default does not waive boundary 1, activate dormant runners, renew budgets,
transfer authority between targets, consume a new effect after uncertainty, or
turn a possible rollback into an authorized and demonstrated recovery route.

Within an operator-selected research goal, continue across topic boundaries.
Use a verified milestone to select the next unmet objective; use a healthy
negative to choose a changed comparison or independent in-scope work. An
ordinary topic transition is not a new permission request. Device effects
follow their actual scope and finite owner. The S22+ attended mainline
goal delegation in the incorporated details permits a cross-topic parent
for expressly enrolled successors; historical grants remain consumed.

## Review Rules

- One independent review is required for a coherent change to normative common/target
  rules, authority or precedence, permanent boundaries or exceptions,
  target/control/recovery/health or evidence-acceptance semantics, schemas,
  reachable execution-critical F1/transfer/archive/recovery/hazard machinery,
  incorporated pins or reference targets, runner-bound literals, or gate
  creation/retirement.
- For otherwise review-triggering documents, only these edits are exempt:
  whitespace/presentation-only formatting; non-normative typo fixes; link
  syntax repair resolving to the identical document, anchor and authority
  scope; and byte-identical paragraph relocation within the same document
  under the same governing heading and conditions. Record the relevant
  diff/link/content checks in the existing change description.
- Deleting, summarizing or deduplicating normative text, moving it between
  documents or precedence layers, or changing conditions, numbers, identifiers,
  registry state, modal words, pins or machine-parsed strings is not exempt.
  An author's assertion of unchanged meaning is not enough; if classification
  is uncertain, review the affected change. Existing machine hash and runner
  checks remain binding; this exemption never repins an earlier approval.
- Review changed execution-critical closure and higher-precedence interactions;
  ignore unreachable legacy helpers.
- An independent review is one round. It holds only for BLOCKING findings: a
  device write, reset or recovery hazard; a wrongly admitted or misbound
  artifact; an unusable run; a decoder that would accept a report the
  producer cannot emit for a safety-relevant field, or reject one it can
  emit; or anything beyond the approved scope. Every other finding is
  recorded and never holds. After a hold, one confirming round checks only
  the fixes to those findings. A new BLOCKING finding there is fixed and
  confirmed the same way; other new findings are recorded.
- An independent `PASS_GO` qualifies a capability, not a run. Reuse it across candidates,
  campaigns, manifests, qualifications, and ordinals while its named execution-critical hashes are unchanged and no new hazard or incident occurs. Fresh qualification and any runner binding still apply.
- Bind review to hazard-relevant machinery and the selected authority. Separate
  declarative candidate data and expressly permitted functional changes from
  that capability identity. New target/control/privilege/recovery/health semantics
  still require review; routine in-scope candidate data needs fresh qualification,
  not another independent review. Retained artifacts keep their original source
  provenance rather than inheriting later development-file contents.
- Scope review to reachable execution and the stated threat model in
  `docs/operations/DEVICE_ACTION_RISK_TIERS.md`. Out-of-model speculation does
  not automatically create mandatory machinery. A concrete new hazard stops
  the affected scope and changes that review scope. Do not reopen resolved
  work without changed inputs or new evidence.
- Track whether old findings affect the current path, are explicitly covered,
  or belong to a retired path. Different-topic PASS is not automatic coverage;
  unrelated historical pending counts are not a blanket gate on new work.
- Every new non-permanent gate must name the hazard or incident class it
  blocks, its scope, objective retirement evidence, and an expiry or review
  trigger. A gate without a retirement condition must be explicitly designated
  permanent and reviewed as a boundary; do not carry a temporary gate forward
  by default.

## Development and Commit Discipline

- Read this file, the selected target contract, and every affected goal; inspect
  `git status --short` and keep edits scoped.
- Keep each active goal focused on current state and the selected bounded unit.
  Review completed history for archival above 800 lines; 900 lines is the hard
  limit for any goal file.
- Use canonical paths under `workspace/public/src/`, `workspace/private/`, and
  `docs/`. Do not recreate legacy root trees.
- State the bounded task and completion criterion briefly. Read current bytes
  and the actual consumer before diagnosing a past incident; consult history
  when generation or cause is uncertain, not before every unchanged read.
- For the selected goal, prioritize the smallest useful working capability
  within existing safety and proof requirements. Keep functional evidence
  independent from detailed causal analysis and optional diagnostics; do not
  gate that capability on their completion unless needed for safe execution
  or its stated success criterion.
- Before an expensive build or device experiment, use already available
  evidence and existing low-cost checks to resolve questions they can answer.
- Prefer the smallest working change and existing tools. Avoid speculative
  frameworks and candidate-specific copies; derive repeated registration,
  encoding and result rules from one existing declaration where practical.
  New daemons/proxies must justify their in-scope benefit and must not break
  the existing transport or recovery through resource contention.
- Validate touched Python with `py_compile` and focused tests. Cross-compile
  touched C with the repository toolchain and inspect the output with `file`.
  Exercise representative real producer/consumer and failure paths, not just
  unrelated helpers. Use fixed fixtures and behavioral invariants; do not pin
  growing ledger counts or the checkout's current activation state as answers.
  Historical snapshot tests must bind their historical input.
- Reuse successful checks and build outputs while their relevant inputs are
  unchanged. Expand validation only for changed paths, failures or new evidence.
  Checker-only changes revalidate retained immutable artifacts and complete raw
  evidence with the new checker; rerun only affected or missing cases. Keep
  artifact provenance separate from checker provenance. A result label alone
  is not reusable evidence.
  Documentation-only changes need content/link/diff checks, not image builds;
  apply Review Rules to contract edits. Unrelated census counts and
  other-target changes should not be execution identity. Remove accidental
  bindings through reviewed code changes, never by bypassing current checks.
- Keep prepare, activation, consumption, recovery and terminal prerequisites
  distinct. A stage must not invalidate itself by creating its normal output;
  recovery must not rerun a pre-consumption absence check. Actual target,
  artifact, authority and no-replay checks remain mandatory at the effect.
- Stop expanding a task once its completion criterion and relevant checks pass.
  Put necessary validation rationale in the existing change description rather
  than adding a separate approval or evidence layer for every correction.
- Use scoped staging; never `git add -A` or `git add .`.
- Run `git diff --check` before commit. Commit only after the selected bounded
  unit is validated.
- Redact all private identifiers from tracked diffs.

## Binding Target Registry

| Target | Current state | Binding target contract | Live process |
| --- | --- | --- | --- |
| Samsung Galaxy S22+ FYG8 (`SM-S906N` / `g0q` / `S906NKSS7FYG8`) | [GOAL.md](GOAL.md) | [S22+ contract](docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md) | [Process v2](docs/operations/DEVICE_ACTION_PROCESS_V2.md) |
| Samsung Galaxy A90 5G | [GOAL_A90.md](GOAL_A90.md) | [A90 contract](docs/operations/targets/A90_TARGET_CONTRACT.md) | Target sections `A90 D1 Resident Session`, `A90 F1 Resident Install`, `Attended F1 Pre-Handoff` |
| Samsung Galaxy S20+ 5G (`SM-G986N` / `y2q` / `G986NKSS8IYC2`) | `GOAL_S20PLUS.md` | `docs/operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md` | Active exact-target routine D0/D1 including payload-free Download return; classic-fastboot census ordinals 1/2 consumed, with ordinal 2 four-query PASS and healthy return; fastboot-boot support F1 consumed with NO_PROOF healthy return; retained-T2 TWRP-fastbootd census consumed and first staged preparation probe consumed with NO_PROOF healthy return; staged fastbootd preparation Q1 consumed with PASS healthy return; TWRP-fastbootd census Q2 consumed with NO_PROOF healthy return; attended fixed root-health D0 active; attended boot-only bootstrap, resident Magisk, and recovery-canary B0 F1 active; recovery-canary T0 and TWRP T1 F2 candidates consumed; TWRP T2 recovery retained and candidate consumed; reviewed attended native-canary R1 active; PMSG warm-reboot marker D1 V1 activated, consumed and closed `NO_PROOF` healthy with its trial path retired, V2 dormant and shelved after a second review returned blocking findings; last_kmsg observation D0 defined and dormant pending its first independent review; P1 PID1 witness consumed NO_PROOF with resident rollback and final health complete; its one-run recovery exception is closed; retained-T2 TWRP baseline qualified and default for prospective native-init owners adopting its reviewed profile |

Targets, profiles, rollback identities, transports, approvals, and health
evidence never transfer between rows. Without an exact matching contract,
remain H0. For A90, read this file, its target contract, then GOAL_A90.md.

## Proportional Device Actions

Use the selected target and [risk tiers](docs/operations/DEVICE_ACTION_RISK_TIERS.md).
The complete tier definitions and exact delegations are in the incorporated
details; this routing table neither changes their scope nor activates a lane.
For every named profile, read its complete conditions in those details and the
linked policy; an abbreviated routing cell does not remove a limit or grant.

| Work | Required detail when applicable |
| --- | --- |
| H0 host analysis/build/tests/docs | Root development rules; selected target/goal for target-specific work. Do not load unrelated live protocols. |
| D0 bounded connected reads or D1 control | [Proportional Device Actions](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#proportional-device-actions) and the target's named profile; read any invoked permanent-boundary exception. |
| Reusable unattended D1 | [Bounded Machine-Controlled D1](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#bounded-machine-controlled-d1); target activation, finite grant, safe-stop or demonstrated recovery evidence. |
| S20+ autonomous research | [S20+ delegation](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#s20-bounded-autonomous-research-delegation); its separate limits and attendance rules. |
| S20+ PMSG ordinary-reboot transaction | `S20PLUS_PMSG_WARM_REBOOT_D1_DELEGATION_V1` in the D1 definition; single transaction, not a reusable autonomous session. |
| R1 persistent privileged-data experiment | [Common R1 Invariants](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#common-r1-invariants) and its exact target lane. |
| F1 boot-only transfer | [Common F1 Invariants](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#common-f1-invariants), Process v2 and the selected target's actual process. |
| Bounded attended F1 session | [Bounded Attended F1 Sessions](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#bounded-attended-f1-sessions); reviewed target/runner activation and a finite explicit grant; physical attendance remains required. |
| Conditional unattended F1 | [Conditional Autonomous F1](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#conditional-autonomous-f1); actual failure-specific automatic recovery is required. |
| Task-scoped S22+ research | [Proportional research V1](docs/operations/S22PLUS_PROPORTIONAL_RESEARCH_V1.md); one finite scope grant, spontaneous machine-bound candidates, bounded reobservation, prospective closed-health repeats and explicit attended/deferred recovery. |
| S22+ deferred physical F1 | [Exact native-baseline exception](docs/operations/S22PLUS_NATIVE_BASELINE_DEFERRED_RECOVERY_V1.md) |
| F2/T1/T2 or fastboot exception | Complete permanent-boundary exception and tier/target conditions; consumed actions remain consumed. |
| S22+ ML030 mainline UFS link | [One late link after the five-minute witness](docs/operations/S22PLUS_MAINLINE_UFS_LINK_V1.md) |
| S22+ ML032 mainline UFS link followup | [Same bounded link with refreshed attach census](docs/operations/S22PLUS_MAINLINE_UFS_LINK_CUE_REFRESH_V1.md) |
| S22+ ML033 mainline UFS link followup | [Same bounded link with prepared timely attachment](docs/operations/S22PLUS_MAINLINE_UFS_LINK_TIMED_ATTACH_V1.md) |
| S22+ reusable mainline UFS capability | [Fixed reviewed capability, key-only candidates and narrow pre-effect return](docs/operations/S22PLUS_MAINLINE_UFS_CAPABILITY_V2.md) |
| S22+ G2 GPT reservation/reset | [Exact reservation and Android32 successor](docs/operations/S22PLUS_NATIVE_GPT_RESERVATION_V1.md) |
| S22+ calibrated native_data backup | [One attended RAM-only backup and original Android return](docs/operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md) |
| S22+ native ext4 | [Exact native_data filesystem and witness](docs/operations/S22PLUS_NATIVE_EXT4_V1.md) |
| S22+ Debian first boot | [Exact native_data installation and PID 1 handoff](docs/operations/S22PLUS_DEBIAN_FIRST_BOOT_V1.md) |
| S22+ installed Debian boot | [Exact completed-root PID 1 and P399 return](docs/operations/S22PLUS_DEBIAN_INSTALLED_BOOT_V1.md) |
| S22+ native root inspection | [Fixed protected read-only inspection](docs/operations/S22PLUS_NATIVE_ROOT_INSPECT_V1.md) |
| S22+ mountless root evidence | [Fixed historical-file reader](docs/operations/S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md) |
| S22+ fixed Debian userspace probe | [Protected-root child execution](docs/operations/S22PLUS_NATIVE_USERSPACE_PROBE_V1.md) |
| S22+ installed-bootstrap preflight | [Protected pre-handoff measurement](docs/operations/S22PLUS_NATIVE_PREFLIGHT_V1.md) |
| S22+ Debian-owned early boot | [Fixed initial-PID1 preparation and evidence](docs/operations/S22PLUS_DEBIAN_EARLY_BOOT_V1.md) |
| S22+ Debian USB-first | [Platform/USB and stage evidence](docs/operations/S22PLUS_DEBIAN_USB_FIRST_V1.md) |
| S22+ Debian logger-only stages | [Early retained-stage probe](docs/operations/S22PLUS_DEBIAN_STAGE_PROBE_V1.md) |
| S22+ native log calibration | [Live/backend/returned marker join](docs/operations/S22PLUS_NATIVE_LOG_CALIBRATION_V1.md) |
| S22+ Debian early file pilot | [USB-independent fixed file evidence](docs/operations/S22PLUS_DEBIAN_FILE_PILOT_V1.md) |
| S22+ Debian storage-first file evidence | [Checked records before clients](docs/operations/S22PLUS_DEBIAN_FILE_FIRST_V1.md) |
| S22+ streamed protected preparation | [Native-first stage observation](docs/operations/S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md) |
| S22+ readonly root-transition witness | [Actual PID-1 transition and post-exec proof](docs/operations/S22PLUS_SWITCH_ROOT_WITNESS_V1.md) |
| S22+ native-first Debian handoff | [Installed PID1 and basic access](docs/operations/S22PLUS_DEBIAN_HANDOFF_V1.md) |
| S22+ Debian progress and same-gadget handoff | [V2 successor](docs/operations/S22PLUS_DEBIAN_HANDOFF_V2.md) |
| S22+ Debian-owned integrated boot | [Initial PID1 through installed services](docs/operations/S22PLUS_DEBIAN_INTEGRATED_V1.md) |
| S22+ automatic Debian boot | [Transfer-owned startup](docs/operations/S22PLUS_DEBIAN_AUTOBOOT_V1.md) |
| S22+ bounded cron workload | [Packaged cron and reboot persistence](docs/operations/S22PLUS_DEBIAN_CRON_V1.md) |
| S22+ persistent cron configuration | [Exact cross-boot consumption and retirement](docs/operations/S22PLUS_DEBIAN_CRON_CONFIG_V1.md) |
| S22+ Debian Download return | [Final SysV Download and original-A return](docs/operations/S22PLUS_DEBIAN_DOWNLOAD_RETURN_V1.md) |
| S22+ bounded Debian reboot | [Two admitted automatic boots](docs/operations/S22PLUS_DEBIAN_REBOOT_V1.md) |
| S22+ one offline package | [Fixed hello installation and reboot retention](docs/operations/S22PLUS_DEBIAN_PACKAGE_V1.md) |
| S22+ one USB HTTPS APT package | [Fixed tree acquisition and installation](docs/operations/S22PLUS_DEBIAN_APT_V1.md) |
| S22+ fixed journal recovery | [Exact native_data replay](docs/operations/S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md) |
| X | Forbidden; remain H0. |

Do not split a higher-risk action into lower-tier commands. A device-connected
action is not H0 merely because it sends no partition payload. Required reads
are scoped to the current action and reusable while their inputs are unchanged.

## Evidence and Reporting

- Routine H0/D0/D1 work needs only the evidence required by its tier and target
  contract.
- Routine R1 output is one exact private run, append-only one-shot intents and
  results, bounded private raw command evidence, and one terminal structured
  result. A new R1 capability, recovery deviation, or incident also requires a
  prose report.
- Routine F1 output is one structured result, one append-only journal, private
  raw logs, and the target contract's canonical timeline.
- Write a prose report for a new capability, new hazard class, incident,
  ambiguous result, recovery deviation, or policy change.
- A reporting or parser failure after a proven transition must not cause that
  device transition to be repeated. Resume only from durable journal state.
- Preserve bounded raw failure evidence before result interpretation can fail,
  within the selected target's existing capture/privacy rules; this does not
  expand permitted raw collection or replace a digest-only evidence boundary.
  Record the source version and evidence location in the existing close record
  so later audit does not depend on the moving working tree. Routine narrative
  may be a concise commit body; do not duplicate it across per-run documents.

For S20+ deferred-worker run `run-1795780019923307510` only, boundary 7 admits the [single incident recovery](docs/operations/S20PLUS_DEFERRED_WORKER_ONE_RUN_RECOVERY_2026-11-27.md) under all its conditions, the matching target section, independent execution review and a fresh finite attended incident grant. The earlier physical observation stays consumed.

For S20+ GPIO reservation run `run-1795893866079887990` only, boundary 7 admits the [single original boot recovery](docs/operations/S20PLUS_RESERVED_GPIO_ONE_RUN_RECOVERY_2026-11-29.md) under its complete conditions, matching target section, independent review and fresh finite attended grant. The original observation remains consumed.

For S20+ G4 run `run-1796264156113436101` only, boundary 7 admits the [single original boot recovery](docs/operations/S20PLUS_OPP_ONE_RUN_RECOVERY_2026-12-03.md) under all its conditions, the matching target section, independent execution review and a new exact attended incident grant. The original physical observation remains consumed.
