# S22+ persistent approved terminal transport V1

Status: **H0 capability; startup requires its matching independent PASS_GO;
no device authority**. This is a host transport for the selected
S22+ contract and its existing exact approved tasks; A90 and S20+ are excluded.

## Stable connection and fresh task code

The ordinary-terminal worker remains unprivileged uid/euid 1000, NoNewPrivs=0,
with the same mode-0700 runtime directory, mode-0600 same-UID Unix socket and
exclusive worker lock. No service, setuid helper, polkit/sandbox change, TCP
listener, live module reload or restart API is added. The nine fixed MCP tool
names expose only bounded status/logs, exact start, normal return, stopped-owner
recovery, raw-proved health continuation and the named mainline preapproval D0. One separate tool accepts a single
prepared autonomous SESSION request as specified below.
The worker has no device descriptor.

The stable transport imports only Python's standard library. Each request
starts one fixed repository backend with a fixed Python executable, a fresh
process session, closed inherited descriptors and one bounded JSON stdin frame.
It never accepts an executable, shell command, arbitrary operation or approval
text from the caller. It reads one bounded response frame, not process EOF.
Timeout, disconnect or a missing reply means uncertainty and never cancels,
kills or retries an entry. A background waiter only reaps the backend process;
process exit is not device health or closure.

Before starting the backend, the worker verifies every source in the selected
independent review, including imported helpers. A fixed declarative selector
names only an immutable versioned review receipt under the repository binding
directory. It cannot change the backend executable or repository root. The
review must be PASS_GO, have no findings, include the fixed backend, transport
and this policy, and bind their current bytes. Its stable worker-source subset
is exactly the transport and this invariant policy. Each request requires that
subset to equal the worker's originally loaded subset. Backend and task-source
changes with a new independent review therefore need no worker restart.
Transport or API changes themselves may require a later normal startup; this
is not a promise that arbitrary changes to running code require no restart.

The fresh child rechecks the exact selected immutable review and current
selector before task admission. A selection/source update race fails closed.
It then uses the existing approved-task bundle and original execution owner.
Every dispatch intent pins that immutable backend review. Historical review
files and consumed intents are never overwritten when the selector advances.
Review capability is not operator approval or a new research budget.

Each launch uses a newly created empty private Python cache prefix and disables
bytecode writes before repository imports. Disabling writes alone would still
read an older timestamp-cached module. Fixed interpreter options establish the
fresh namespace for the backend, and inherited Python environment settings
carry it into the original entry's Python descendants. Shared caches are never
deleted. The reaper removes only its own empty directory after the backend
finishes; disconnect may leave an empty private directory, never replay rights.

## Admission and result ownership

Fresh backend processes share one fixed private admission flock, also guarded
against concurrent threads. It covers current checks, durable dispatch intent
and process spawn, and is released before waiting for completion. This retains
the original cross-task exclusion formerly provided by the resident's thread
lock. The original target-session lease and F1 owner remain independent and
continue to govern device effects. Lock contention rejects before admission;
it neither renews a budget nor makes a failed request retryable after intent.

The backend keeps the existing one-shot dispatch, normal automatic-boot return
and raw-proved post-A health semantics. The attended start tool requires the saved actual human
approval and unchanged reviewed task/entry. Normal continuation requires the
existing automatic-boot or mainline ready record and original live window. The separate
`recover_approved_task` requires the same stopped, consumed owner and original
effect recovery basis. It invokes only that owner's fixed `recover` command
after physical Download, using its original exact A and unchanged approval,
grant and source binding. An existing A intent requires raw completion; an
uncertain A never dispatches another transfer. It cannot follow a consumed
health continuation or bypass an unresolved launcher. Health continuation
accepts only one raw-proved `install-android` or `recover-android` and uses
the original existing-A health branch. Each ingress has one durable intent.
No arbitrary recovery, new
grant, native control replay or uncertain transfer replay is exposed.

The mainline task uses the independently reviewed fixed common entry
`s22plus_mainline_terminal_v1.py`, with only the `start` verb and its exact
prepared task path. It reuses the original mainline grant opener and Session.
Its declaration joins the task, proposal, capability and preceding healthy
Android closure; current task validation and global exclusion remain required.
The attended tool also requires the saved actual returned finite approval and explicit
attendance. A mainline interrupted owner with durable effects may use the
original-A recovery tool after the original launcher has settled even when
the host cut prevented a `stopped` row. This never repeats a candidate or an
uncertain A. Other profiles retain their existing stopped-row requirement.

