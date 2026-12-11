# S22+ W12 r2 preflight, December 12

The operator selected the attended watchdog qualification on SM-S906N / g0q / FYG8. The v143 terminal reported a connected worker, a saved approval, no open grant and an undispatched W12 r2 task. The only new device observation was the fixed foreground D0 readiness attempt. Current Android health is unverified. No device control or partition transfer occurred.

## Independent scope review

At source revision `6c528bb752`, [common revision 135](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#s22-watchdog-auto-recovery-qualification) permits W12 and W3 once each and specifies one authenticated switch request per boot. The [first W12 closure](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261208-1/task-1/closed.json) records one candidate transfer, one original BOOT transfer, NO_PROOF and healthy Android. Its SHA-256 is `882b88415a342db21e6d62543f30a24d72e937dac66f3129fb72831d221e3754`.

The r2 [W12 coordinator](../../workspace/public/src/mainline/s22plus_wdt_h0/handset/w12_init.c) and [W3 coordinator](../../workspace/public/src/mainline/s22plus_wdt_h0/handset/w3_init.c) can issue a fresh authenticated request after a communications error. The host still consumes the switch permit once. Independent H0 review found the request count and the second W12 transfer outside the adopted scope. The December 9 implementation review qualifies those bytes under its stated assumptions. The common revision last changed at `1f267a4d7b`.

## Readiness incident

The [second readiness attempt](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261209-1/terminal-tool-readiness-v1/attempt-00002-f9e085ed40e8409dadd36fdc5e86ee65/result.json) exited 1. The first health capture retained the local ADB daemon startup messages on stderr. The strict raw validator rejected that capture before a complete handset health record existed. A subsequent fixed read request returned `native journal chain differs` before dispatch.

The first two rows in the [original task journal](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261209-1/task-1/journal) belong to the December 9 host boot. The December 12 readiness start was published after a host reboot. Both previous-file pins validate. The third row's boot-relative time is lower than the second row's, which violates the [journal reader's monotonicity check](../../workspace/public/src/scripts/revalidation/s22plus_native_records_v3.py). The append path checked the existing rows before publishing its new timestamp. Preserve all three rows and the raw failure. The original task has no recovery operation to perform.

## Proposed successor scope

Use a separately reviewed common amendment for one prospective attended W12 successor bound to the consumed W12 closure above. Name the exact W12 and W3 r2 request behavior, including the 105-second deadline for starting attempts, the three-second receive timeout, the one-second delay after a transport error and immediate termination on an authenticated denial. Keep one durable switch permit and one experiment permit, the existing return and health checks, and the separate W3 predecessor and grant. The original W12 stays consumed.

After adoption, bind the changed authority and predecessor to a new prepared task with its own evidence directory and exact approval. Use the fixed D0 to establish fresh same-host health. The old journal and approval remain with their original task. For future preflight handling, the append path can reject a regressing boot clock before publication. A two-host-boot fixture can verify that an attempted append preserves all prior rows. This report records a proposal only.
