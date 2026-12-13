# S22+ FYG8 first remote SESSION and deep idle repeat

## Scope and inputs

The operator requested one trial through the restarted approved worker. The prior [matched idle pair](S22PLUS_SESSION_IDLE_2026-12-14.md#handset-observations) supplies the reference. A fresh candidate kept the same kernel, DTB, modules, panel operation, service and deep-idle owner. This isolates the changed host launch path and checks whether all eight CPUs enter state 1 again. The candidate has fresh credential material, a new AP digest and a separate registration. No change was made to the operator grant or runbook.

The existing chat exposed eight cached tool names. A fresh stdio session using the configured [MCP transport](../../workspace/public/src/scripts/host_tools/s22plus_approved_terminal_persistent_v1.py) advertised nine tools, version 2.3.0, including `run_autonomous_candidate`. Both bridge observations matched the [v160 review](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v160_review.json) and its loaded worker sources. A connected worker supplies no device authority. The [one-candidate protocol](../operations/S22PLUS_APPROVED_TERMINAL_PERSISTENT_V1.md#one-prepared-autonomous-candidate) requires an already prepared task and the current authority checks.

## Offline verification

The AP was reproduced byte for byte. The [independent review](../../workspace/private/outputs/s22plus-session-idle-h0-20261214-5/denylist-review.json) matched 33 inputs. Only the candidate summary and inspection facts changed from the preceding deep run. All four mechanical and eight independently reviewed classes passed. The [ARM64 matrix](../../workspace/private/outputs/s22plus-session-idle-h0-20261214-5/vm/check.json) covered seven error paths and a normal service case. The latter verified SSH, HTTP, read-only release and watchdog disarm over an 82.241 s service window. Idle and battery readings in the VM were modeled. The isolated Odin parser accepted only the exact AP with zero device actions.

## First request and lifetime correction

At 02:49:09 KST v160 accepted the [first request](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-6/terminal-tool-autonomous-v1/intent.json). The initial read-only check had seven valid rooted health observations, LOW, and 26.9 °C. The backend [stopped](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-6/terminal-tool-autonomous-v1/result.json) during the cycle readiness step with `can't register atexit after shutdown`. This was before the per-task approval, operation grant, dispatch or BOOT transfer. The consumed outer request and its records were preserved. The daily count stayed at five.

A fresh interpreter test reproduced the error when the remote result owner tried a lazy import after the response had gone out. A non-daemon thread alone let interpreter shutdown begin too soon. [The backend](../../workspace/public/src/scripts/host_tools/s22plus_approved_terminal_tasks_v1.py) now closes the RPC output and joins the autonomous owner before returning from the request handler. The same test passed. Independent review of patch `3e2bf56e174f32bd1b9330013463b1859f6ad23ac72247a9313c6f6154b49a75` returned PASS_GO including a disconnected-client check. [v161](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v161_review.json) changed one of 239 backend sources. Both resident pins and the 149-source session receipt are unchanged. The existing worker reported v161 without a second restart.

## Fresh candidate

The 368-test host regression passed. A new owner was prepared against the preceding healthy deep-idle closure. It used separate keys, binding and AP, keeping the same service, kernel and DTB. The operator approved automated review of the replacement. The new [review](../../workspace/private/outputs/s22plus-session-idle-h0-20261214-6/denylist-review.json) matched all 33 staged hashes. The seven failure paths and the normal ARM64 VM passed again. A fresh [qualification](../../workspace/private/outputs/s22plus-session-idle-h0-20261214-6/cycle-qualify/attempt-0001.json) confirmed 82.230 s of service, then verified the isolated Odin and seal bindings.

The new readiness recorded seven healthy captures at 26.5 °C and LOW. The [remote intent](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-7/terminal-tool-autonomous-v1/intent.json) at 02:58:41 and [dispatch intent](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-7/terminal-tool-dispatch-v1/intent.json) at 02:58:56 named the same task and the v161 review. The request used the existing grant and active lease generation. No operator terminal command or new grant was required for this dispatch.

## Handset result

The [v161 response record](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-7/terminal-tool-autonomous-v1/result.json) and [original healthy closure](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-7/task-1/closed.json) identify one normal run. The final preflight measured 26.6 °C with LOW. From 02:58:57 to 03:02:57 KST (239.788 s), the phone accepted one candidate transfer, one permit and 27 progress acknowledgements. All four panel packets completed. Screen appearance was unobserved. After CPU state restoration and per-core scheduling checks the watchdog disarmed. The phone reached Download automatically and the host restored the original BOOT once. All seven rooted health captures passed on a new boot with matching boot, vendor_boot, dtbo and recovery digests. Verification rederived the observation and checked 683 raw captures. No continuation, recovery request or manual host step followed dispatch. This exercised normal return only. The lease was released with no open effect. Six consecutive handset dispatches have now returned normally.

## Repeated CPU idle observation

Both records use state 1 time divided by the sum of the eight CPU observation windows. The decoder verified successful entries and positive time on every CPU, both sample witnesses, and restoration. The [repeat record](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-7/task-1/operation-0001/io-mainline-evidence/watchdog/idle.json) and [prior record](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-5/task-1/operation-0001/io-mainline-evidence/watchdog/idle.json) were decoded again.

| Run | Span | CPUs | State 1 time | Entries | Rejections | Battery °C | Net battery mA |
|---|---:|---:|---:|---:|---:|---|---|
| Prior deep | 60.435 s | 8/8 | 99.202% | 1144 | 34 | 29.5 → 29.5 | +384.4 → +325.0 |
| Remote deep | 60.267 s | 8/8 | 99.187% | 1459 | 24 | 27.8 → 28.0 | +383.6 → +371.1 |

| CPU | Earlier entries | Remote entries | Earlier rejects | Remote rejects | Earlier share | Remote share |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 290 | 237 | 7 | 14 | 97.619% | 98.630% |
| 1 | 207 | 157 | 0 | 0 | 99.755% | 99.802% |
| 2 | 216 | 220 | 3 | 0 | 98.685% | 98.925% |
| 3 | 122 | 1 | 0 | 0 | 98.928% | 99.999% |
| 4 | 248 | 259 | 24 | 6 | 98.764% | 99.088% |
| 5 | 28 | 149 | 0 | 4 | 99.954% | 99.851% |
| 6 | 31 | 229 | 0 | 0 | 99.969% | 97.751% |
| 7 | 2 | 207 | 0 | 0 | 99.941% | 99.451% |

The pooled difference was −0.015 percentage points. Rejections were most frequent on CPU 4 in the prior run and CPU 0 in the repeat. Two observations with different starting temperatures cannot establish a systematic improvement, a fixed faulty CPU, physical rail shutdown or power savings. The battery currents are endpoint readings under USB power.