## One prepared autonomous candidate

Only `run_autonomous_candidate` requests this path. The operator's existing finite
[session grant](S22PLUS_AUTONOMOUS_CYCLE_V1.md), the exact driver lease and
the [target contract](targets/S22PLUS_FYG8_TARGET_CONTRACT.md) remain binding.
Prepare one reviewed and qualified SESSION candidate with the ordinary cycle
workflow through `run --prepare-only`. Supply its exact preparation directory,
task and active grant SHA-256 digests, driver, session and lease generation.
The caller cannot supply an approval line, image path, command or recovery
action. This API cannot record or renew permission or acquire the lease.

A private durable intent names the exact prepared owner before one non-daemon
result owner starts. Acceptance means the request was recorded. Follow
`task_status` for the request, readiness and dispatch separately. The ordinary
cycle revalidates eligibility, qualification and recorded review, performs
the same D0 and preflight checks, and owns one run and its normal close.
Only the original healthy closure plus a cleared effect proves return. Release
the driver lease through the usual cycle workflow after closure. No loop,
fallback transfer, physical recovery, cancel or resend is available here.
An uncertain request remains consumed. If the outer process dies before its
result is published, only its settled, exact healthy original-owner closure
can unblock a different prepared owner. The three legacy continuation RPCs
accept only attended tasks. Physical recovery for an automatic owner
requires the attended original-owner cycle route. Preserve its records and use the
existing original-owner procedure if stopped. A new candidate requires its
own preparation and request. The other eight tools retain their existing scope.

## Fixed mainline readiness

`check_task_readiness` selects only the adopted
[mainline preapproval D0](S22PLUS_MAINLINE_RAM_V1.md), under the current
human-authorized foreground S22+ research task. It invokes only that named
`ready` CLI on the exact prepared task. It creates no approval or grant and
cannot dispatch a device control or partition transfer. It requires no F1
owner and no prior F1 dispatch, grant or operation for that task. Status/log
tools remain reads of existing state and never initiate readiness.

The backend records a fresh readiness dispatch intent and process identity,
then returns promptly while its result owner waits for the fixed child. A
running or uncertain attempt is reported without another spawn. Only a
settled attempt permits a later fixed read-only reobservation; a current
raw-validated readiness is reused. Failed and partial evidence remains.
Readiness uses the original target-session lease and cannot release another
owner. Client disconnect does not cancel or repeat it. `task_status` exposes
its existing process state and `task_log` has one fixed `readiness` stream.
Process exit alone is not successful Android health; the grant opener still
requires the original raw-derived same-host freshness checks.

This readiness dispatch interlock addresses concurrent/uncertain host readers,
applies only to the current prepared task, and is retired by a bound process
exit result or the original owner's proved healthy task closure after the
readiness process is no longer running. Uncertain spawn requires evidence-led
H0 reconciliation. It
grants no standing device authority and is reviewed again when the API or
readiness owner changes.

After dispatch the backend flushes exactly one bounded response and closes its
RPC stdout. A non-daemon result waiter remains until the original entry exits
and publishes its bound result. The child entry and backend result owner
survive client/resident disconnect; neither holds the admission or worker lock
while waiting. A broken response pipe does not abandon the result waiter.
A missing result or uncertain dispatch retains the existing no-replay stop;
only the original task's proved healthy closure resolves it.

These lifetime and admission rules address duplicate dispatch, stale imported
code and lost result ownership. They apply to this transport until the original
owner closes each task, and require independent review when transport, admission,
review selection, transfer or recovery semantics change. They add no device
permission ceremony. Attendance and required physical Download actions remain
those of the original task contract.

## Deployment

The existing `s22plus_approved_terminal_v1.py` worker and its review remain
byte-identical and usable during H0 development. Do not request another restart
merely to qualify this successor. At a later normal startup, select:

```sh
python3 /home/temmie/dev/android-native-init-lab/workspace/public/src/scripts/host_tools/s22plus_approved_terminal_persistent_v1.py serve
```

Its MCP registration uses the same script with `mcp`. A fresh MCP connection
loads the nine-tool schema. The additive autonomous API requires one normal
worker startup and MCP reconnection: the previously loaded allowlist cannot
accept a new tool through a backend-only review update. This change does not
restart the resident or change process privileges. Future candidate changes and reviewed backend
updates use that connection without another worker restart. Verify the exact
selected backend review and `fresh_backend_per_request` through status before
future authorized use. Existing P456 and P458 are closed and must never be
dispatched or continued again. Historical six-tool reviews retain their bytes.
