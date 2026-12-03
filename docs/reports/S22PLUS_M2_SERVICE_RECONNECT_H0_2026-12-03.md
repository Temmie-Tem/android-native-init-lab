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

## Revision 90 and physical enrollment review

The operator adopted the independently reviewed M2-specific read-only procfs
change in commit `e14944aaf4`. A new handset-format H0 initramfs has SHA-256
`35b0c75355f3e2eca8139d7cce48dea83ea1dec16dbcac58fdf082946569538c`.
The supervisor in it has SHA-256
`7f168250c48eb3b39bbeb4ebdee036b56c9b4947511eace367ec4bb674a97bb7`.
The outer supervisor's filter was checked with a native fixture and its
ARM64 build under emulation. Twenty-eight focused host tests passed. Four
TAP cases exercised the revised guest. Both DHCP address comparisons
passed all three SSH slots. The cached-lease case reported incomplete
deconfiguration. The deliberately stalled SSH session yielded the expected
`NO_PROOF` and the later two slots authenticated.

Independent review blocked physical enrollment of this candidate on five
findings.

| Required evidence | Finding in the reviewed code |
| --- | --- |
| At most two WLAN associations | The station accepts any increase in connected events on reconnect, and the decoder accepts a positive count even after an extra event. |
| An observed WLAN outage | Failed interface flag and carrier reads can look like link-down. The decoder accepts unrelated carrier read errors. |
| Completion on time | The decoder allows 16 seconds for a 15-second slot. The final record cannot establish that workers were reaped by 405 seconds. |
| Cause of an expected negative | Setup or read errors can be classified as RAM exhaustion, and a failed link-up command as a reassociation timeout. |
| Complete process teardown | Unchecked waits, missing worker replies and failed process enumeration can leave zeroes that look like successful exit or zero survivors. |

The [draft child](../operations/S22PLUS_MAINLINE_SERVICE_RECONNECT_V1.md)
remains at H0. The SMP closure can be verified against its retained
evidence after its admission review expires. The goal reader reports five
completed topics and no enrolled M2 adapter. No M2 handset operation ran.

The reviewed sources, four TAP result records and the prospective initramfs
receipt are indexed in
`workspace/private/outputs/s22plus-m2-protected-proc-review-20261203/manifest.json`
(SHA-256 `da3357ee3ac571579318ff7d950837a85e0a166a126747beb55d40136b29a117`).

## Separate WLAN and USB experiments

These ARM64 QEMU boots use one modeled station interface and a separate
modeled USB network interface. The host checks one SSH receipt per slot.
The same-address and changed-address comparisons authenticated all three
slots. Deliberately changing the pinned host key for just one slot
produced the following independent results.

| Experiment | First LAN SSH | USB SSH while WLAN is down | LAN SSH after reconnect |
| --- | --- | --- | --- |
| Wrong USB host key | Authenticated | Host key rejected | Authenticated |
| Wrong host key after WLAN reconnect | Authenticated | Authenticated | Host key rejected |
| Station carrier read unavailable at outage | Authenticated | Not opened | Not opened |
| Cached address still present at outage | Authenticated | Not opened | Not opened |
| Synthetic third association in final record | Authenticated | Authenticated | Authenticated |
| Status unavailable after second connection event | Authenticated | Authenticated | Not opened |

Both wrong-key cases and the missing carrier read yielded `NO_PROOF`.
The retained address yielded `EXPECTED_NEGATIVE_DECONFIG_INCOMPLETE`.
The synthetic third association yielded `NO_PROOF` despite all three
authenticated SSH receipts. This last control tests the classifier using
an injected count. It does not exercise a radio.

The revised guest attaches its station monitor before enabling the
configured network. The host requires association counts of one, one and
two at the three successful phases. The final record carries the cleanup
time and final observed association count. Unknown process waits and failed
censuses can no longer establish clean completion. The guest and decoder
distinguish unavailable observations from measured link or lease failure.

The final handset-format initramfs produced during this cycle has SHA-256
`54981787af0199d999ad3efa697dc02c79ecce1f23c4de92dba84ac20b06d412`.
Its two ARM64 executables were cross-compiled. Its supervisor has SHA-256
`f77ddc68b94941ca6acf3e812e0fcbb867cba5fc708879502b140be009805b26`.
The final confirmation covered the corrected after-link-up observation
handling. Thirty focused host tests passed.

Two earlier VM expectations failed under the revised decoder. In the
carrier-off comparison the wired supplicant still reported a second
connection event. The guest could not verify the link and returned
`NO_PROOF` at 79.370 s. In the worker-death comparison the station exited
with code 70. Both survivor counts were zero, but the station never sent
its supplicant and DHCP wait statuses. The three-count placeholder in
that missing reply does not establish a third association. The run
returned `NO_PROOF` and its original expected-negative comparison remains
failed. Both VMs took the authenticated early return.

