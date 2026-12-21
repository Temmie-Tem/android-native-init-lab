# S22+ FYG8 base v2 early console ordering · 20 December 2026

**Sealed H0 candidate, pending adoption.** The early console and
per-boot switch decision passed the isolated VM checks.
This updates the [revision 168 successor](S22PLUS_BV2_ACM_SUCCESSOR_H0_2026-12-19.md)
using the ACM worktree at `3ac2b19143` plus this change. The operator
patch is against revision 168 at `296927529d`. Keep the active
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
keeps the one composite, NCM first, ACM second. The independent
return guardian and platform checks precede the early composite.
The switch decision is final before the observer starts.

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

## Per-boot decision and reset tests

On 20 December the operator approved at most one COM_USB write per
candidate boot, including spontaneous RAM re-entry. The decision treats
setting the same fixed register and value used for USB attach as
idempotent. It changes no host transfer, grant, service budget, or
recovery action. The older H0 delivery lacked the required skip and
is excluded from this registration.

Before observer entry, PID1 consumes its boot-local attempt and binds
the one composite. It checks adapter identity and reads CONTROL1 with
opcode 0x05. A successful COM_USB (0x09) read settles the gate with
zero writes, even if the UDC has already started enumerating. OPEN
(0x3f) enters the original detached dwell and final pre-read. A final
0x09 also skips the write. Only OPEN at both checks and the unchanged
attach, freshness, VBUS, sink and command gates can issue CONTROL1_W
(0x06) with data 0x09. The writer increments its counter before bus
I/O. Other values, failed gate reads or uncertain writes request
return. No second attempt or rebind is available within that boot.

| Isolated boot | Initial CONTROL1 | Decision read | Writes | WLAN permit and outcome |
| --- | --- | --- | ---: | --- |
| First | OPEN | OPEN | 1 | Accepted once, service and clean disarm |
| Re-entry with retained route | COM_USB | COM_USB | 0 | Spent, unarmed return, zero rows |
| Re-entry with route cleared | OPEN | OPEN | 1 | Spent, unarmed return, zero rows |

The last two cases are alternative fresh boots from the same consumed
permit. All three used the same VM kernel and exact same archive.
The checker compared distinct boot IDs, identical consumed permission
bytes, the 832-byte route record and independent mailbox write markers.
The ARM64 gate test also exercised a change from OPEN to COM_USB during
the dwell, invalid values, failed reads, a failed write and a second
call in the same boot. The host accepts only the verified write or
verified skip through the existing signed route decoder.

The first fixture tried to select retained COM_USB through
`/proc/cmdline`. The kernel forces its own command line and the raw
receipt showed OPEN. That attempt cannot establish a skip. The corrected
virtual fixture reads QEMU's chosen bootargs property directly. The
handset image has no such selector. The table describes modeled mux
states. No physical reset, mux retention or skip was measured.

The [BV2-30M catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_early_catalog.json)
reserves one fully attended operation after the revision 168 owner.
The per-boot decision supersedes the old cross-reset hold. Neither
an early bind nor a switch decision grants network or service access.
The [WLAN permit](S22PLUS_BV2_12H_ACTIVATION_H0_2026-12-18.md#reset-and-evidence)
is still durably consumed before reply. A spent permit never admits a
second network or service session. The predecessor closure and isolated
final-path archive parse remain unpinned. This H0 change supplies no
owner, grant, execution review, parser receipt or device operation.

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
| BOOT | `96a82a49a66620f3d411a20432b5920b67a44ef02279dd87b8242e26980c1be4` |
| AP | `56d27c6a39fc10948c41360ffc70b19dc69a91e6c5f6e43b6d95b0618cda221b` |
| Delivery | `d7b16e38299928c6bd44dfe15e30ecb83b6d8980d43ad75d5f6fa2c7a74c588d` |
| Qualification | `cd69af5505276b9eca024abfe68634fe021c781e34e231277aac07b73b81eca2` |
| Proposed revision 169 patch | `e70113997142ddf02baadb611982a78ab87f963035e155ad4ed1c0845711eb21` |

Private evidence is under `workspace/private/outputs/`. The build used
`BV2_ACM=1 BV2_EARLY=1`. The board, carrier, repeated builds, schedule
traces, refusals and sealed delivery are in `s22plus-bv2-early-perboot-board/`.
The delivery records the intended execution paths for private copies.
The original records retain their H0 source paths. The patch, four
projections, verifier, checks and redacted review are in
`s22plus-bv2-early-rev169-perboot-20261220/`.

Only `/init` differs in the provisioned archive from the revision 168
parent. The ACM kernel, DTB, read-only meter and station modules are
unchanged. The short board requests 61 acquisitions.
The two BOOT packages and AP archives matched. Loader checks passed
20 cases and 1,051 copies. QEMU accepted EL1 and EL2 and rejected EL3.
The final AP and three schedule fixtures matched across 109 members,
63 ELF objects and 50 resolved objects. Mapping the VM assertion source
path back to its original name reproduced the two schedule builds
byte for byte. Both RAM guards promoted once and rejected 21 cases each.

| ARM64 VM | Elapsed service (s) | Rows | HTTP / SSH / USB |
| --- | ---: | ---: | ---: |
| Binding | 305.115 | 11 | 6 / 6 / 2 |
| Real time | 1,805.091 | 61 | 31 / 31 / 7 |
| Milestone model at 40× | 1,080.222 | 1,441 | 721 / 721 / 145 |

The exact-layout VMs model the controller, switch and platform readiness,
use virtual station and NCM transports and power off in place of Download.
They retain the L1 filter and dynamic loader path. All three verified
shutdown. Only the model supplies a 12-hour schedule verdict. The host
requires authenticated disarm to label a complete feature trace
`HEALTHY_30M`. Android closure remains separate. Packet filtering, time
handling, missing loader, invalid rules and armed panel refusal were
checked separately.

The separate dummy_hcd fixtures under `s22plus-bv2-acm-early-20261219/`
used the virtual composite and an in-guest ACM reader. The normal
stream included guardian, observer, the later joint note and service.
The denied-permit case kept usb0 down. The missing-interpreter case
captured exec errno 2 before simulated Download. The first fixture
then failed a virtio write during poweroff. That trace remains rejected.
In the fresh missing-loader fixture the VM relay exits after forwarding
the full fatal chunk. PL011 still captures the subsequent guardian
request and return. All three fixtures used the same unchanged checker.
The handoff pins
the three traces in `console-evidence.json` and the switch comparison
in `mux-evidence.json`.

## Checks and review

All 526 tests passed under `python3 -m unittest` in each of the original
and projected contract views. These comprised 72 base v2, 99 cycle,
70 study, 113 terminal, 44 recovery, 17 LINK-02, 29 contract and
82 MAX77705 tests. The timer test previously excluded the entire guest
list from the gateway. The existing M4 host import also pins the route
decoder. The test now requires exactly that overlap and still excludes
the timer module and guest-only build inputs. No gateway code changed.

Python compilation, ARM64 file inspection, report links, Git diff and
scratch patch checks passed. The projection verified the delivery at its
intended paths. Preparation remains unavailable without the predecessor
closure and the final-path isolated archive parse.

Independent `~/.local/bin/oai` review returned **PASS_GO** for this H0
change and operator projection. Review was limited to permanent damage,
loss of both recoveries, scope departure, pin mismatch and internal
contradiction. The private handoff contains the redacted input and
verdict. No device authority or change to the revision 168 owner follows.
