# AGENTS.md - Samsung phone research lab

Contract-Revision: **176**

This file contains the repository-wide invariants and the binding target registry.
Select exactly one target contract before target-specific work. Read its applicable rules and all
affected goals. Goals grant no authority. Without an exact match stay on the host (H0). Connected work is never H0.

## Binding Target Registry

| Target | Current state | Binding target contract | Live process |
| --- | --- | --- | --- |
| Samsung Galaxy S22+ FYG8 (`SM-S906N` / `g0q` / `S906NKSS7FYG8`) | [GOAL.md](GOAL.md) | [S22+ lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md) | [Lean runner](workspace/public/src/scripts/revalidation/s22plus_lean.py) |
| Samsung Galaxy A90 5G | [GOAL_A90.md](GOAL_A90.md) | [A90 contract](docs/operations/targets/A90_TARGET_CONTRACT.md) | Target sections `A90 D1 Resident Session`, `A90 F1 Resident Install`, `Attended F1 Pre-Handoff` |
| Samsung Galaxy S20+ 5G (`SM-G986N` / `y2q` / `G986NKSS8IYC2`) | [GOAL_S20PLUS.md](GOAL_S20PLUS.md) | [S20+ lean contract](docs/operations/S20PLUS_LEAN_CONTRACT.md) | [Lean runner](workspace/public/src/scripts/revalidation/s20plus_lean.py) |

Keep target identities, commands, profiles, transports, artifacts, grants, recovery and evidence separate.
For new FYG8 and IYC2 device work the selected lean contract and runner alone govern device actions,
precedence, review and reporting. They replace older profiles and details. The lean summaries below
defer to that contract. Repository, evidence and host development rules still apply.

## A90 only

Read [revision 174](docs/operations/A90_LEGACY_RULES.md) as part of this root, then the A90 contract
and GOAL_A90.md. For A90, revision 174 controls in full, including all delegations, restrictions,
review exemptions and the exact 256-byte misc BCB hook. No lean rule applies.
The moved rules and [details](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md) retain the same highest common-contract precedence.
Read applicable terms in full. Verify both hashes on first read for device work and after changes.
Missing, unread or mismatched inputs block that action. Update root pins with reviewed changes.
Legacy rules SHA-256 is `a3d7a2ac799e66ce63723137141b6517df27b5e3e6088a6601293576b48f3b62`.
The incorporated details have SHA-256:
`be4b93ee7cd528efab3e529283b1c71d2f223b6b1f39edbad547eafbd6396aad`.

## Lean sessions and storage (FYG8 and IYC2 only)

Follow Session, Damage prevention and Each run in full. Only the operator issues, changes or renews grants.
Check handset, scope, time, attendance and AP limits. Reuse only current in-scope grants. Never reuse pre-lean grants.
In mixed mode only the operator's word for this run permits `present=True`. Never infer presence.
Apply all away exclusions, `hands_off`, image, return and stop rules. Only the operator can clear an away stop.
On expiry, revocation or loss of required attendance stop new experiments and finish reserved recovery.

- The runner transfers only a single-member BOOT AP. Its grant covers no payload or raw write to
  recovery, vendor_boot, DTBO, vbmeta, vbmeta_system, BL, CP, CSC, super, userdata, persist, EFS,
  sec_efs, RPMB, keymaster, modem, bootloader or any other partition.
- Only on S22+ FYG8 may the operator add `storage` to a session grant for guest writes to
  regular files through ext4 on verified LU0 entry 41 `native_data`. The kernel may replay
  its internal journal at writable mount under the S22+ contract's reviewed gate, ceilings
  and proof requirements for attended and away use. No other guest writes.
- On S20+ IYC2 any other partition or UFS write still needs separate explicit operator approval
  outside the runner. All guest writes remain attended only, within the approved operation,
  time and write limits. Neither phone's file consent permits direct block writes, repairs, cleanup
  or retries. Restoring BOOT never rolls back files.
- Repartitioning (GPT or PIT) requires its own explicit operator decision outside the runner and a
  separately reviewed plan for the exact changes and recovery. Neither a BOOT grant nor file approval
  authorizes partition-table changes or formatting. No such change is granted here. Old exceptions stay closed.
- No approval permits non-BOOT flashing, arbitrary raw writes, raw
  host `dd`, fastboot, qdl/Sahara/Firehose, RAM dumps, EUD/UART writes, fuse/QFPROM actions or unreviewed
  panic/RDX. Never compromise the bootloader, Download, physical recovery or hardware protections,
  make irreversible hardware changes, exceed stock limits or override charging or thermal safeguards.

Before departure verify the exact operator-owned phone, firmware, health, route, both APs, readable
hash-verified original BOOT and demonstrated usable recovery. Never flash a new experiment over an
unhealthy or unverified phone. Recover first, verify health and end that experiment.
Hold the lock through final health. Record intent before each control or transfer. Follow the target's
diagnostic and return rules, including observation-only closure. Verify fresh Android health and original
BOOT before another run. Isolate power on known danger. Report unresolved recovery and stop.

