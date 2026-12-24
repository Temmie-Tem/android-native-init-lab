# S22+ FYG8 · Debian home server

Start with [current experiments](docs/operations/CURRENT.md) and the
[S22+ lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md).
This goal records progress. It is never device authority.

## Target

A Debian home server on this phone that runs from a charger and home Wi-Fi
without the PC, keeps its data on `native_data` and comes back by itself
after a fault. Wired LAN later. Stability before speed.

## Evidence through 24 December 2026

The [lean log](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) records a
six-hour Debian server from RAM without a Wi-Fi drop (28), two Debian
copies installed on `native_data` (29), Linux 7.3.11 equal to 7.2.11 for
30 minutes (30) and the first Debian start from those copies with a working
`apt update` (31). Our own 65 °C limit ended run 31 during an installation.

## Way to the target

| Step | Proof that closes it | State |
| --- | --- | --- |
| 1. Heat | Eight busy cores and `apt` are held by frequency steps, reviewed | Policy built and reviewed for the short images, no phone run yet |
| 2. Disk session kept | Packages and home files survive the next start | Built in server7, in repair after review |
| 3. A real system on disk | systemd, own network access and `apt` without the PC, no 2 GiB ceiling | server7 passed in the VM, the same arrangement passed on the S20+ from RAM (its runs 50 to 52) |
| 4. Unattended writes | Contract terms adopted by the operator, dirty stop recovered without the PC | Revision 176 adopted. Needs a reviewed image, one clean close and one interrupted-write recovery on this phone |
| 5. Return without the PC | A hang, panic and power loss each end in a running server or a safe stop | VM prototype passed, resident installation held. Two attended [restart trials](docs/reports/S22PLUS_RESTART_TRIALS_H0_2026-12-24.md) are ready |
| 6. Detached stay | 24 hours, then a week, on a charger with no USB host | Not started |

Steps 3 to 5 need decisions by the operator. This table gives no authority.

## Historical links

<a id="autonomous-frontier"></a>
<a id="current-route-to-a-usable-server-december-6"></a>
<a id="service-persistence-trials"></a>
<a id="L520-L541"></a>

See the [earlier queue](docs/archive/goals/GOAL_2026-12-24.md#autonomous-frontier),
[December 6 route](docs/archive/goals/GOAL_2026-12-24.md#current-route-to-a-usable-server-december-6),
[persistence trials](docs/archive/goals/GOAL_2026-12-24.md#service-persistence-trials)
and [lines 520–541](docs/archive/goals/GOAL_2026-12-24.md#L520-L541).
Read relative paths in that snapshot from the repository root.
