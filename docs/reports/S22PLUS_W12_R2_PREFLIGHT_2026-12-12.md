# S22+ W12 r2 preflight, December 12

The operator selected the attended watchdog qualification on SM-S906N / g0q / FYG8. The v143 terminal reported a connected worker, a saved approval, no open grant and an undispatched W12 r2 task. The only new device observation was the fixed foreground D0 readiness attempt. Android health was unverified at the end of that attempt. No device control or partition transfer occurred.

## Independent scope review

At source revision `6c528bb752`, [common revision 135](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#s22-watchdog-auto-recovery-qualification) permits W12 and W3 once each and specifies one authenticated switch request per boot. The [first W12 closure](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261208-1/task-1/closed.json) records one candidate transfer, one original BOOT transfer, NO_PROOF and healthy Android. Its SHA-256 is `882b88415a342db21e6d62543f30a24d72e937dac66f3129fb72831d221e3754`.

The r2 [W12 coordinator](../../workspace/public/src/mainline/s22plus_wdt_h0/handset/w12_init.c) and [W3 coordinator](../../workspace/public/src/mainline/s22plus_wdt_h0/handset/w3_init.c) can issue a fresh authenticated request after a communications error. The host still consumes the switch permit once. Independent H0 review found the request count and the second W12 transfer outside the adopted scope. The December 9 implementation review qualifies those bytes under its stated assumptions. The common revision last changed at `1f267a4d7b`.

## Readiness incident

The [second readiness attempt](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261209-1/terminal-tool-readiness-v1/attempt-00002-f9e085ed40e8409dadd36fdc5e86ee65/result.json) exited 1. The first health capture retained the local ADB daemon startup messages on stderr. The strict raw validator rejected that capture before a complete handset health record existed. A subsequent fixed read request returned `native journal chain differs` before dispatch.

The first two rows in the [original task journal](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261209-1/task-1/journal) belong to the December 9 host boot. The December 12 readiness start was published after a host reboot. Both previous-file pins validate. The third row's boot-relative time is lower than the second row's, which violates the [journal reader's monotonicity check](../../workspace/public/src/scripts/revalidation/s22plus_native_records_v3.py). The append path checked the existing rows before publishing its new timestamp. Preserve all three rows and the raw failure. The original task has no recovery operation to perform.

## Proposed successor scope

Use a separately reviewed common amendment for one prospective attended W12 successor bound to the consumed W12 closure above. Name the exact W12 and W3 r2 request behavior, including the 105-second deadline for starting attempts, the three-second receive timeout, the one-second delay after a transport error and immediate termination on an authenticated denial. Keep one durable switch permit and one experiment permit, the existing return and health checks, and the separate W3 predecessor and grant. The original W12 stays consumed.

After adoption, bind the changed authority and predecessor to a new prepared task with its own evidence directory and exact approval. Use the fixed D0 to establish fresh same-host health. The old journal and approval remain with their original task. For future preflight handling, the append path can reject a regressing boot clock before publication. A two-host-boot fixture can verify that an attempted append preserves all prior rows. This report records a proposal only.


## Revision 136 adoption and new readiness

On December 12 the operator requested independent review of one prospective W12 and a new health observation after adoption. The [common amendment](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r2-successor) and the target contract enroll only the W12 r2 successor. Independent Codex review returned PASS_GO with zero findings for the five-file patch against `6dd367d7b6`, SHA-256 `165a32d45af83e572ea5627efbadfe0c7203edf9580bab5fb5aa59f166be017a`, including the unchanged-membership W12 capability and terminal v144 receipt updates. The common-details SHA-256 is `68be70870007e1855aaeaee9cee039eb67b3f0baf44ebc3b13d769e52c6fe217`. Historical W12 and v143 evidence remain at their original revisions.

The new delivery changes only its predecessor receipt. Offline validation rechecked the retained AP, BOOT archive member, Odin qualification, credential inputs, QEMU evidence and the first W12's rooted Android closure. The owner rejected the old preparation directory and the display trial as predecessor. All 23 watchdog owner tests and 19 mainline terminal tests passed. The compiled candidate is unchanged.

The connected terminal worker selected v144. The new [task journal](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261212-1/task-1/journal) contains only readiness start and completion. The same-host [readiness result](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261212-1/task-1/ready-41bd01a6221e46e691695c218bf0c301/ready.json) passed fresh raw revalidation of seven original-Android health captures and confirmed rooted FYG8 health. It recorded zero device controls and zero transfers. At the end of this observation the successor had no saved approval, opened grant or F1 dispatch. A later grant requires a same-host health observation within its 300-second freshness window.

## Attended W12 r2 result and recovery

The operator returned the exact one-operation approval. A fresh D0 passed seven health captures. The owner transferred the qualified candidate once, completing at grant +17.90 s. The Wi-Fi listener stopped before binding its socket because the qualified host interface name existed with a different kernel interface index. The watchdog image falls outside the LAN-service branch in `host_ready`. As a result, the grant checks passed without exercising the comparison that later stopped collection. The owner issued zero switch permits, zero TLS experiment permits and recorded zero keepalives. The scientific result is NO_PROOF.

The automatic Download observer stopped with `OdinMeasuredEvidenceFailure` before any original-A transfer intent. Passive observation subsequently found the exact Samsung Download identity on the bound source lane. The stopped owner's recovery completed its single original-A transfer at +132.52 s. All seven raw captures revalidated as healthy rooted FYG8 at +187.33 s. The original owner closed ANDROID_CLOSED_HEALTHY. Automatic recovery remains unproved. The [closed result](../../workspace/private/outputs/s22plus-wdt-attended-h0-20261212-1/task-1/closed.json) binds the raw index, timeline, journal tail and source snapshot.

Both W12 runs are consumed. W3 still lacks its successful predecessor. The next H0 correction should validate the exact Wi-Fi binding used by the watchdog collector before candidate transfer and test a changed host interface index. Any future physical successor requires its own applicable scope.

## W12 host Wi-Fi preflight correction

The W12 readiness and operation preflights now read the reviewed delivery and require the PC interface name to resolve to its recorded ifindex. The Android departure and candidate launch checks repeat the live lookup, including the final guard before spawning Odin. The collector keeps the same name/index check when opening its Wi-Fi listener. This advances detection of the December 12 peer-link mismatch. Its scope is W12. Revisit the preflight if a separately reviewed collector replaces the fixed peer-interface binding, and retire this comparison only when the successor proves the replacement identity at collection and before transfer.

A host-only check ran the updated readiness function with the actual consumed W12 task, its sealed delivery and the current PC interface mapping. It stopped on the changed index before network setup. A separate regression test used a sealed fixture and a local executable that records launches. The changed index produced zero launches and no candidate launch record. The matching index produced one fixture launch. With the Wi-Fi interface missing, W12 readiness refused while the original-A fixture still completed. The 18 adapter tests, 23 watchdog owner tests and 19 mainline terminal tests passed, as did Python compilation and the diff check.

Independent H0 review returned PASS_GO with zero findings on the five-file code/test patch against `3b7277a07b`, SHA-256 `4fd659d0a4e646da5f1f4a3d97245d70060668d6dd8b19143f165115b2f9cbb9`. Review repeated the 41 adapter and watchdog tests. The correction is on `codex/s22plus-w12-wifi-preflight`. The original owner, evidence, v144 review and both consumed runs retain their prior bindings.
