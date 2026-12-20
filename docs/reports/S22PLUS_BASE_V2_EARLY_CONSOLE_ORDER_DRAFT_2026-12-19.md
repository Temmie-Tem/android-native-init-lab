# S22+ FYG8 base v2 early console ordering · 20 December 2026

**H0 only. The early console works in QEMU. Reset safety blocks handset admission.**
This updates the [revision 168 successor](S22PLUS_BV2_ACM_SUCCESSOR_H0_2026-12-19.md)
using the ACM worktree at `296927529d` plus this change. Keep the active
owner and all four revision 168 contracts unchanged through healthy closure.

## Why move the console

In the operator's live revision 168 capture, boot printk replay filled
the 8 KiB u_serial kfifo. The stream reported `[missed 36919 bytes]`,
then `usb-peer=1` at 45.67 s and `service=1` at 60.33 s. The early
guardian note was lost. These are operator-supplied observations. They
establish neither a missing guardian nor a terminal result.

Run 1 had failed executing the filter before WLAN. With the revision 168
order the console can become reachable only after that point. Even an
earlier host open cannot recover bytes discarded before enumeration.
[Option B](../../workspace/public/src/platform/base_v2/acm_early/)
keeps the one composite, NCM first, ACM second. After guardian and
platform readiness, PID1 binds once and completes the same three-second
dwell and guarded MAX77705 CONTROL1 write (0x09) before observer entry.
Gate failure requests return. No pending write passes to peer polling.

PID1 reports guardian startup. The observer reports entry before filter
exec. PID1 emits one later joint note at or after boot +15 s only after
observing that entry and checking guardian liveness. This gives a slow
reader a second chance during normal startup. The original exec error
remains best effort. Neither process waits for a reader or acknowledges
serial input. Only the fixed notes and printk go to the console.

The host starts the existing optional worker before the departure grace
period and WLAN exchange. It polls for the exact bound port, serial and
CDC ACM interface 02, opens read-only and preserves the first burst.
It has no join or startup handshake. A blocked import, log failure,
disconnect or silence cannot delay return or change the service verdict.
The 64 MiB limit, private retention and original observation deadline
remain. Host NCM configuration waits for the WLAN decision. Device usb0
stays administratively down without address, route or listener until
authenticated BV2ALLOW. Physical visibility and mux retention remain
unproved.

## Reset finding and scope

The [original one-shot design](S22PLUS_BV2_12H_ACTIVATION_H0_2026-12-18.md#reset-and-evidence)
used durable WLAN consumption to guard the mux transaction itself.
In option B a fresh RAM boot recreates the mux latch before that decision.
A second boot with the modeled switch OPEN again emitted `VM COM_USB`,
then received no permission and returned unarmed with zero rows.
This is a modeled counterexample to the cross-reset guarantee. It does
not establish what the physical switch retains. An earlier reset before
the WLAN challenge also leaves the host without a consumed route.

The [catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_early_catalog.json)
reserves one fully attended operation. The exact AP cannot accept
closure and parser receipts to become executable. Keep both fields null.
Reconsider only a changed, separately reviewed implementation with a
first-boot discriminator before binding and evidence of no second bind
or write across resets on either side of the WLAN exchange. Do not use
a new persistent marker, a blind retry or the console as permission.
No new owner, grant, parser receipt or handset action was created.

## Feature schedule and evidence

BV2-30M selects 1,800 s of authenticated service after panel DONE and
promotion. This matches real-time qualification, spans six complete
five-minute pull intervals and wraps the 32-row ring. Longer operation
would add little evidence about the initial console burst. The 5,100 s
grant retains 893 s before the 4,207 s departure reserve, including
late bite, restart, denied re-entry, Download detection, original A and
seven health captures. Attendance covers return. The milestone shape
retains 43,200 s and its 46,500 s envelope. No absence transfers.

| Artifact | SHA-256 |
| --- | --- |
| BOOT | `5c2cf871814d290d3240ae0bb3b047548b18e900a3c56c0faef954fcfe08b93f` |
| AP | `5bda8fdfc1a8a57ff73192c578520d3ebf5676bf0e7272509a3b46ae2a530228` |
| Delivery | `12923727d5114cabca7ea9156d3b82fb051a8647f78f67a8b811af207df2fb4d` |
| Qualification | `011a98fa9eb06723221b2c0525a791f9ec0a8fb6c6c37478dd4e2482209406a2` |
| Proposed revision 169 patch | `a9df94f39755da11ed5ebb60bd04892c29bd0e17707397d94d54cc72fda4a51a` |

Private evidence is under `workspace/private/outputs/`. The build used
`BV2_ACM=1 BV2_EARLY=1`. The board, carrier, repeated builds, schedule
traces, refusals and sealed delivery are in `s22plus-bv2-early-board/`.
The delivery records the intended execution paths for private copies.
The original records retain their H0 source paths. The patch, four
projections, verifier, checks and redacted review are in
`s22plus-bv2-early-rev169-20261220/`.

Only /init differs in the provisioned archive from the revision 168
parent. The ACM kernel, DTB, read-only meter and station modules are
unchanged. Only 61 acquisitions are consumed on the short board.
The two BOOT packages and AP archives matched. Loader checks passed
20 cases and 1,051 copies. QEMU accepted EL1 and EL2 and rejected EL3.
The final AP and three schedule fixtures matched across 109 members,
63 ELF objects and 50 resolved objects. Mapping the VM assertion source
path back to its original name reproduced the two schedule builds
byte for byte. Both RAM guards promoted once and rejected 21 cases each.

| ARM64 VM | Elapsed service (s) | Rows | HTTP / SSH / USB |
| --- | ---: | ---: | ---: |
| Binding | 305.127 | 11 | 6 / 6 / 2 |
| Real time | 1,805.097 | 61 | 31 / 31 / 7 |
| Milestone model at 40× | 1,080.235 | 1,441 | 721 / 721 / 145 |

The exact-layout VMs model the controller, switch and platform readiness,
use virtual station and NCM transports and power off in place of Download.
They retain the L1 filter and dynamic loader path. All three verified
shutdown. Only the model supplies a 12-hour schedule verdict. The host
requires authenticated disarm to label a complete feature trace
`HEALTHY_30M`. Android closure remains separate. Packet filtering, time
handling, missing loader, invalid rules and armed panel refusal were
checked separately.

The additional dummy_hcd fixtures in `s22plus-bv2-acm-early-20261219/`
use a real virtual composite and an in-guest ACM reader. The normal
stream (8,747 bytes) included guardian, observer, the later joint note
and service. The private handoff pins all three accepted traces in
`console-evidence.json`.
The denied-permit case kept usb0 down. In the first missing-loader
trial the reader captured exec errno 2 before simulated Download and
then failed forwarding bytes during teardown. That run remains rejected.
A fresh missing-loader fixture passed the unchanged checker, including
receipt of the exec diagnostic before simulated return.

## Checks and review

All 444 tests passed under `python3 -m unittest` in each of the original
and projected contract views. These comprised 72 base v2, 99 cycle,
70 study, 113 terminal, 44 recovery, 17 LINK-02 and 29 contract tests.
The projection verified the delivery at the intended paths and refused
execution enrollment. Python compilation, ARM64 file inspection,
report links, Git diff and scratch patch checks passed.

Independent `~/.local/bin/oai` review returned **PASS_GO for H0 only**
on permanent damage, loss of both recoveries, scope, pins and internal
consistency. It retained the cross-reset hold. The private handoff
contains the redacted review input and verdict. No device authority
or change to the revision 168 owner follows.
