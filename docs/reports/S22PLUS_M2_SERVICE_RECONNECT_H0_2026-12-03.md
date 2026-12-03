# Installed Debian service ownership and WLAN reconnection in QEMU

The M2 prototype runs installed SysVinit on a read-only modeled root. Its
service supervisor waits for root admission, starts the station and SSH
listeners and reaps them. The RAM observer and timed return keep their
existing roles. The [resident boot design](../operations/S22PLUS_RESIDENT_BOOT_DESIGN_V1.md)
describes this service milestone. The [SMP handset result](S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md)
provides the kernel baseline.

Across TAP and Slirp, all 15 defined VM cases have a retained result that
satisfies the case-specific checks. The two positive comparisons also passed
independently on each network backend. This coverage combines multiple boots
and two host harness revisions. The private attempt index includes the
failed and inconclusive comparisons. Twenty-seven focused host tests passed.

## Positive comparison

Both the same-address and changed-address boots completed the three-slot
exchange in the ARM64 QEMU user-network fixture. In each boot the workstation
authenticated to LAN SSH, authenticated to USB SSH during the modeled WLAN
outage, and authenticated to LAN SSH after a second DHCP lease. Both boots
reported eight online vCPUs in the two CPU samples, a clean service shutdown,
unchanged modeled storage and an authenticated early return.

| Guest event | Same address | Changed address |
| --- | ---: | ---: |
| Baseline ready | 72.704 s | 73.047 s |
| Outage reported | 73.900 s | 74.284 s |
| New lease and listener ready | 76.133 s | 76.570 s |
| Early reset | 77.662 s | 78.147 s |

The r7 comparison reached the first lease and LAN SSH. Its wired supplicant
still reported an association after its virtual interface went down. The VM
build now drives the wired supplicant's disconnect/reconnect commands and
checks the reported state. A missing status read cannot establish an outage.
The r8 same-address comparison then reached lease generation two, but the
listener failed to bind with `EADDRINUSE`. Enabling `SO_REUSEADDR` on the
WLAN listener allowed immediate reuse while retaining exact device, address
and peer checks. A host socket control rejected a concurrent listener on the
same tuple. The r9 comparisons above include that change.

## Failure controls

- Separate TAP and dnsmasq boots also passed both positive address cases.
  The TAP wrong-peer case counted one rejection before the authorized
  peer authenticated. The Slirp version timed out before it produced a
  verdict. That attempt remains unresolved on Slirp.
- A stuck carrier or retained address stopped the outage phase. Failed
  reassociation, a stale DHCP callback and an overlapping lease stopped the
  rebound phase. Each VM passed its case only at the expected phase and errno.
- A wrong host key yielded an unverified SSH slot. Worker death and exhausted
  tmpfs bytes or inodes produced their expected negative outcomes. The
  service privilege probe met its guest-side refusal checks.
- In r9 the stalled-peer fixture closed its connection early. The guest SSH
  process exited and the case correctly failed the forced-teardown check.
  The r10 host fixture keeps that socket open until network teardown while
  retaining the existing slot deadline. On TAP the guest terminated the
  stalled session with SIGTERM after 13.345 s and recorded zero survivors.
  Both subsequent slots authenticated. The corrected Slirp comparison also
  passed the teardown check.

- When the host withheld the authenticated finish, the VM produced no final
  proof. Its original timer issued one fallback reset at guest uptime
  555.101 s, within the 555–570 s window.

## Evidence scope

The guest uses real SSH processes and DHCP clients. QEMU supplies virtio
network devices and a wired supplicant fixture. User networking supplies
loopback port forwards. The model exercises service ordering and recovery
from lease changes. The handset's radio association, USB continuity, UFS
hardware and Download recovery still require independent physical evidence.
The common delegation was adopted in revision 88. The exact M2 child and
runner still require review and enrollment before a handset trial.

The retained private index is
`workspace/private/outputs/s22plus-m2-qemu-20261203/summary.json`
(SHA-256 `9470c40b4c09eb351d9cecc8cad389308632e91981b8f2fcf87b816682911588`).
It identifies the raw results, network backend, and harness revision for
each indexed comparison. The r9 source snapshot and the one-file r10
host fixture correction are retained alongside it.
