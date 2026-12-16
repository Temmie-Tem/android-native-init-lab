# FYG8 V2 LINK_02 readiness, 2026-12-17

**PREPARED_NOT_AUTHORIZED · awaiting foreground D0.** For `link-20261217-2`
the [v183 inspection](../operations/S22PLUS_PLATFORM_V2.md#v183-usb-인증-전-실패-관측)
exited 0 with `authority=false` and task SHA-256
`53dc121056ba040b5bf2883cc3b7c6ed4c9588c9b5041ed6ca9e4eee010ac706`.
`verify-readiness` exited 1 with `SessionError: need completed foreground D0`
(`attended.py:62`). The terminal reported `NOT_REQUESTED` and `NOT_DISPATCHED`.
No device action, lease, operator approval or grant occurred during preparation.

Revision 159 (`1bccd259ae`) adopted the
[common exception](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-link-02-failure-diagnostic)
and [target enrollment](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-link-02-failure-diagnostic).
The [catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_catalog.json)
pins the complete USB1 delivery. The catalog SHA-256 is
`f9de54abde3ee97509eb1f24a9e6ba0127c36ccedc95ed3006fd2aebe7e3ec1b`.
The registry selected the attended USB service scope and the M4 artifact and
predecessor checks passed (`s22plus_v2_attended_registry.py:146–216,495–530`,
`s22plus_mainline_m4_v1.py:590–611,735–765`).
The LISTENER_01 closure beginning `a9176c62ca00` had 27 authenticated events,
original Android return and seven revalidated health captures. It supplies only the
predecessor. LINK_02 has no inventory reread, automatic session or replay authority
(`s22plus_mainline_m4_v1.py:339–342,743–765`, `s22plus_mainline_auto_recovery_v1.py:177–185`).

## Host evidence

The [original ARM64 qualification](S22PLUS_V2_LINK02_H0_2026-12-17.md#arm64-qualification)
retains the original checker and guest provenance. The current receiver reproduced
58 case results from both boots, all 28 immutable frames and all 14 distinct-boot
comparisons. All five log hashes matched. No new guest fault was induced.
The normal post-authentication firmware alias `/run/net/fw` remains a known
physical risk. The reviewed `/network/fw` change applies only to the failure branch.

Private paths below are relative to
`workspace/private/outputs/s22plus-v2-link02-qualification-20261217/02/`.

- `carrier.json` (SHA-256 prefix `aab90414f438`) binds the retained RAM
  qualification, rebuilt loader, 20 placement cases, 1,051 copy checks and
  three entry cases. EL1 and EL2 entered and EL3 was refused. After the
  sandbox denied a local debugger socket the completed entry check used
  `entry-tests-2`. The first attempt remains separate.
- Both BOOT-only packages matched. AP SHA-256 is
  `7c860f34a9add19329cc3fa67d030d090102322041f61f5572b095efd3d2f3f7`
  (38,881,321 bytes). The single member is `boot.img.lz4`. All seven packaged
  USB fields matched LINK_01, including the positive and negative indexed capture
  controls. Local TLS 1.3 exchanges passed for the service, observer and cancel
  credentials. The [delivery sealer](../../workspace/public/src/platform/controllers/fyg8_attended/link02/seal_link02.py)
  rebuilt the unchanged USB1 VM fixture, verified its transport against LINK_02
  and rederived all 17 service and interruption results from the LINK_01 raw
  evidence. The original service receipts keep their provenance. The two
  LINK_02 failure boots cover the changed admission and diagnostic paths
  (`seal_link02.py:120–171`).
- `host-lan-b9tkr4ly/lan_plan.json` records the existing host-only address and
  route checks (`s22plus_v2_attended_registry.py:67–83`). The same adapter,
  hardware address, interface index, host prefix and direct route matched.
  No station connection, packet probe or device operation was used.
- `odin/result.json` (prefix `5ea084a89809`) records
  `ODIN_ACCEPTED_AP_NO_DEVICE`, zero device actions. Two earlier attempts
  stopped in `unshare` before the parser ran. The identical retained LINK_01
  and LISTENER_01 `odin_bwrap.py` harness (prefix `41203dd181ff`) used
  isolated namespaces, a read-only root and empty tmpfs mounts over both
  `/dev` and `/sys`. It checked both USB trees were absent. The original
  verifier checked the AP path, status 1, exact missing-node output ending
  in `usb device Fail` and empty stderr (`s22plus_wifi_odin_preflight_v1.py:20–43`).
  The successful capture and isolation settings remain in `odin/parse-gnvghq3q/`.
- The original `qualification.json` and `delivery.json` remain intact. The
  checker-only revalidation used `seal_link02.py:138–171` on the same raw
  evidence. In `receiver-r7/qualification.json`, SHA-256
  `b425cbe1075821f5938e904c19673ca86c07626dd5ea87d1162c6c849995240f`,
  only the observer and failure-checker references to `receiver.py` changed.
  The new `receiver-r7/delivery.json`, SHA-256
  `485a3d310b3ea1cc3a3e2318176bc6b0aecd7f1a31c7dc8ae50d9123d60b10ad`,
  changes only the qualification receipt. The AP, parser evidence and guest
  sources are unchanged. The registry selects this delivery at line 526.

## Passive receiver

After the exact approved terminal dispatch and durable spawn receipt, the
[backend](../../workspace/public/src/scripts/host_tools/s22plus_approved_terminal_tasks_v1.py)
(lines 292–317 and 686–745) starts a detached, isolated Python process for this
attended owner only. No worker descriptor, request channel or join is shared.
An observer launch failure cannot consume another dispatch or block return.
The [observer](../../workspace/public/src/platform/controllers/fyg8_attended/link02/observe.py)
(lines 24–86) verifies the selected backend, original task, approval, grant and
operation. It follows the published native transfer intent and checks the original
launch clock with `s22plus_mainline_auto_recovery_v1.py:54–104`. Polling and
scheduling can delay socket opening after publication. They never move the cutoff.

The [receiver](../../workspace/public/src/platform/controllers/fyg8_attended/link02/receiver.py)
(lines 164–210) binds the approved LAN interface and host address on UDP 48480.
It stops at the earliest of launch +240 s, grant deadline −680 s and task closure.
It keeps at most 64 raw captures of at most 184 bytes before parsing and flags
saturation. The 183-byte record has no reply or control function. A signed USB
hello independently binds a boot even if the later service permit failed.
Otherwise the first valid boot remains guest-asserted. Only retained valid frames
can establish multiboot ambiguity. Evidence stays under the original owner's
`v2-journal/link02/`. Missing evidence proves no guest stage. The existing
watchdog, UDP 48479, 120 s USB window and immediate automatic recovery are unchanged.
The host tests used a simulated socket and synthetic journals. No live receiver
or approved task was started.

## Execution review inputs

The independent execution review blocked both scopes on one class-3
finding in proposal `ad76d5df4fbf` against `1a0f73ce2b`. Gate 9 with
CONFIGURED at 32,300 ms after a 32,000 ms start could create false
multiboot ambiguity. The [producer table](S22PLUS_V2_LINK02_H0_2026-12-17.md#gate-and-udc-reachability)
now checks how many eligible ticks can fit before accepting a different sample.
The receiver checks the snapshot before assigning a UUID or marking ambiguity
(`receiver.py:79–128,253–266`). The passive observer uses this same check.

Private directory `workspace/private/outputs/s22plus-v2-link02-review-proposal-20261217-r7/`
holds the confirming review inputs. The shared unified diff applies to
`ec26deb2c4faceb842f7271866e2065ed6b6b5e9`, which establishes the ARM64
producer fixture. It covers the receiver, delivery selection, catalog and
both host tests. The JSON inputs leave reviewer, findings and verdict null.

| File | SHA-256 |
| --- | --- |
| `reviewed-proposal.diff` | `dc6af045e1ac63924fa8a583b00a5271a272e37e9ae2c09f837bbb26fe0178e2` |
| `usb-service.proposal.json` | `865836317bc202673321fd1b23df64493a13f94869a27468cbd07aaaa0e99d33` |
| `approved-terminal-v183.proposal.json` | `00dd5c82aa9779092d4a6a53980f9930e9641e03cadf3140e60e57760c19f1a1` |

Both ordered inventories changed only the receiver, registry and catalog
pins from the blocked proposal. The worker and policy pins still match v182.

## Confirming review

The [contract review index](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_contract_review.json)
covers the amendment and original H0 fixes. The independent execution
review of candidate `dc244ec837` resolved the shared class-3 finding for
both scopes. The records preserve the final reviewer fields verbatim from
`codex-link02-execreview-r2.out:7592,7596`. Both verdicts are `PASS_GO`
with empty findings. All 283 unique source files matched committed bytes.

- [USB service review](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_f9de54abde3ee97509eb1f24a9e6ba0127c36ccedc95ed3006fd2aebe7e3ec1b_review.json) binds the 164 ordered service pins.
  Record SHA-256 `19a338cbbcc9b0da406583510a1eb2f0a064726b616bb22cf17f6af04006432f`.
- [Approved terminal v183](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v183_review.json) binds 260 ordered backend pins
  plus the unchanged worker and policy pins. Record SHA-256
  `9e37ed9edcb034f7df08422d08890ad522380d8a67eef13e92774b943c50562e`.

The [current selector](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_current.json)
now points to v183. The connected worker reported this exact review with
`fresh_backend_per_request=true` and `device_authority=false`. The service
and bridge validators accepted both records. Earlier reviews remain intact.

## Attended steps

The existing preparation directory for approved-terminal requests is
`workspace/private/outputs/s22plus-v2-link02-attended-h0-20261217-2`
under the repository root. Supply its absolute path as `preparation_directory`.

1. Keep the operator present with the exact FYG8 target on rooted original
   Android, the same USB path without replug, the approved LAN, verified
   original A and usable physical Download. Check the v183 `bridge_status`.
2. Once foreground D0 is authorized, use `check_task_readiness` for that
   directory. Follow `task_status` until the result settles. Run
   `verify-readiness --study link-20261217-2` and require
   `NEEDS_EXACT_ATTENDED_APPROVAL`. All seven Android checks, LOW, battery
   0–45 °C, LAN and preflight must pass. D0 must be within 300 seconds on
   the same host boot at grant opening (`s22plus_mainline_task_v1.py:1041–1066,1145–1148`).
3. Only then can the operator return the exact proposal printed by the
   controller. Preserve that actual text in the matching attended approval
   record before calling `start_approved_task` once for the same directory
   (`s22plus_mainline_terminal_v1.py:77–86`). The line format is shown below.
4. Stay present through fresh Download identity, the original owner's one
   original BOOT restore and seven final Android health checks. Follow the
   original task on interruption or uncertainty. Never replay a dispatch.

```text
APPROVE S22PLUS MAINLINE RAM V1 <task.json SHA-256> 2100s 1operation attended
```

## Validation

All 55 focused offline tests passed across LINK_02 registration, gate table and receiver,
LINK_01, USB1 bridge and LISTENER_01. They include a rejected foreign task,
duplicate launch, signed hello and invalid signature, wrong boot, raw retention,
closed window and detached observer spawn failure. Seven additional negative
checks against the sealed proof rejected a substituted carrier, incomplete
observer list, wrong owner or start source, duplicated USB control, missing
normal service record and the old receiver proof. The V1 audit matched all
105 original paths, including five archived originals, and the five shared
paths recorded in [v183](../../workspace/public/src/legacy/s22plus_v1/shared-v183.json).
