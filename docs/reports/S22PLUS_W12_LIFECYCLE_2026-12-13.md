# S22+ FYG8 W12 lifecycle trial, December 13

## Scope

The [prior snapshot](S22PLUS_W12_GUEST_SNAPSHOT_2026-12-13.md#attended-guest-snapshot-result) measured eight matching FYG8 guest UIDs and eight disabled responses. Its operation is consumed. A separate one-operation W12 candidate tests whether the existing driver can start a 32-second timer, accept 14 acknowledged keepalives, and leave the timer disabled after a magic close and 33 seconds without pings. It never induces a stall. A successful result would leave W3 and any unattended session pending separate qualification.

The [registrar](../../workspace/public/src/mainline/s22plus_wdt_h0/g0q_wdt_lifecycle.c) repeats both CPU passes under the hotplug read lock. The board, release, PSCI method and SMCCC state must match the measured case. No STATUS is allowed before all eight UIDs match. Registration requires both masks complete with zero return and flags on every CPU. The host and coordinator require the new WREG2 record and both masks. The registrar has three fixed kernel-wrapper call sites for UID, pre-registration STATUS and gated STATUS after registration. The existing r5 driver remains byte-identical. [Qualification](../../workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/w12/qualification.json)

## Driver and time checks

The driver issues a stop during probe, before device registration. It makes another stop request as part of starting the timer. The coordinator checks disabled state before driver load and again before opening. A nonempty magic write causes Linux watchdog_write to issue an additional keepalive before release. This is distinct from the 14 scheduled KEEPALIVE ioctls. All exits after open attempt the magic write and close. A success requires each ping's enabled status with only an accepted flag combination, age and time through the sample under 1000 ms, and the interval from prior ping or open under 15000 ms. The last two samples must both be disabled with at least 33000 ms between them.

The [offline firmware replay](../../workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/replay.json) used the FYG8 image, the selected ARM64 driver fragments, a synthetic timer and a shared object. Two construction paths and fixed or rotating virtual CPUs gave four complete cycles. The expected already-disabled stop response left status disabled. Each cycle gave 14 successful pings with active flags 0x80000001, a modeled magic-write ping and disabled state immediately and at virtual +33 s. This tests the shared-object assumption. Physical timer behavior and object sharing remain unverified.

## Offline tests

| Check | Evidence |
| --- | --- |
| ABI and artifacts | Matching kernel configuration and symbols, disassembly of the registrar, duplicate builds of module, init and relay, matching dual BOOT packages, isolated Odin parse, 20 loader and three entry cases and six station controls. Only init, reg.ko and the five fresh credential or binding entries changed relative to r5. |
| CPU and status semantics | [26 QEMU cases](../../workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/vm/results.log) with no handset, disk or NIC. Three positive runs completed 42 records each in about 98 seconds. Negative cases included missing CPU or object, last UID mismatch, nonzero flags, wrong board, HVC, missing driver, lost acknowledgement, stale status and unsafe post-close states. The real module refused the virtual board. Positive runs used a virtual service and virtual driver binding. |
| I/O, wire and persistence | [25 captured-stream trials](../../workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/vm/relay.json) used the shipped ARM64 relay and the new host verifier over isolated mutual TLS. Three passed, 21 ended without completion, and an injected stale sample withheld the next step. [11 timed trials](../../workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/vm/live.json) paired simulated device calls with the actual coordinator loop and TLS path. The successful trial included all 14 steps and the full dwell. Every simulated successful open led to a magic write and close attempt, including negative paths. |
| Recovery and scope | Retain the same LAN and USB route, two durable permits, step acknowledgements, guardian and original-A return with fresh rooted health. Display, media, installed tree and W3 are outside this operation. The operator remains present for physical Download recovery. A pending reset can interrupt the original BOOT transfer. No candidate replay. |

## Review and preflight

Independent review of patch b6e70660c4a2d759a082e5fd81e29b1cecf0b30d365fe2f589c4441d6507653a returned PASS_GO without findings. The 156 W12 and 238 terminal source records matched after adoption. [Six host suites](../../workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/tests.log) passed 224 tests. The fixed D0 profile verified seven captures with zero controls and transfers. The [one-operation task](../../workspace/private/outputs/s22plus-wdt-lifecycle-attended-h0-20261213-1/task-1/proposal.json) binds the exact BOOT and its fresh credentials. Only the specific 2100-second attended approval can authorize it.
