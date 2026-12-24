# Experiment workflow

Start with the [registry](../../AGENTS.md#binding-target-registry).
Select one handset. [Current experiments](CURRENT.md) links the lean
runners, evidence and decisions for the two active projects.

| Target | Read first | Use for new work |
| --- | --- | --- |
| S22+ FYG8 | [Goal](../../GOAL.md) | [S22+ lean contract](S22PLUS_LEAN_CONTRACT.md) |
| S20+ IYC2 | [Goal](../../GOAL_S20PLUS.md) | [S20+ lean contract](S20PLUS_LEAN_CONTRACT.md) |
| A90 | [A90 contract](targets/A90_TARGET_CONTRACT.md) then [goal](../../GOAL_A90.md) | Follow its own validation and recovery rules. |

## Start from the question

1. Identify the observation that would answer it. Read existing evidence
   and check for pending recovery. A silent worker or lost connection
   leaves the outcome unknown. Keep the original owner.
2. Compare one change against a known result. Test the actual reader and
   failure case on the host first. Reuse unchanged checks. Keep an independent
   diagnostic path when the feature under test can take its observer down.
3. Check scope, grant, attendance and return conditions under the selected
   contract. A review, goal or suggested command grants no device authority.
   Keep outbound data consent separate. Keep raw evidence private.
4. Follow the selected runner from preflight through final health. On a
   timeout preserve the record and resolve recovery first. Never repeat
   an uncertain command, transfer or write.
5. Report what ran, what was measured, what remains unknown and how the
   original system returned. Add one next question to the target log.

## Historical references

The [V1 session](S22PLUS_AUTONOMOUS_CYCLE_V1.md), the
`experiment_workflow.py` V1 planning helper, [V2 platform](S22PLUS_PLATFORM_V2.md)
and [Process v2](DEVICE_ACTION_PROCESS_V2.md) describe earlier work for
these two phones. Consult them to interpret old records. Prior recovery
keeps its original terms. A90 retains its own process.