A fresh wired-only control then held the station disconnected across the
entire reconnect window. The first LAN and outage USB slots authenticated.
At guest uptime 300.091 s the guest reported `REASSOCIATION_TIMEOUT`. The
second LAN slot stayed closed. The authenticated final record produced
`EXPECTED_NEGATIVE_REASSOCIATION_TIMEOUT`. This fixture compiled to a
byte-identical handset supervisor.

Across the five batches, 22 QEMU boots exercised 14 distinct cases and
20 matched their declared expectations. The eight link-separation cases
all matched. Offline verification re-read each saved signed phase, joined
its SSH receipt, rebuilt the finish and decoded the signed final record.
The per-run results and raw capture digests are in
`workspace/private/outputs/s22plus-m2-link-separation-20261203/results.json`
(SHA-256 `df7076ec6fab50892771822de52cb06180ef2402034e1304f3f029c401008024`).

### Physical limit before revision 94

Revision 90 capped actual associations at two. After the second
association the current handset supplicant remains enabled during LAN SSH.
A third association can complete before userspace receives the event.
Counting events closes the proof gap on the host but cannot enforce that
physical limit. The retained SMP observer loads the Broadcom module with
empty parameters. The corresponding driver source exposes a firmware
roaming setting, and the forced kernel command line supplies no roaming
override. These source checks establish no per-boot association limit.
At revision 90 the physical adapter was unregistered.

## Revision 94 active-stop experiment

The operator adopted the M2-specific directed reconnect budget in
`6d7cc58ee4`. The prospective handset supervisor starts monitoring before
enabling the sealed station profile. A stop remains visible to listeners
and the RAM observer, which checks it while publishing a signed slot offer.
The final record retains the reason for stopping and gives admitted media
writes precedence over an inconclusive network result.

| ARM64 TAP control | First LAN | USB during outage | Second LAN | Result |
| --- | --- | --- | --- | --- |
| Same or changed second DHCP address | Verified | Verified | Verified | Functional pass |
| Additional connection before second LAN | Verified | Verified | Unopened | `NO_PROOF` |
| Monitor loss before USB | Verified | Unopened | Unopened | `NO_PROOF` |
| Monitor loss after the owner's last checkpoint, before publication | Verified | Verified | Unopened | `NO_PROOF` |
| Verified reconnect delayed to 300.017 s | Verified | Verified | Unopened | `PHASE_LATE`, `NO_PROOF` |
| First host attempt expired before dispatch | Unverified | Verified | Verified | `NO_PROOF` |

The additional connection control caused the wired test supplicant to emit
a real third monitor event. An earlier race fixture stopped before the
owner checkpoint returned. It preserved both SSH receipts but failed the
expected-errno comparison. A subsequent fixture waited for the owner's
checkpoint, induced the loss, then requested publication. The observer
withheld the offer. All six controls in the final guest comparison met
their expectations. The signed time decoder accepted 299,999 ms and
rejected 300,000 and 300,001 ms.

The host checked each phase challenge, direct interface, peer, host key,
client identity, installed root and bounded response using the raw SSH
captures. The 12-second active window admits at most three more seconds
for unsuccessful-attempt bookkeeping, within the original owner deadline.
The finish intent is durable before its one transmission. An injected
uncertain send followed by a second call produced one attempted send.
The recomputed return nonce verified the QEMU acknowledgement on the same
stream. It establishes no physical Android restoration.

The exact inactive handset AP is
`e84fff7b4fb96fdc8fecd25a411b21469e3be279a00be196fb7ca44677c529c1`.
Both AP builds matched. The loader passed 20 host checks and the three
emulated entry-level cases. The isolated Odin parser accepted the AP with
no device. Archive comparison against the qualified SMP boot checked all
90 initramfs entries, including the installed configuration, supervisor,
SSH keys and retained kernel modules. Terminal backend v99 independently
revalidated the earlier source drift. Its ordinary worker was connected.
No M2 handset grant or operation was issued.

## Handset trial preparation

The independent review covered 224 source and policy entries. Its accepted
source set has SHA-256
`f50133bff5ec7a21363ba142ca9ea23dd8138b885173449542fbb16bf188a0cb`.
The goal controller now selects the enrolled M2 adapter after the healthy
SMP return. The connected terminal worker loaded backend v100. The
M2 parent permits one attended operation, including original-A return
and fresh Android health verification. The proposed child task has SHA-256
`653dc95ca5db0f193aadde36f1fb8ca1f1edcde2621eff3e961a1455b28d25cf`.

Across fixture revisions, 45 of 46 VM comparisons matched their
expectations. The earlier checkpoint timing mismatch is described above.
With the finish message withheld, the final guest triggered its fallback
once at uptime 555.101 s. The aggregate comparison record is
`workspace/private/outputs/s22plus-m2-active-stop-20261203/results.json`,
SHA-256 `41f3e1c75c165c9ffc16070779b3c1b9a8c6f35ec49ef104d5a93daeecf05c34`.
Physical WLAN reconnection and the three handset SSH observations remain open.
