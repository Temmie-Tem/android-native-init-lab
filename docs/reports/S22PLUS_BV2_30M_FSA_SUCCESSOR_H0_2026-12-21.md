# FYG8 BV2-30M FSA diagnostic successor · 2026-12-21

Offline qualification for a proposed revision 170. Revision 169 closed
healthy after original BOOT recovery, with scientific NO_PROOF. The
[early return diagnosis](S22PLUS_BV2_30M_EARLY_ACM_FAILURE_H0_2026-12-21.md)
remains a hypothesis. A later authenticated observation can test whether
the older aggregate would have refused under the new boot's conditions.

## Exact delta

The [board overlay](../../workspace/public/src/platform/base_v2/acm_early/build_early.py)
specializes the retained donor for this profile. The only changed member
of the 109-entry archive is static ARM64 PID1. Kernel, DTB, panel,
watchdog, network services, filtering, transport and identity slots match
the predecessor. Both mechanically unclassified modules, brcmfmac and
pc_service_power, retain their exact earlier bytes.

* [Three reads](../../workspace/public/src/platform/base_v2/acm_early/diagnostic.inc)
  at FSA4480 registers 0x00, 0x04 and 0x05 set unsigned mask bits 0, 1
  and 2. Each failure still increments total I/O errors. Required reads
  count independently at source. No subtraction, bus retry or new wait.
* The [PID1 decision](../../workspace/public/src/platform/base_v2/acm_early/early.inc)
  freezes required BEGIN errors and the old aggregate veto before later
  samples. Preserve the single composite bind, one initial CONTROL1_R,
  COM_USB skip at either read, OPEN dwell and fresh checks, and at most
  one CONTROL1_W per boot. Uncertain write or mandatory refusal still
  requests immediate guardian return. A refused boot can end before
  either transport exists. It supplies no authenticated failure packet.
* The [station decoder](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py)
  verifies the signature on the original 832 bytes. Only the selected
  BV2-30M profile decodes the extension. It checks the mask, failed
  samples, event history, counts and decision against the common gate.
  It checks the same authenticated WLAN boot and time before station
  acknowledgment and again during evidence replay. Device usb0 stays
  down until BV2ALLOW. No diagnostic grants service.

| Signed route offsets | Meaning |
| --- | --- |
| 22–25, 33 | FSA failure mask and samples, cumulative I/O count including later observations |
| 26–27 | First error (0 none, 1–3 FSA in register order on admitted paths), required BEGIN read failures (must be zero) |
| 56–59 | Little-endian BOOTTIME ms at first failure, or at the end of the clean initial checks |
| 60–63 | BEGIN CONTROL1 status, decision (1 initial skip, 2 fresh skip, 3 write), prior aggregate veto bit and tag 170 |

## Evidence

Private outputs are under `workspace/private/outputs/` in
`s22plus-bv2-early-fsa-board/` and `s22plus-bv2-early-rev170-20261221/`.
The latter holds the unapplied patch, projections, verifier, review,
test logs and bundle. All checks used host artifacts or simulations.

| Artifact | SHA-256 |
| --- | --- |
| BOOT | `4f27fbdfa5e07386d39666a33a0a21fc38622de35dc80202d9605b11944c0538` |
| AP | `e5b6ac688535fd6e1143e6f581a12d52d382aff6b00979fc6cfe08d741333459` |
| Delivery | `de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648` |
| Operator patch | `8d06c807d47ad2894b1d5aaa5af00af96c8b7c4092112066b03dc1c77bf3d067` |

Two board builds and both package copies matched. Each full schedule's
VM archive reproduced exactly. The loader passed 20 cases and 1,051
aligned copies, entered at EL1 and EL2 and rejected EL3. The embedded
archive passed the ELF walk with 63 objects including 13 modules and
50 resolved non-module objects. Both RAM guardian tests promoted once
and rejected 21 cases each. Filter and network checks, missing interpreter,
invalid rules and armed panel refusal passed.

| Qualified schedule | Observed service seconds | Samples | HTTP / SSH / USB | Kicks |
| --- | ---: | ---: | ---: | ---: |
| 1,800 s real time | 1805.099 | 61 | 31 / 31 / 7 | 362 |
| 43,200 s at 40× | 1080.226 | 1,441 | 721 / 721 / 145 | 8,643 |

The first accelerated attempt (`full02`) stopped armed at row 698.
The independent guardian reported a simulated CPU age of 2,200 ms
against 2,000 ms, equivalent to 55 ms against 50 ms on the accelerated
clock. The reason for the lag is unknown. The raw trace is retained.
The accepted comparison (`full03`) used the same archive, clock and thresholds.
No handset timing or reliability inference follows.

The VM now signs the generated gate receipt instead of a synthetic
empty adapter record. Each full run reported three FSA errors, first
at 0x00, zero required errors, successful CONTROL1_R, one write and
the old veto set. The separate 300 s binding trial verified 11 rows.
On the real-time archive the initial boot wrote once. With its WLAN
permit already consumed, a fresh RAM boot retaining COM_USB skipped
and a fresh boot with OPEN restored wrote once. Both re-entries were
denied before service and returned unarmed with zero rows.

The separate dummy-controller VM captured the guardian and observer
notes and the mask, decision and old veto at the 15 s snapshot. It
received 8,859 bytes on normal startup, 8,381 on missing interpreter
and 8,617 on permit denial. These simulated reads cannot establish
physical enumeration or chip behavior.

The [gate tests](../../tests/test_s22plus_base_v2_acm_early.py) inject
each required transaction failure through write acknowledgment with
each of eight FSA masks, including clean controls, both skip paths,
attempt limits and spent re-entry. [Signed receipt tests](../../tests/test_s22plus_base_v2_delivery.py)
reject corrupted or contradictory evidence and mismatched boot or
time before GO. All 570 offline tests passed under
`python3 -m unittest` in each contract view, including the prior eight
suite groups and the early station and registration regressions.

## Handoff

Independent `oai` review (gpt-6.3-astra) returned **PASS_GO** on
the de-identified policy summary and digest-equivalence table. The
review covered permanent damage, loss of both recovery paths, scope,
pin mismatches and internal contradictions. I checked the actual bytes
and projected policy locally. No private evidence, identifiers, keys
or raw device data went to the reviewer. See `review-input.txt` and
`oai-blockers/verdict.txt` in the private handoff.

The [fresh catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_fsa_catalog.json)
reserves one attended 1,800 s authenticated service check in a 5,100 s
grant. No device action, activation, new permit issuance or predecessor
replay occurred. Preserve the separate 12 h milestone. L3 remains
inactive. Execution still requires operator adoption, the exact healthy
closure paired with the isolated archive parse at the final path,
current execution and terminal reviews, readiness and a fresh attended
grant. Do not reuse a prior receipt or run.
