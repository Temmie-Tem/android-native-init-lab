# FYG8 V2 LINK_02 readiness, 2026-12-17

**HOLD · H0 only · no device authority.** Both read-only queries for
`link-20261217-2` returned exit 2. There is no prepared task, proposal,
fresh D0, grant or launch. The [v183 commands](../operations/S22PLUS_PLATFORM_V2.md#v183-usb-인증-전-실패-관측)
each printed the same JSON.

```json
{"authority": false, "reason": "missing sealed USB1 delivery", "state": "PENDING_QUALIFICATION", "study": "link-20261217-2"}
```

Revision 159 (`1bccd259ae`) adopted the
[common exception](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-link-02-failure-diagnostic)
and [target enrollment](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-link-02-failure-diagnostic).
The [catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_catalog.json)
records the packaged candidate and leaves `seal` null.
`s22plus_v2_attended_registry.py:495–530` checks the lineage and returns no
eligible release until the exact USB1 delivery exists and its digest is enrolled.
`attended.py:74–90` reports the hold before any preparation or journal access.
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
  credentials. The 17 historical LINK_01 USB1 service and interruption cases
  rederived from raw evidence, with matching transport. Those receipts still
  identify LINK_01. A LINK_02 delivery must bind the applicable qualification.
- `host-lan-b9tkr4ly/lan_plan.json` records the existing host-only address and
  route checks (`s22plus_v2_attended_registry.py:67–83`). The same adapter,
  hardware address, interface index, host prefix and direct route matched.
  No station connection, packet probe or device operation was used.
- `review-inputs.json` (prefix `2d49a9f2bc31`) contains provisional source
  inventories and evidence references. Regenerate both inventories after
  sealing. They convey no review verdict or approval.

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
(lines 148–194) binds the approved LAN interface and host address on UDP 48480.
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

## Remaining requirements

1. The exact AP lacks its isolated parser receipt. Odin was excluded from this
   round, including the host-only parser. The AP path, hash and raw output must
   match `s22plus_wifi_odin_preflight_v1.py:26–43`. The existing USB1 service,
   interruption, LAN, loader and identity checks remain mandatory. Bind the
   carrier and observer sources in the USB1 proof, then pin the complete
   `delivery.json` (`s22plus_v2_attended_registry.py:146–216`,
   `s22plus_mainline_m4_v1.py:590–611`). The package digest cannot fill this field.
2. The [review index](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_contract_review.json)
   preserves the three supplied review hashes. In the private
   `s22plus-v2-link02-contract-20261217/` directory, `astra-review2.out:7339` and
   `astra-review3.out:1755` rejected earlier drafts. `astra-review4.out:902–904`
   accepted the amendment and H0 fixes only. The later registration and
   terminal integration require independent review. Neither required machine
   record is present under `workspace/public/src/device-action/bindings/`.
   - `s22plus_v2_link02_<final catalog SHA-256>_review.json` requires schema
     `s22plus-mainline-ram-review-v1`, scope `S22PLUS_FYG8_V2_ATTENDED_USB_SERVICE`,
     `PASS_GO`, empty findings, a named reviewer and the exact ordered repository-relative
     path, size and SHA-256 entries from `source_pins` (164 projected here).
     See `s22plus_mainline_task_v1.py:465–470,540–544,573–610`.
   - `s22plus_approved_terminal_persistent_v183_review.json` requires schema
     `s22plus-approved-terminal-review-v1`, scope `HOST_APPROVED_TASK_DISPATCH`,
     `PASS_GO`, empty findings, the two exact worker and policy pins and all
     ordered absolute path, size and SHA-256 entries from `review_sources`
     (260 here, six additions and seven changed pins relative to v182).
     The current selector must pin that independently reviewed file.
     It still selects v182 and fails the current source comparison, including
     the revised common and target documents. This blocks approved-terminal
     admission on this checkout. See `s22plus_approved_terminal_persistent_v1.py:93–115`
     and `s22plus_approved_terminal_tasks_v1.py:212–289`.
3. Only after preparation and a successful inspection can a returned foreground
   D0 satisfy `attended.py:48–71` and `s22plus_mainline_task_v1.py:1041–1066`.
   Require all seven rooted original-Android checks within 300 s on the same
   host boot, LOW, battery 0–45 °C, the same USB path without replug, current
   LAN and preflight checks, verified exact original A and usable physical
   Download. Keep physical attendance through fresh Download identity, the
   original owner's single original BOOT restore and all seven final health checks.

The exact future operator line must be copied from the returned proposal
(`s22plus_native_task_v3.py:458–462`, `s22plus_mainline_terminal_v1.py:77–86`).
The placeholder below represents the final task file's SHA-256. No such task exists yet.

```text
APPROVE S22PLUS MAINLINE RAM V1 <task.json SHA-256> 2100s 1operation attended
```

## Validation

All 52 focused offline tests passed across LINK_02 registration and receiver,
LINK_01, USB1 bridge and LISTENER_01. They include a rejected foreign task,
duplicate launch, signed hello and invalid signature, wrong boot, raw retention,
closed window and detached observer spawn failure. The V1 audit matched all
105 original paths, including five archived originals, and the five shared
paths recorded in [v183](../../workspace/public/src/legacy/s22plus_v1/shared-v183.json).
