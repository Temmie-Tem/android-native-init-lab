# S22+ FYG8 · Debian home server

Start with [current experiments](docs/operations/CURRENT.md) and the
[S22+ lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md).
This goal records progress. It is never device authority.

## Target

A Debian home server on this phone that runs from a charger and home Wi-Fi
without the PC, keeps its data on `native_data` and comes back by itself
after a fault. Wired LAN later. Stability before speed.

## Evidence through 25 December 2026

The [lean log](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) records a
six-hour Debian server from RAM without a Wi-Fi drop (28), two Debian
copies installed on `native_data` (29), Linux 7.3.11 equal to 7.2.11 for
30 minutes (30) and the first Debian start from those copies with a working
`apt update` (31). Our own 65 °C limit ended run 31 during an installation.
Run 32 repeated the six hours on 7.3.11. The phone restarted itself and came
back from a watchdog stall (33, 34). server7 ran as a separate Debian from
`native_data` with `apt` and closed its disk cleanly (35). After a restart its files were still
there (38).

## Way to the target

| Step | Proof that closes it | State |
| --- | --- | --- |
| 1. Heat | Eight busy cores and `apt` are held by frequency steps, reviewed | Policy built and reviewed. Run 35 carried it at normal load and stayed below 65 °C. No eight-core load on the phone yet |
| 2. Disk session kept | Packages and home files survive the next start | **Shown.** Files and packages of run 35 were there after a restart (38) |
| 3. A real system on disk | systemd, own network access and `apt` without the PC, no 2 GiB ceiling | **Shown** for 30 minutes (38). The PC still admits the storage and renews the write permit every 45 s |
| 4. Unattended writes | Contract terms adopted by the operator, dirty stop recovered without the PC | Revision 176 adopted, one clean close shown (35). Open: [recovery from an interrupted write](docs/reports/S22PLUS_SERVER7_CUT_H0_2026-12-25.md) without the PC |
| 5. Return without the PC | A hang, panic and power loss each end in a running server or a safe stop | Self restart and watchdog reset shown (33, 34). With the longer deadline Wi-Fi and login came back after a self restart (36). Open: remember the run across a restart, [kept on disk](docs/reports/S22PLUS_SOLO1_H0_2026-12-25.md) |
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
