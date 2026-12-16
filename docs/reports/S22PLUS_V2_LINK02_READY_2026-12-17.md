# FYG8 V2 LINK_02 readiness, 2026-12-17

**HOLD · sealed H0 delivery · no device authority.** Both
[v183 commands](../operations/S22PLUS_PLATFORM_V2.md#v183-usb-인증-전-실패-관측)
for `link-20261217-2` passed catalog selection and exited 1 with
`ValueError: reviewed source changed` at the v182 backend review check
(`attended.py:18–23`). No task, operator proposal, D0, grant or launch was created.

Revision 159 (`1bccd259ae`) adopted the
[common exception](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-link-02-failure-diagnostic)
and [target enrollment](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-link-02-failure-diagnostic).
The [catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_catalog.json)
pins the complete USB1 delivery. The catalog SHA-256 is
`9e03d2dd3aa1bf1fe891ab20ce7b621427aa3cb140fcfc9a6761f9a11a4f9c2d`.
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
- `qualification.json` SHA-256
  `8b09f68b308a3747a200823a91a964ee687c67ad0a9d808af6d7224d6cf754db`
  binds the carrier, observer sources, isolated parser settings, USB1 receipts,
  failure matrix and raw frame receipts. `delivery.json` SHA-256
  `728a010ea0d81a29121a9240dc76b734f5fe00e1866a2c78940db1be3637d864`
  binds that proof and the parser receipt (`seal_link02.py:174–218`).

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

## Execution review inputs

Private directory `workspace/private/outputs/s22plus-v2-link02-review-proposal-20261217/`
holds the following inputs. The v182 format uses one shared unified diff for
both scopes. The base is `1a0f73ce2bc2bc61c5c3c8f3ebfac5a7f0ee503e`, immediately
before registration work began. Applying the diff to the base reproduced all
nine registration, controller, catalog, observer and qualification files.
The individual JSON inputs leave reviewer, findings and verdict null.

| File | SHA-256 |
| --- | --- |
| `reviewed-proposal.diff` | `ad76d5df4fbfc0000dc54bc8457a56546c0505d06cd109f42d21eeed6228fc51` |
| `usb-service.proposal.json` | `3914242805daeb0a2cef92caf8ba4a3a83d5d6a56050c1f305d069d4b81f9c20` |
| `approved-terminal-v183.proposal.json` | `fd0ebd46ab4061553d6034d5b13be26906d694273fe1d004940561f2c20483fa` |

Both ordered inventories were regenerated after sealing. Only the catalog pin
changed from the provisional `review-inputs.json`. The worker and policy pins
still match v182.

## Remaining requirements

1. The [review index](../../workspace/public/src/device-action/bindings/s22plus_v2_link02_contract_review.json)
   preserves the three supplied review hashes. In the private
   `s22plus-v2-link02-contract-20261217/` directory, `astra-review2.out:7339` and
   `astra-review3.out:1755` rejected earlier drafts. `astra-review4.out:902–904`
   accepted the amendment and H0 fixes only. The later registration and
   terminal integration require independent review. Neither required machine
   record is present under `workspace/public/src/device-action/bindings/`.
   - `s22plus_v2_link02_9e03d2dd3aa1bf1fe891ab20ce7b621427aa3cb140fcfc9a6761f9a11a4f9c2d_review.json` requires schema
     `s22plus-mainline-ram-review-v1`, scope `S22PLUS_FYG8_V2_ATTENDED_USB_SERVICE`,
     `PASS_GO`, empty findings, a named reviewer and the exact ordered repository-relative
     path, size and SHA-256 entries from `source_pins` (164 here).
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
2. Only after preparation and a successful inspection can a returned foreground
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
closed window and detached observer spawn failure. Six additional negative
checks against the sealed proof rejected a substituted carrier, incomplete
observer list, wrong owner or start source, duplicated USB control and missing
normal service record. The V1 audit matched all
105 original paths, including five archived originals, and the five shared
paths recorded in [v183](../../workspace/public/src/legacy/s22plus_v1/shared-v183.json).
