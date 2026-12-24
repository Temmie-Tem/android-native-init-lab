# S22+ FYG8 · Debian home server

Start with [current experiments](docs/operations/CURRENT.md) and the
[S22+ lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md).
This goal records progress. It is never device authority.

## Evidence through 24 December 2026

The [lean log](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) records
Debian with systemd, USB and Wi-Fi (7), a Wi-Fi stall tied to packet ID
zero (19–21), and automatic memory speed scaling under load (22).
Run 23 found the Debian tree on a read-only mount of `native_data`.

Run 24 stopped before a writable mount. Its approval was consumed.
Run 25 created and synced one approved 64-byte file. Run 26 missed the
check during startup. Run 27 read the same file after Android with zero
writes or flushes and closed healthy. That completes diskroot S2.

## Next

Prepare S3, the Debian installation. Define the exact write scope and
verification before requesting its own approval. The file check alone
does not establish an installed, bootable or durable server.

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
