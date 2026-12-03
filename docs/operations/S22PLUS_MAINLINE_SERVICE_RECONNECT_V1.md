# S22+ installed Debian service reconnect

Status: **REVIEW_GATED_CAPABILITY**

This prospective child of the [attended server goal](S22PLUS_MAINLINE_SERVER_GOAL_V1.md)
would test whether installed Debian can keep USB SSH reachable through one
planned WLAN outage and serve a new LAN SSH session after DHCP completes
again. The target is the operator-owned SM-S906N / g0q / FYG8. Its
[SMP predecessor](../reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md)
closed healthy under receipt
`3426073d95f9df9a7fdacc32b68022ad12a3e1228704dc67ce784c831bc87381`.
The predecessor's single operation is consumed.

## Candidate and service scope

Retain the exact SMP Image, command line, station DTB, late overlay, module
bytes and RAM-side load order. Both authenticated same-boot CPU witnesses
must show `0xff` before the UFS permit. Use the single read-only, noload
installed-root mount, the existing protected binds and the 256 KiB RAM
service filesystem. Only after the observer verifies the installed PID 1
root and executable may the supervisor release the service owner.

The M2 exception in the [common contract](DEVICE_ACTION_CONTRACT_DETAILS.md)
specifies the service owner's private PID and mount namespaces, read-only
procfs flags and PID 1 identity check. The outer supervisor drops all
capabilities and can terminate only its original direct child through its
original pidfd. Confinement failure ends service startup.

One boot permits an initial association and one experiment-directed
reconnect to the same approved WLAN, one
`wlan0` down/up pair, at most one conditional reassociation command and two
validated DHCP generations. An additional autonomous association on that
WLAN, or loss of reliable association evidence, ends new experiment work
at detection. Record the available per-link receipts, tear down and return
under the existing deadlines. The whole trial yields NO_PROOF unless a
safety failure takes precedence. In order, the host must authenticate the
baseline LAN SSH session, the USB SSH session during the verified outage,
and the LAN SSH session after the second lease. Each slot retains the fixed
peer, pinned host key and unprivileged challenge. A renewed address may
equal the original address. The second lease requires its own evidence.

## Timing and proof

| Guest event | Deadline in seconds after boot |
| --- | ---: |
| Original reset child forked | Strictly before 120 |
| First lease and LAN listener ready / first LAN slot complete | 165 / 195 |
| WLAN outage verified / USB slot complete | 215 / 245 |
| Reassociation verified / second lease and listener ready | 300 / 340 |
| Second LAN slot complete | 370 |
| Workers reaped / supervisor completion received | 405 / 410 |
| Authenticated final record / early return dispatched | 450 / 465 |

Each guest SSH slot has 15 seconds in total, including the host's 12-second
attempt and guest teardown. A functional pass requires three verified host receipts joined to
the signed phases, observed worker exits, zero surviving service processes
and the original final gate sample showing zero admitted writes. A claimed
expected negative requires affirmative evidence for its phase and cause.
Missing observations yield `NO_PROOF`. A gate sample with admitted writes
is a safety failure.

The original reset owner retains the 555-second fallback and the prohibition
on a reset syscall at or after 570 seconds. Any later handset admission
requires the reviewed exact boot archive and adapter, target adoption, a
separate finite attended grant for one operation, a full 1,800-second
reservation, verified physical Download recovery and the verified original
FYG8 A. The original owner performs rollback and records fresh rooted
health. An uncertain or consumed effect cannot be repeated.

## Enrollment status

The [H0 report](../reports/S22PLUS_M2_SERVICE_RECONNECT_H0_2026-12-03.md)
records the prospective initramfs and the independent review findings.
The exact prospective child requires a matching reviewed adapter and its separately returned one-operation attended grant. The H0 boot AP has SHA-256
`e84fff7b4fb96fdc8fecd25a411b21469e3be279a00be196fb7ca44677c529c1`.
On the modeled station, a third connection and a loss of monitoring after
the owner's checkpoint both stopped publication of the last LAN slot.
Separate signed records identify the time of verified reassociation and
the monitor failure. The H0 host collector rederives the per-link receipts,
final record and return nonce. Physical enrollment requires the exact
child's reviewed integration with the original operation, recovery journal
and final Android health, plus target adoption and a fresh attended grant.

A stopped post-permit operation with missing final evidence retains its one
original rollback owner. The journal must be inspected for outstanding
transfer or control intents. An unsigned or missing finish, control, ACK
or EOF cannot certify automatic return or advance the research goal.
Original-A transfer and fresh rooted health are separate observations.
The physical owner must not repeat either transfer or the finish or control.
