# S22+ installed Debian service reconnect

Status: **REVIEW_GATED_CAPABILITY**

All selections here are consumed. See the [M2 record](../archive/contracts/S22PLUS_EARLY_2026-12-18.md)
and the [attended server goal](S22PLUS_MAINLINE_SERVER_GOAL_V1.md).
The [SMP predecessor](../reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md)
remains consumed.

## Candidate and service scope

The H0 configuration and comparison remain in the
[H0 report](../reports/S22PLUS_M2_SERVICE_RECONNECT_H0_2026-12-03.md).
No new enrollment follows.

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

A stopped post-permit operation with missing final evidence retains its one
original rollback owner. The journal must be inspected for outstanding
transfer or control intents. An unsigned or missing finish, control, ACK
or EOF cannot certify automatic return or advance the research goal.
Original-A transfer and fresh rooted health are separate observations.
The physical owner must not repeat either transfer or the finish or control.

## Corrected candidate after the first recovered trial

The first and corrected APs are consumed. Preserve the exact predecessor
restriction for the closed comparison.

Only the [first recovered trial](../reports/S22PLUS_M2_SERVICE_RECONNECT_RUN_2026-12-03.md)
with closure SHA-256
`7e7218edff23e90e68243dd2ec87e0b59fe37fcb663aaac28a64a12c66619a45`
may precede this successor. Validate its original execution provenance,
ordered journal and captures. Its signed result recorded a station death
with all SSH slots unopened, incomplete cleanup and zero completed writes.
The original host stopped inside the pre-send callback. Verify its one
candidate transfer, later exact Download arrival, one original-A transfer
and fresh rooted health on a changed boot. The Download trigger remains
unproved. Keep the first NO_PROOF and its consumed reservation. It earns no
milestone. Any different stop retains the existing stop semantics.

The corrected AP requires independent qualification, verified physical
Download recovery, fresh preapproval health and a separately returned
M2-only one-operation attended parent with the full recovery reservation.
Endpoint failure, missing final proof or control uncertainty permits only
the original owner's existing return. A further candidate requires separate
adoption. This exception to predecessor selection expires with the sole
fresh reservation from the first trial's closure. Recheck it on any
evidence, authority, candidate or recovery change.

## One first candidate transfer after the December 4 pre-transfer stop

The corrected AP remained unclaimed and untransferred when the earlier
Android departure encountered an unrelated Download endpoint. Its original
owner recovered the exact Android A and verified fresh rooted health.
Admit only the recovered closure
`1dcee1d4b6071c5e107a7bd130d1f88744e314eaaf67630952211617dee347b3`
for one new M2-only, attended reservation. Verify that owner's original
journal, no candidate launch or transfer intent, exact A transfer and
changed-boot health from its captures. Keep its NO_PROOF. Require the same
qualified corrected AP, original target and lane, the candidate registry
check, a fresh task and separately returned one-operation parent. Neither
prior grant, departure nor recovery can be replayed.

To prevent the observed unrelated Download endpoint from consuming another
departure, the new owner runs the pinned Odin executable once with `-l`
immediately before recording Android departure intent. Preserve bounded
stdout and stderr. Require success and empty output on both streams.
An error, timeout, diagnostic or listed endpoint stops the departure.
The usual exact endpoint identification and revalidation remain mandatory
after departure and before transfer or recovery. This check covers only
the new M2 departure. Its review trigger is any change to endpoint
identification or the observed failure class. Its scope expires with the
one-operation owner. Retire it for future profiles when their existing
pre-departure observer is independently shown to reject this incident
before the reboot. The scientific milestone still requires the complete
three-slot evidence and original-owner return.
