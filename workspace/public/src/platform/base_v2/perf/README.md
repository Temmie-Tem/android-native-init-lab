# SM-S906N FYG8 performance experiments

These files are offline inputs for [the throughput study](../../../../../../docs/reports/S22PLUS_SERVER_THROUGHPUT_H0_2026-12-23.md).
They do not change a running service or a packaged image.

## Build and reuse

From the worktree root run `workspace/public/src/platform/base_v2/perf/check.sh`.
It reads the retained ACM sources, resident config and DTB, saved stock FDT and host build dependencies via the sibling paths in the script.
It needs the host cross compiler, dtc, fdtoverlay and TCP loopback.
It uses a fresh private scratch directory and four build jobs at most.
The source view there contains symlinks to retained inputs. Treat it as read-only.
The last test optionally runs the small memory case under bounded ARM64 user emulation.
No test starts a VM or contacts an interface outside loopback.

Keep the three comparisons separate. The object check compiles both changes together to save space.

1. For the baseline, install the static ARM64 `bench` at `usr/bin/bench` with mode 0755 in a **fresh** private trixie staging tree before [subtree](../resident_ram/root.py) packs it. Keep `bench-host` on the PC.
2. For memory, merge [bwmon.config](bwmon.config) with the storage-disabled config. Use the checked `g0q-bwmon.dtb` in place of the board DTB in a fresh build. [build_dt.py](build_dt.py) renders [the overlay](g0q-bwmon.dtso) from the two pinned FDTs. [bwmon-binding.patch](bwmon-binding.patch) describes the two compatibles for the 7.2.11 schema. No driver edit is needed. This experiment keeps the original NCM code.
3. For USB, apply [ncm-flush.patch](ncm-flush.patch) with `patch -p1 --fuzz=0` in a fresh copy of the original ACM source. Keep the original DTB and config. Check the baseline first for busy flushes. No change to packet sizes, queue depth or gadget identity is required.

The existing [armed build](../resident_ram/armed.py) pins the donor. A future build needs new candidate inputs and its own fit, module, boot and return checks. Do not replace a retained file, repin a previous delivery or add these tools to an active run.

## Measurement recipe for a future attended run

The tool takes a CPU number or `-` for scheduler placement and 1–512 MiB. It exits after one run with a 30 s alarm. It contains no temperature control. Keep the independent thermal, watchdog and service stops active. Shorten the transfer if a slow path could exceed the remaining time. An incomplete result is a failure.

- Start with `bench mem 0 64`. Then compare CPUs 4 and 7 separately. Use 512 only with room for two dirty buffers and the resident services. The benchmark prefaults both buffers and checks the copied bytes after nonzero and zero fills. Copy reports one buffer of useful bytes. It reads and writes that many bytes.
- For TCP use the same port on both machines. Set `BENCH_LOCAL` and `BENCH_PEER` privately to each side's numeric IPv4 endpoints, reversed across machines. Use distinct directly routed endpoints for each link. The listener checks its peer, serves one connection and exits. The payload is synthetic. There is no authentication or encryption.
- The shipped nftables policy drops new benchmark connections. For a future test image allow only the selected interface and existing test peer to reach the chosen TCP port, before the input drop. Keep established replies and other rules intact. Neither forwarding nor an outbound allowance is needed. Leave the current health and SSH ports alone. No firewall change is applied here.

| Phone | PC after ready | Direction |
| --- | --- | --- |
| `bench listen tx - 16 5201` | `bench-host connect rx - 16 5201` | phone to PC |
| `bench listen rx - 16 5201` | `bench-host connect tx - 16 5201` | PC to phone |

Use 64 MiB for longer comparisons when safe. To test four flows, run four pairs concurrently with distinct allowed ports and equal total bytes, measuring aggregate bytes over one common wall interval.
Use receiver MB/s. The sender waits for an application acknowledgement after EOF and reports TCP retransmissions, RTT, congestion window and MSS.
The transfer checks exact length and clean EOF. It does no per-byte comparison in the TCP loop.
Process time excludes other threads including IRQ handlers. CPU at exit alone cannot establish placement over time.
