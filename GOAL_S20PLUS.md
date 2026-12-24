# S20+ IYC2 · mainline Linux and read-only storage

Start with [current experiments](docs/operations/CURRENT.md) and the
[S20+ lean contract](docs/operations/S20PLUS_LEAN_CONTRACT.md).
This file grants no device authority.

## Evidence through 24 December 2026

The [lean log](docs/reports/S20PLUS_LEAN_RUNS_2026-12-23.md) records
Debian with systemd and Wi-Fi (16), an hour with the panel off on base
v1.2 (33), a cold UFS start (37) and four read-only disks (38).
Run 40 booted Linux 7.3.11 and closed healthy. Host heartbeat and
network lifetime faults cut the planned half hour to 15.9 minutes.

Run 41 started cold, checked the GPT and data hash, then reached gear 3.
A 1 GiB read measured 276.5 MiB/s at depth one and 707.6 MiB/s at four.
The log ends before final health.

## Next

Reconcile run 41 with its owner first. The next useful comparison is a
full half hour on 7.3.11 with the corrected client. Sustained UFS reads,
error recovery and idle power remain open. No storage write is planned.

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
