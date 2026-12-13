# S22+ OLED shutdown under the session watchdog, December 14

## Scope

The [first unattended base](S22PLUS_SESSION_FIRST_PREFLIGHT_2026-12-14.md#first-handset-result) established the normal return path. The [December 8 r4 result](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-08.md) established a DSI0 drain and four completed transfers. The outstanding question is whether that sequence blanks the boot display and whether a service and a clean return can follow it on repeat boots.

Both candidates leave the inherited boot image unchanged until the single panel attempt. There are no new framebuffer writes, brightness commands, reset sequences or rail changes. They use the original r4 module with SHA-256 `b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6`. The 30 and 45 second intervals refer to the minimum installed-service window. They do not bound the time the display is dark. Each candidate has a separate BOOT binding and credentials.

## Evidence before device access

Commit 60138f8673 adds a single opt-in report after the first active watchdog check and before storage admission. The coordinator reports the bounded, cached result to its existing TLS peer. The observation has no control reply. The [owner](../../workspace/public/src/mainline/s22plus_wdt_h0/watchdog_owner.py) checks the current session context and pins the report between progress acknowledgements zero and one. The [r4 decoder](../../workspace/public/src/mainline/s22plus_root_handoff_h0/panel_off.py) distinguishes a completed drain and packets from a skip, abort or load error. A service completion and a watchdog disarm alone cannot show the panel result. Physical appearance requires a separate observation.

- The four commands and their delays matched all 143 HS shutdown tables in the retained FYG8 extraction. The source headers matched r4.
- The actual watchdog kernel under ARM64 QEMU refused the production module on the virtual board as expected. The synthetic register model passed all 65 cases. It does not model emitted light.
- Both candidates passed eight VM cases each. The positive guests verified HTTP, SSH, read-only release and watchdog disarm after windows of 30.089 and 45.138 seconds. The seven negative cases per candidate did not produce a completion.
- Both AP archives reproduced byte-for-byte on a second packaging pass. The loader, exception-level and isolated Odin checks passed. The 347 host tests passed and the previous baseline evidence rederived unchanged.
- Independent host review returned PASS_GO for patch `a0bb524d4c7fac24a4919f83a7285e8f0c389304d405bad213c2697962640908`. The 149-source session receipt changed only the watchdog observer. [Terminal v158](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v158_review.json) updated the observer and the session receipt with both worker pins unchanged.

## Independent candidate reviews and qualifications

The [30 second package](../../workspace/private/outputs/s22plus-session-oled-h0-20261214-1/cycle-qualify/attempt-0001.json) passed the four mechanical checks and the eight independently reviewed classes. The fresh VM confirmation recorded 30.085 seconds of service. The [45 second package](../../workspace/private/outputs/s22plus-session-oled-h0-20261214-2/cycle-qualify/attempt-0001.json) passed the same checks and recorded 45.110 seconds. Its first reviewer process exited 143 without a verdict. The successful independent retry used the same 26 staged inputs. All reviewed input hashes matched, both VM confirmations verified read-only release and watchdog disarm, and both isolated Odin and BOOT seal bindings passed.

The 30 second candidate was prepared against the first closed base. Its named readiness recorded seven original rooted health captures, LOW and 25.6 °C on the same boot. The second candidate was registered only after the preceding run closed healthy. The standard cycle rechecks the last original health and session precondition before departure. The initial operator action starts the ordinary terminal loop. Neither a new operator grant nor a manual approval is created by the loop.

## Panel observation

| Minimum installed service | Local time of panel record (KST) | Drain | Completed packets | Watchdog progress | Operator observation |
|---|---|---|---|---|---|
| 30 s | 01:21:59 | 2.598 ms, one poll | 4 of 4 | 16 | Unobserved |
| 45 s | 01:25:49 | 2.538 ms, one poll | 4 of 4 | 19 | Screen dark during the run |

Both r4 records decoded as `DONE`. INTF1 autorefresh changed from `0x80000002` to `0x00000002`, the drained DSI status was zero, and neither run reported a packet timeout or ACK error. [First raw panel record](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-2/task-1/operation-0001/io-mainline-evidence/watchdog/panel-r4.json) · [Second raw panel record](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-3/task-1/operation-0001/io-mainline-evidence/watchdog/panel-r4.json)

The operator reported seeing the dark screen during the second experiment. At 01:26:57 the same owner was still active with 14 progress acknowledgements. The second disarm followed at 01:27:21. This rules out mistaking the subsequent reboot for the observed dark interval. The first screen was not observed. This is direct visual evidence at one point in the second service run. Neither continuous darkness over the entire interval nor electrical isolation of the panel supply was measured. No test pattern or new framebuffer rendering was attempted.

## Physical service and recovery

One ordinary-terminal invocation launched both candidates in order. Each automatic task was marked `attended=false`. The second registration named the first healthy closure by digest. The first registration named the closed base. Both final preflights checked LOW, seven original health captures and temperature on the readiness boot.

| Run | Preflight | Grant to healthy close (KST) | Panel report to disarm | Raw captures rechecked |
|---|---|---|---|---|
| [30 s](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-2/task-1/closed.json) | 25.5 °C | 01:20:51–01:24:30, 218.570 s | 77.172 s | 601 |
| [45 s](../../workspace/private/outputs/s22plus-autonomous-run-h0-20261214-3/task-1/closed.json) | 29.2 °C | 01:24:53–01:28:28, 215.294 s | 91.795 s | 565 |

Both owners recorded `AUTHENTICATED_SESSION_CANDIDATE` and `DISARMED`. Each consumed one experiment permit, then returned through observed Download with one candidate and one original BOOT transfer. The sealed service release requires the local service window to complete. This interval includes only part of the time between the panel report and disarm. The VM verified remote SSH and HTTP. The handset runs checked service liveness locally without measuring LAN reachability or energy savings.

The original health verifier accepted seven fresh captures at the end of each run, a changed boot ID and matching boot, vendor_boot, dtbo and recovery hashes. Both reached `ANDROID_CLOSED_HEALTHY`. The previous base and these two trials are three consecutive dispatches with automatic Download, automatic original-A transfer and no stopped event or continuation phase. They exercised normal return. Neither panel trial induced a fault or established new fault-recovery evidence. The lease was released with no open effect. Both candidates are consumed.
