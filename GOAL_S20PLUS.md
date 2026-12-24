# S20+ IYC2 · mainline Linux and read-only storage

Start with [current experiments](docs/operations/CURRENT.md) and the
[S20+ lean contract](docs/operations/S20PLUS_LEAN_CONTRACT.md).
This file grants no device authority.

## Evidence through 24 December 2026

The logs of [runs 1 to 44](docs/reports/S20PLUS_LEAN_RUNS_2026-12-23.md) and
[from 45 on](docs/reports/S20PLUS_LEAN_RUNS_2026-12-24.md) record an hour with
the panel off (33), 804 MiB/s of storage reads for a minute with recovery
after a forced stop (43), a census of the data area (44) and a 30-minute
Debian server with an operator login (45). High-resolution timers (47) and
idle ticks (48) removed the 4 ms delays and 89 % of the timer wake-ups. The
idle input stayed near 240 mA.

## Next

Three open points stand before a server that runs alone: proof of a dark
panel without a person, a watchdog that covers a hang, and a place for Linux
storage. No storage write is planned without its own approval.

## Historical markers

These headings preserve old references and parser inputs. See the
[previous goal](docs/archive/goals/GOAL_S20PLUS_2026-12-24.md) for the
original context. Resolve its paths from the repository root.

The [N3-U0 host build](docs/reports/S20PLUS_G986N_N3U0_ACM_HOST_BUILD_H0_2026-08-16.md)
used the ACM `port_num`. At that point the status was `REVIEW_PENDING`
with no connected observer. This preserves the historical build reference.

## Current P0 PID1 Odin F1 state

Status: `P0_PID1_ODIN_F1_REVIEW_PENDING_NOT_ACTIVE`

P0 is dormant. Both attempts are consumed.

## Current P1 PID1 exec-handoff witness state

Status: `NO_PROOF_P1_PID1_WITNESS_RETURNED_RESIDENT_HEALTHY`

P1 is consumed and closed. Neither marker selects a process.
