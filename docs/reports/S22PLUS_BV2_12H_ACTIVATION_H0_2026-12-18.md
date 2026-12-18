# FYG8 BV2-12H activation review · 2026-12-18

**H0 only · PENDING_DELIVERY.** The operator selected one combined L0 + L1
RAM soak. Revision 165 remains in force. The private revision 166 patch
activates only these layers if adopted. The draft reviews at `21dccc653d`
and `2e0f6ae8c1` cover unchanged inputs. The draft at rebased `5e69e19524`
is byte-identical. Review the activation and registration together.
No task, D0, grant, handset action or schedule was created.

## Why the exact integrated AP cannot run for 12 hours

The integrated board has a 300 s workload, 11 meter acquisitions, a 520 s
outer alarm and deliberately inert station and server identities. Extending
the host timeout would leave those limits intact. The
[registration](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_12h_catalog.json)
pins both sets of bytes separately. The runnable BOOT, AP and seal remain
empty. Neither fixture can populate those fields, even after adoption.

| SHA-256 | Integrated reference | Duration rehearsal |
| --- | --- | --- |
| Manifest | `43dd972f998efbe969085e5fab5f9c73b4351a4c19ea66a64910a385443bfb9a` | `32f8c401713b3eb208ab6cf6c163a7a8de6fa11e144c6c64f6e78854accfc051` |
| BOOT | `784d7589ceb26c0c3d06b96d3f7f084403ebf0771764e55ea95737a38f3b95db` | `f6cc417d9197e46c4113f1f739b321c15ff0981be8697351d4c987e687916342` |
| AP | `538cc649151977819fc37fb4a9af6060745f544d628b4c33c26e3ed18c722694` | `95588c8e42b39a99d691977aaf0a3e74d7cbb03e6616b046251e975f1a2460c2` |

[The offline builder](../../workspace/public/src/platform/base_v2/bv2_12h.py)
checks the original manifest and generated inputs. Only init and the
read-only meter changed among 109 board members. The protected kernel,
SMP DTB, r4, default-on Wi-Fi completion recheck, filter and time client
remain fixed. The new board uses 1,441 readings and the SK02 long guardian
limits. Two archive builds and two packages matched. All 20 loader cases
including EL1–3 and 1,051 aligned copies passed. The admission check parsed
the real H0 AP, checked BOOT and embedded payloads and rejected its inert
identity. No real provisioning material was generated or copied.

## Single operation

Use the [SK02 run 2](S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) healthy
closure and a distinct original owner. The previous calendar window and
grant are spent. Reserve 45,607 s of a fresh 46,500 s attended grant at
candidate intent, including late reset, refused re-entry, original BOOT
and seven Android health captures. No automatic SESSION or second launch.
Watch for actual OLED darkness at departure. Refusal after arming keeps
the watchdog armed and prevents promotion. Use the existing local STOP
on uncertain darkness or failed service. Attend through the first 1,800 s
from the authenticated service epoch. Only then may the operator leave
with PC USB power, observation and recovery running. Physical Download
remains available on return. Automatic recovery never waits for attendance.

Run 1 stopped on a transient. Keep the [run 2 sustained-loss checks](S22PLUS_V2_SOAK12H_H0_2026-12-17.md),
including the authenticated banner witness, final USB retry and independent
path stop. No permit retry. Store the last 32 available BV21 rows at each
successful USB pull with the raw trace prefix digest. Each row includes
voltage, signed current, SOC, temperature and charger detail/status.
Silence supplies no reset cause. No charging control, media or induced fault.

## What the rehearsal establishes

The shortened ARM64 station used public test vectors and modeled hardware.
The registered decoder verified a single boot, 11 samples, six HTTP checks,
six SSH banners, two USB pulls, both saved tails, one renewal and zero
misses in 305.095 s. Panel completion preceded promotion and normal disarm.
Injected refusal returned armed before promotion with zero rows. The
reference VM also recovered transient misses including a final USB miss.
A synthetic authenticated 43,200 s trace exercised 721 service slots,
145 scheduled USB pulls and 45 ring wraps. This supplies no endurance,
physical OLED, watchdog bite, RF, battery or Android restore result.

Private evidence is under
`workspace/private/outputs/s22plus-base-v2-h0-20261218/activation/`,
especially `registered-manifest.json`, `board02/`, `vm02/` and `refusal/`.
The operator must decide whether to advance a provisioned duration build
with different final hashes. That path still needs external provisioning,
one-shot permit and route safety on reset, exported panel, governor and
shutdown evidence, the existing 1,800 s and full-model VM checks, RAM
guards, isolated final AP parse and matching delivery and review bindings.
The execution checkout needs the original private SK02 closure. Applying
the contract alone cannot satisfy these conditions.
