# S22+ FYG8 BV2-12H ACM successor · H0 · 19 December 2026

**Sealed, pending adoption.** One prospective attended operation on
`SM-S906N/g0q/S906NKSS7FYG8`, with the 46,500 s grant, 43,200 s service
schedule, first 1,800 s attended and reserved original-A return unchanged.
The owner is `s22plus-bv2-acm-12h-attended-h0-20261219-1`. No owner
directory, task, approval, transport action or live receipt was created.

| Artifact | SHA-256 |
| --- | --- |
| BOOT | `d331951b71a314661a2d8d63c9f88e55aff534921231bd9d7ff79542f40d527a` |
| AP | `c42051835d2449cda5b84234eee19802681fab794427430b9ecf1085c7dfc9d2` |
| H0 delivery | `f958e62ecc4a9d5f9e1aa12180c59fbf3d7e9d07f687cb55016be817dbe44743` |
| Qualification | `440aa62968c90f217ede81ac45dc7309b9a86afa6c2b1dbd3db8f8f3d4fe2100` |
| Proposed revision 168 patch | `2645100ec834c20d91fa2880f64679fd3e55c98b50ed8c3cc5a903563f6d4b91` |

The build used `BV2_ACM=1` on the ACM worktree at `ee62120131` plus
this change. Private evidence is under `workspace/private/outputs/`.
The board, carrier, raw VM trials and delivery are in
`s22plus-bv2-acm-12h-board/{board01,carrier,qualification,sealed}`.
The projected contracts, `activation-rev168.patch`, verifier, test logs,
review and handoff instructions are in `s22plus-bv2-acm-rev168-20261219/`.
Retain these H0 originals. Staged copies in `sealed/` bind their future
execution paths. The live checkout was read only.

## Evidence and past-failure checks

**ARTIFACT.** The [ACM overlay](S22PLUS_BASE_V2_ACM_CONSOLE_H0_2026-12-19.md)
adds ttyGS0 before the still-primary tty0, the optional ACM function after
NCM, and fixed PID1 notes. Starting from the [repaired BV21 image](S22PLUS_BV2_12H_ACTIVATION_H0_2026-12-18.md),
substituting only `/init` reproduces the entire provisioned archive. The
kernel changes only the two console settings. The board and two schedule
builds reproduced exactly. Both BOOT packages and both single-member APs
matched. The loader passed 20 cases and 1,051 copy cases. QEMU accepted
EL1 and EL2 and rejected EL3. The final AP and all four VM fixtures matched
the board layout across 109 members, 63 ELF objects and 50 resolved objects.
The mechanical checks passed. The two modules outside the allowlist,
brcmfmac and pc_service_power, match the previous image byte for byte.

**WIRE and SEMANTIC.** WLAN permission, the second readiness check,
UDC bind and the single COM_USB transaction retain their order. The host
starts the optional read-only collector after route permission. The raw
log and `station/acm/result.json` are private diagnostics. An open failure,
absence, silence or lost stream supplies no authenticated evidence and
cannot suppress a primary failure. Host tests use pipes and synthetic
identities. Real composite enumeration, physical recovery and visibility
before enumeration remain unproved.

| ARM64 trial | Elapsed seconds | Samples | HTTP / SSH / pulls |
| --- | ---: | ---: | ---: |
| binding01 | 305.103 | 11 | 6 / 6 / 2 |
| realtime01 | 1,805.090 | 61 | 31 / 31 / 7 |
| full02, 40× | 1,080.231 | 1,441 | 721 / 721 / 145 |

All three verified shutdown. Only the model produced `HEALTHY_12H`.
The earlier `full01` trace stopped at modeled second 21,000. Samples
696–698 spanned 817 and 683 ms against a 750 ms target, exceeding
the scaled tolerance. The identical fixture passed in a fresh isolated
namespace with competing jobs reduced. The cause of the skew is unproved.
Both RAM guards promoted once and refused 21 cases. The spent route,
panel error, missing interpreter and invalid filter refused as expected.
The isolated packet and time checks passed.

**ROUTE.** The existing BV2-12H study selects only the ACM successor.
The revision 167 catalog remains intact. Its exact task binds the parent
while it is open. Both `previous` and `parse` remain null. After healthy
closure, stage the sealed files at the execution paths, obtain the
separate isolated parser receipt for this AP and pin both digests in the
reviewed catalog. No Odin invocation was permitted here. Refresh the
execution, SESSION V1 and persistent terminal receipts for the integrated
revision and final catalog. Keep foreground health, recovery, attendance
and exact grant checks. The three tracked contracts remain at revision 167.

## Validation and review

With the original files and again with the projected policy, all
434 tests passed under `python3 -m unittest` with read-only historical
fixtures. Each sweep covered 62 base v2, 99 cycle, 70 studies, 113
terminal, 44 recovery, 17 LINK-02 and 29 contract cases. The projection
also verified the staged artifacts at their intended paths, the new
observer inventory and refusal before registration. The verifier
checked both Git apply modes and reproduced the projected bytes in a
scratch directory. Python compilation and `git diff --check` passed.

The first independent review held B1. The authenticated owner could
stall on optional module startup or a failed diagnostic's error log.
Both now run in a separate worker with no startup handshake or join.
Fixtures blocked each operation through primary arrival, STOP and cleanup,
then verified cancellation before late collection. Resealing changed
only the two observer pins in qualification. The initial H0 seal is
retained separately under `held-b1/` and is excluded from the catalog.
N1 added counts of opens and disconnects. N2 remains a limitation.
Finalization is best effort. Missing or partial results mean unavailable
diagnostics. Never infer silence, health or failure from them.

The confirming independent `oai` review returned **PASS_GO** for H0,
closed B1 and accepted the finalization limitation. Its redacted inputs
and verdict are private under the handoff directory, with the initial
review in `round1/`. This result grants no execution authority.