## Stop and Escalate

Before applying or reverting this root, check pending owners for all three phones. Defer if any
recovery could lose a required file, hash, path or permission, or if compatibility is uncertain.
Keep each original owner, bound inputs, guards, stops, journal and terms through verified healthy closure.
Never repin prior records. Block new experiments on that phone until closure.
Halt new effects for ambiguous identity, changed artifacts, unexpected archive members, forbidden partition
signals, inconsistent journals, lost physical recovery, missing rollback or uncertain authority, effect,
health or recovery. Make hardware safe first. Allow only H0, authorized observation and preauthorized recovery
from durable state. Never replay an uncertain write, transfer, reboot or control. A later read cannot
prove the earlier action. Never repeat a proven transition after a parser or reporting failure.
Consumed actions stay consumed. After healthy closure a failed test may guide a new authorized run.

## Default Research Autonomy

`STATE -> SELECT -> DESIGN -> IMPLEMENT -> STATIC VALIDATE -> DEVICE -> REPORT -> COMMIT`
State the smallest test and success criterion. Use existing evidence and low-cost host checks first.
Do not add a device step when host-only work can answer the question. Never split actions to evade rules.
Proceed within scope. Reuse approved observations and valid authority. Respect narrower operator limits.
Ask only for new risks or missing authority, information or human action. Explain the applicable rule.
Only the operator edits or commits live contracts. Agents may propose patches. Get separate operator
consent for purchases, pushes and public exposure. Never treat a proposal as permission.

## Review Rules

For lean runs follow only the selected Session review rules. Independently review covered changes,
including partition write code, once before use. Image swaps and fixes need no contract amendment.
Independently review normative common changes, authority, exceptions, pins, bound references or literals
and gates under their applicable review rules. Changing any permanent device, repository or evidence boundary requires a separate policy
change and independent safety review. Prove that refactors preserve these boundaries.
For temporary gates name the hazard, scope, retirement evidence and expiry or review trigger.
Never silently extend one. Designate permanent gates explicitly and review as boundaries.
An independent `PASS_GO` qualifies a capability, not a run. Reuse it across candidates,
campaigns, manifests, qualifications, and ordinals while its named execution-critical hashes
are unchanged and no new hazard or incident occurs. Fresh qualification and any runner binding still apply.

## Development and Commit Discipline

- Keep private inputs and run evidence on this host under `workspace/private/`. Never commit or publish
  firmware, boot images, ramdisks, compiled payloads, raw device logs, secrets, credentials, personal data,
  serials, PARTUUIDs, MAC/BSSID/IP values, KASLR slides, tunnel URLs or other private identifiers.
- Inspect `git status --short`. Scope changes to the task. Use `workspace/public/src/`, `workspace/private/`
  and `docs/`. Keep goals current. Review history for archival above 800 lines. Never exceed 900.
- Check actual inputs and consumers. Consult history when cause or origin is unclear, not before every unchanged read.
  Prefer small changes, existing tools and one source for repeated rules. Do not recreate legacy root trees.
  Justify new services and protect transport and recovery. Keep optional diagnosis separate from proof.
- Repair H0 failures without a new approval or a fixed failure-count stop. Stop on no progress,
  budget exhaustion or scope change. Never edit consumed records. Fix bugs without relaxing a safety assertion to obtain PASS.
- Run `py_compile` and focused tests for Python. Cross-compile C with the lab toolchain and check with `file`.
  Test real producers, consumers and failures with fixed fixtures and available recorded observations.
  Bind snapshots to historical inputs. Never tie tests to growing counts or today's activation.
- Reuse unchanged checks and builds. Expand for changes, failures or new evidence. For checker changes
  recheck retained artifacts and complete raw evidence. Distinguish checker and artifact sources.
  Rerun only affected or missing cases. A label alone proves nothing. Remove unrelated bindings only by reviewed changes.
- Separate preparation, activation, consumption, recovery and close. Outputs must not invalidate their
  stage. Never repeat pre-consumption absence checks during recovery. Verify target, artifact, authority
  and no replay at the effect. Check document content, links and diffs. Record validation in the change description.
- Stop when the task and checks pass. Redact diffs and public results, stage named paths only (never `git add -A` or `git add .`)
  and run `git diff --check` before committing validated work.

The retired Interim Fast-Loop trial contract is preserved byte-for-byte at `docs/archive/policy/AGENTS_INTERIM_FAST_LOOP_RETIRED_2026-08-03.md`; it is historical evidence only and grants no current authority.
Historical or draft policies under `docs/archive/` or elsewhere are evidence only, even if their text says `ACTIVE`.
