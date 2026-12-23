# S22+ FYG8 HoneyDispatch isolated VM · 2026-12-23

**Measured in ARM64 QEMU.** The corrected [package](../../workspace/public/src/platform/honeydispatch/README.md)
recorded all 3,600 requests in one hour. The slice peaked at 50.65 MiB and
averaged 3.12% of one vCPU. Ten scheduled collector jobs finished within the
original timeout. An earlier hour had one timeout. No handset, external
network, capture, real sample or package download was used.

## What ran

I copied the [December 17 harness](../../workspace/public/src/mainline/s22plus_honeydispatch_h0/vm.py)
and its retained, already provisioned Debian root into this worktree. The
source was `workspace/private/outputs/s22plus-honeydispatch-vm-20261216T183320Z-4dcs/root.ext4`
in the main checkout. This exercises systemd 257.13 as PID 1 on Debian 13.
The [earlier installation](S22PLUS_HONEYDISPATCH_VM_H0_2026-12-17.md#exact-package-and-init-delta)
was not repeated. The legacy deployment and stock listeners stayed disabled.
I moved the old store aside and made fresh volumes and a guest-only seed.

Retained QEMU 10.2.1 ran under the shared lock with one emulated CPU, 608 MiB
RAM and the Debian 6.12.94 arm64 kernel. The private harness uses
`-nodefaults -nic none`, virtconsole pipes, one disposable writable root disk and a
read-only overlay disk. No forwarding, host network backend or shared
directory was present. The initial harness boot stopped before mounting root
because the read-only overlay enumerated first. Reordering the block devices
fixed this. All three subsequent systemd boots reached the isolated target.

**Isolation before startup.** On each boot the guest saw only loopback, no
routes to the fixtures, no TCP listener and no shared filesystem. Initial
IPv4, synthetic LAN and IPv6 connection attempts returned ENETUNREACH.
The only new link was a veth pair to a guest namespace. Both sides had
exactly two interfaces including loopback, no default route and only
fixture routes. The peer did not forward. On the post-cut boot the guest
completed these checks at 14.97 s, then started the firewall at 15.63 s,
the app at 16.76 s and the proxy at 22.97 s. The private VM startup script
starts the package after these checks. The shipped overlay stays disabled.

## Package review and fixes

- The app now logs before responding. A failed log append produced HTTP 500
  on a full filesystem and the next request after freeing space returned 200.
  HTTP success alone still cannot prove persistence across power loss.
- The original collector hit systemd 226/NAMESPACE before the app created
  ingest. The app now sends READY after binding its Unix socket. The proxy
  and collector wait for that startup when launched together.
- The short jobs no longer import the full web application. I precompiled
  the installed code in the guest. The 45-second collector timeout, two-row
  limit, 4 MiB body cap and cgroup limits stayed unchanged. A malformed URL
  and an oversized HTTP error body now leave subsequent work runnable.
- In the first hour, renaming an active log to sealed doubled three sightings
  to six. The collector now carries the offset across the producer's rename,
  skips unchanged files and handles offsets beyond EOF. After this fix a
  new fixture had one sighting and one GET across a size-triggered seal.
  Existing overcounts were left intact. I repeated the full hour on this build.

## Measured behavior

- **10 units.** The slice, two loop mounts, firewall, app, proxy and two
  timers were active. The collector and archive exited successfully as
  one-shots. Guest systemd verification, nginx configuration and nft checks
  passed. The three accounts were distinct. All four workload processes
  showed zero effective capabilities, NoNewPrivs and seccomp filter mode.
  App and archive had separate network namespaces. Collector ingest was
  read-only. The Unix listener was 0660. The nft process had only CAP_NET_ADMIN,
  NoNewPrivs and seccomp. Stopping the loader stopped both frontend units
  and closed the listener. Restarting the chain restored HTTP 200. The slice
  limits apply to workloads.
- **Network.** A second client timed out. The allowed client retained its
  source in JSONL despite three conflicting identity headers. In a complete
  matrix the guest control reached all ten TCP endpoints. Ordinary sockets
  under the three workload UIDs passed 30/30 expectations. App and proxy
  had no outbound connects. Only the collector's two approved TCP ports
  succeeded. Both simulated home addresses were deliberately also listed
  as destinations. Private and globally numbered home routes, gateway,
  loopback, metadata, IPv6, another destination and an alternate port were
  denied. All three UDP DNS sends were blocked. Peer observations and nft
  counters agreed. These UID tests ran outside the extra service sandboxes.
- **Storage.** The collector stored two matching 51-byte plain synthetic
  bodies at 0600. Redirect and oversized error responses left empty bodies.
  SQLite integrity returned ok. Both ext4 mounts had nodev, nosuid, noexec
  and nosymfollow. A separate harmless 0700 probe on quarantine returned
  EACCES for direct execution and EPERM for executable mapping. Neither
  frontend account could read the queue. No collected body was invoked.
  Noexec cannot prevent a reader from interpreting or copying bytes.
- **Capacity and rotation.** Each workload UID separately exhausted its
  volume (384 MiB logs, 256 MiB store). Both showed zero available bytes
  and ENOSPC while root retained free space. The collector failed on full
  storage and completed after space was freed. Nine writes above 2 MiB
  produced the latest seven server-log generations and an empty 0600 current
  file. Eight rotations ran as the owner and the ninth via the archive unit.
  Ingest sealed at 2,103,877 bytes on the following append. The threshold
  can overshoot by a record. Long-term expiry was only tested offline.
- **Recovery.** SIGKILL of app and proxy produced new main PIDs and fresh
  HTTP 200 records. An early request saw connection refused while nginx was
  still restarting. Both killed one-shots recovered on their own timers.
  QEMU was killed during a separate write stream after 512 reported 4 KiB
  writes, 128 synced. Root and both loops replayed their journals. Exactly
  the synced 512 KiB survived. The other 1.5 MiB was lost. Nine pre-cut
  records, SQLite and the inert body survived. An automatic cold restart
  served and recorded a tenth request. This models guest power loss with
  the host still running. On final shutdown systemctl printed two bus
  connection errors. Serial output confirmed all filesystems detached and
  power down. QEMU exited 0. Read-only `e2fsck -fn` passed on root and
  both extracted volume images.

## Hourly measurements

Each run used a fresh TCP connection about once a second, six synthetic
GET paths, numbered queries, the ordinary timers and no clock acceleration.
Each had 3,000 HTTP 200 and 600 expected 404 responses, zero 5xx or transport
errors and 3,600 distinct matching JSONL sequence numbers. There were 241
cgroup samples per run. Peaks below use the slice's memory.peak counter.
CPU uses usage deltas over monotonic elapsed time as a percentage of one core.

| Measurement | First hour | Corrected hour |
| --- | ---: | ---: |
| Guest elapsed seconds | 3,600.40 | 3,600.03 |
| Client p50 / p95 / worst, ms | 217 / 486 / 1,196 | 200 / 479 / 840 |
| Slice peak MiB | 49.25 | 50.65 |
| Slice CPU mean / busiest sampled interval | 4.83% / 23.71% | 3.12% / 17.87% |
| Whole guest CPU active, excluding iowait | 6.67% | 4.22% |
| Collector timer successes | 9/10 | 10/10 |

The corrected slice peaked at six tasks against 64. Memory high/max were
320/384 MiB. There were no high, max, swap or OOM events observed, no app
or proxy restarts and four throttled periods at the 75% CPU quota. App and
proxy memory peaks were 31.43/3.85 MiB against 160/48 MiB. The largest
journal-reported collector and archive peaks were 16.2/8.4 MiB against
96/80 MiB. The corrected archive timer ran just after the measured hour.
The first run had 96 lines pending at close, cleared by a manual scan. The
corrected run had 45 lines pending. Its next ordinary timer run reached
EOF on all ten ingest files (15,259,539 bytes, zero unread lines).
These offsets measure scanning. Only the explicit fixtures requested bodies.

## Interpretation and handset gap

**Inferred.** The measured slice fits the [proposed workload limits](S22PLUS_HONEYDISPATCH_PACKAGE_H0_2026-12-23.md#proposed-limits-and-isolation)
at this rate. Avoiding duplicate reads reduces work. The difference between
the two hours cannot be attributed solely to that fix. Host contention and
emulation varied. The first timeout consumed 6.49 CPU seconds. A 15% quota
allows about 6.75 CPU seconds in 45 seconds. One interrupted setup fetch
also reached the fixture twice before one completion was recorded. Neither
exactly-once retrieval nor reliable completion under heavier load is proved.

**Unknown on hardware.** The VM bypasses the board boot path, WLAN, charger,
UFS and independent recovery. Verify the actual kernel and modules including
loop, CFS bandwidth, cgroup BPF, veth if used, nft FIB and conntrack. The
retained handset configurations lack required features. A handset trial
would need its own scope, systemd migration, rescue and management continuity,
physical power-loss testing, thermal and charge measurements, and a bounded
WLAN retest of the [previous stall](S22PLUS_V2_LAN_01_RUN_2026-12-16.md).
Long-term growth, full-volume monitoring, firmware behavior and real TLS
were outside this VM test. A global nft flush could remove a one-shot policy.
No traffic should be exposed based on this result alone.

**Operator decision.** Keep passive collection or choose explicit destinations,
retention and full-store handling. Any handset or public deployment, router
isolation and TLS policy are separate decisions. No live contract changed.

## Evidence

Local private files are under `workspace/private/hdvm/`. The copied harness
is `harness/guestvm.py`. See `ready-before.log`, `ready-net.log`,
`retest-probe.log`, `edges.log`, `fill1.log`, `rotate.log`, `crashes.log`,
`power.log`, `restored.log`, `oneshots.log`, `hour.log`, `end.log`,
`seal3.log`, `finalreboot.log`, `finalhour.log`, `endfinal.log`,
`finalanalysis.log`, `archivedone.log`, `finalexec.log`, `drained.log`,
`loader.log`, `off.log` and the three `*.fsck.log` files. The raw boot
logs and commands use the prefixes `test`, `cold`, `recovery` and `final`.
The FYG8 checklist's producer and consumer checks used the assembled overlay,
real service paths and serial evidence. Physical handoff and recovery rows
do not apply. All 13 offline tests passed. Python compilation covered three
package sources and 18 staged modules. All 33 final files reproduced, 32
matched the guest byte for byte and the guest-specific nft copy passed
syntax and traffic checks.
