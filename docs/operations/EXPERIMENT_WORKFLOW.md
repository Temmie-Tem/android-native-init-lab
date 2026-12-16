# Experiment workflow for operators and agents

Use this guide for planning, triage, and handoff. The [root contract](../../AGENTS.md), [incorporated details](DEVICE_ACTION_CONTRACT_DETAILS.md), selected target contract and live runner govern effects. A plan, chat reply, helper output, review or goal does not create a grant. If the request is only for analysis, stay with analysis. A hold, scope change or unresolved effect takes priority over a queued experiment.

## Start from the question

1. Select **one** target in the [registry](../../AGENTS.md#binding-target-registry). Read its goal, the current operator request and the applicable contract. State the observed result that would answer the question. If a prior task is held, retain its artifacts and ownership. Keep other targets in separate work contexts.
2. Reconcile existing work before proposing anything new. Use the selected owner's status and durable records. A live worker gets observation only. Investigate missing or conflicting records with the original owner. A client timeout, lost USB, stale lease or missing reply cannot establish that nothing happened.
3. Check the cheapest decisive fact first. Compare the desired operation, duration, measurement, evidence capacity, recovery path and approved scope with their actual consumers. Check which reviews and grants bind the proposed paths. If a required capability is missing, identify that specific gap. Continue only independent work that can change the decision. Freeze unrelated builds and speculative repeats.
4. Select the smallest discriminating comparison under the current goal. Write the hypothesis, one changed variable, expected signal, stopping condition and next branch in the existing topic note or report. Skip a separate form. For replication, specify what uncertainty another sample can reduce. A renamed build or new credentials alone do not establish a new experiment.
5. Follow the selected runner's required ordering, review, qualification and approval. On return, reconcile the original state, interpret the observation separately, and leave exactly one next action with the evidence that would change it.

An agent handles routine implementation details, validation selection, evidence retrieval from permitted sources, and in-scope progression without asking the operator to choose each step. If the operator changes the objective, keep the unfinished result explicit. The agent must never close an unmet goal just to make room in the UI.

## Who decides

| Situation | Agent action | Operator involvement |
|---|---|---|
| Host-only code, documentation, test selection or required internal review | Work inside scope. Use an independent reviewer where the contract requires it. Explain material assumptions. | Ask only when an unresolved choice materially changes the outcome, scope or risk. |
| External model or service | Check provider, purpose, candidate family, permitted file classes, exclusions, validity and any withdrawal. Stage only permitted data. Account for usage privately. | If consent is missing, combine the predictable variants and retries in one bounded question. New provider, purpose, files or scope requires a new decision. Silence never counts. |
| Repeated approved work | Reuse the **decision within its actual scope**. Recheck all current machine inputs and perform each required review for the exact candidate. | Avoid asking again for unchanged consent. Review reuse, export consent, a device grant and presence are separate facts. |
| Attended action | Finish feasible host checks first. Surface the exact target, effects, time, rollback, recovery cue and the runner's current request together. Bind the answer to that request. | The operator confirms actual attendance and supplies the exact input required by that lane. Never infer presence from a previous trial or from “continue”. |
| Finite autonomous session | Check the target, candidate, grant scope, expiry, remaining allowance, ownership and stop state through the adopted runner. Keep any operator-only terminal step with the operator. | Only the operator grants or renews scope or enlarges a limit. Never ask to paste a grant back merely as proof when status can be checked directly. |
| Observation or failure | Use raw records for what they measure. Ask immediately for a physical cue when it changes safe recovery. Keep unobserved facts unknown. | Only a witness can report screen state, direct manipulation or other unlogged facts. Do not ask for a routine visual confirmation when it cannot change the decision. |
| Return interrupted | Keep the existing recovery owner and evidence. Do not initiate a second candidate, send again or infer success. | Use the exact recovery clause for attendance, physical intervention and resumption. An urgent recovery request must not wait for a retrospective or a report. |

A good prompt names the missing decision, its source, the effect and exclusions, and what can proceed without it. Ask once for a coherent scope. Separate unrelated decisions. A family-wide export decision never bundles an attended transfer or authorizes sending keys, personal data or unapproved logs. Do not include private approval text in public reports.

## Target routing

| Target | State and governing clauses | Common mistake to avoid |
|---|---|---|
| S22+ FYG8 | [Goal queue](../../GOAL.md#autonomous-frontier), [target](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#autonomous-s22-research-session-v1), [session runbook](S22PLUS_AUTONOMOUS_CYCLE_V1.md), [remote path](S22PLUS_APPROVED_TERMINAL_PERSISTENT_V1.md#one-prepared-autonomous-candidate) | An eligible class can still have an incompatible component tuple. Separate pre-preparation, remote acceptance, dispatch, and verified close. |
| A90 | [Goal](../../GOAL_A90.md), [validation](targets/A90_TARGET_CONTRACT.md#a90-validation-discipline), [resident D1](targets/A90_TARGET_CONTRACT.md#a90-d1-resident-session), [F1](targets/A90_TARGET_CONTRACT.md#a90-f1-resident-install) | Re-derive the working tree and split instrument failure from device evidence. An exact resident D1 exception cannot authorize an installation. |
| S20+ G986N | [Goal](../../GOAL_S20PLUS.md), [target](targets/S20PLUS_G986N_TARGET_CONTRACT.md), [fixed D0](targets/S20PLUS_G986N_TARGET_CONTRACT.md#foreground-research-authorization-for-fixed-d0), [attended root health](targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-attended-root-health-d0) | Confirm the exact lane. Even some reads require attendance. A terminal-only historical owner provides evidence and cannot become a fresh trial. |

For new S22+ VM research use [V2](S22PLUS_PLATFORM_V2.md). Its independent studies cannot submit or resume a device job. The V1 commands below remain available for existing records and owner reconciliation. Keep prior effects with their original owner.

For S22+ experiments, the [platform design](S22PLUS_EXPERIMENT_PLATFORM_DESIGN.md) maps historical examples and future topics to the smallest change needed. It is advisory and has no live execution role.

## Validate the change that matters

| Change | First useful check | Reuse boundary |
|---|---|---|
| Wording or handoff | Look up direct bindings before editing. Verify links, current claims and the scoped diff. | Edits to bound text can invalidate a worker or a grant. Respect the [review rules](../../AGENTS.md#review-rules) even for documentation. |
| Decoder or explanation | Replay an original raw positive and a contradictory or truncated case against the new reader. | Keep producer and reader provenance separate. Never upgrade an old terminal record by editing it. |
| Candidate under existing behavior | Compare exact target, build inputs, toolchain, member bytes, runtime consumer and evidence shape. Check output location and dependencies inside the **intended** isolated environment before a long VM. | Reuse unchanged host evidence only where permitted. A new candidate still needs its own applicable automated review and qualification. |
| Changed effect, control, observer or recovery | Identify affected call sites and limits together. Test ordinary and failure branches for that change. | Scope independent review to the changed closure and interactions. Revisit confirmed blockers. Unrelated history and nonblocking notes do not restart the review ladder. |

**Independent observation path (operator rule, 2026-12-17).** Every handset
experiment design includes a second communication path that stays independent
of the path under test. It carries diagnostics, not only liveness. By default
this is a lightweight USB NCM observer that pulls a device-side RAM record of
the subsystem under test at failure. When USB is the subject, use the station
path instead. Record every observer access time. On S22+, USB HS and PCIe0
(WLAN) share `vreg_l5b_0p88`. Keep observer traffic sparse so it cannot cause
the result. Liveness ACKs alone are not enough: the December 14–16 Wi-Fi stalls
kept USB acknowledgements running while no Wi-Fi state was captured, which
left the cause at moderate confidence.

A failed output-directory check is a host setup problem. Correct the exact destination or working environment without making a protected input tree writable. Keep prior evidence. Run the prescribed qualification steps in their original order. No helper output replaces a VM, an isolated parser, a seal, effect-time identity, or fresh health when required.

## Read-only shortcuts

From the repository root, use only the command applicable to the selected target. These are optional host aids. The S22+ command reads the existing cycle status. A90 and S20+ return document routing only. No candidate scripts, provider, device or worker commands are invoked.

```bash
tool=workspace/public/src/scripts/analysis/experiment_workflow.py
python3 "$tool" --target s22plus --change candidate --sustain-seconds 43210
python3 "$tool" --target s22plus --endurance
python3 "$tool" --target s22plus --campaign research-01-interrupted
python3 "$tool" --target s22plus --history
python3 "$tool" --target s22plus --impact GOAL.md AGENTS.md docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md
```

Use `--campaign NAME` only for a [local host analysis](../reports/S22PLUS_PLATFORM_2026-12-16.md) that already exists. The name above identifies the December 16 interruption test on the original host. This query reads recorded progress. The separate campaign tool verifies original evidence and supports finite analysis, stop and resume. Its optional VM builder never starts a guest.

For an existing S22+ sustained candidate add `--board` with its direct private `build/board` directory. The helper compares local initramfs members using the existing sustained profile. It does not validate the flashed package, allow an unknown module, decide consumption or establish authority. For the other targets use `--target a90` or `--target s20plus` with a change type. Missing private evidence limits local checks. Never copy it from a different target.

For the [S22+ endurance study](../reports/S22PLUS_ENDURANCE_WORKFLOW_2026-12-15.md), `--endurance` compares local package hashes, lists V1 differences separately and selects one next check from recorded VM states. Reconcile interrupted or conflicting records first. A recorded VM result needs raw replay before reuse. The separate H0 supervisor has explicit commands for checks, rehearsals and one isolated guest. None of these commands can launch a handset. The device queue stays subject to the operator direction in the goal.

The status view cannot see an operator hold or establish worker liveness, consumption or closure identity. The existing status source selects a recent closure by modification time across task directories. A matching directory name and a null `session_issue` are only hints. Always follow the selected owner and the current operator request. The history view counts events and qualification attempts. Verifying a return, attributing an error or proving a scientific outcome requires its separate private records.

The impact view lists direct references in the current S22+ session review, selected terminal review and runbook grant. An empty list makes no statement about other bindings. An unreadable record or mismatch calls for inspection. Exit zero means only that the summary ran. Keep output private and out of all approval, registry, evidence and activation inputs.

## End one loop before starting another

- **Owner active or effect uncertain** — observe that owner and preserve its route. No second dispatch, replacement worker, renewed grant or credential rotation as a retry.
- **Healthy return with missing proof** — identify the earliest absent signal. First look for retained evidence or a host-side correction. A new trial needs a distinct question or justified replication and a fresh eligible candidate. Count the same failure by stage, mechanism and unchanged hypothesis when applying the selected runbook's retry rule.
- **Healthy return with evidence** — compare with the preselected criterion. Record limitations and the next unmet item. A healthy return by itself says nothing about performance, screen state or recovery after a fault.
- **Held or out of scope** — preserve the exact stop reason and the smallest action that can unblock it. Surface only the part that requires the operator. New work remains within the user's current request.

Use the existing goal, private journal, report and scoped commit. The handoff should say what was requested, what actually happened, which effects were consumed or remain uncertain, the health and scientific outcomes, what is held, and the next decision. Link to the owning records instead of pasting histories. Follow the repository's [contribution guidance](../../CONTRIBUTING.md) and continuous [public boundary checks](../../.github/workflows/boundary.yml). The CI badge covers public identifiers. It cannot establish experiment success.
