# FYG8 BV2-12H activation review · 2026-12-18

**H0 only · PENDING_CONTRACT.** The operator selected one combined L0 + L1
RAM soak. Revision 165 remains in force. The private revision 166 patch
activates only these layers if adopted. The draft reviews at `21dccc653d`
and `2e0f6ae8c1` cover unchanged inputs. The draft at rebased `5e69e19524`
is byte-identical. The activation and initial registration passed independent review.
No task, D0, grant, handset action or schedule was created.

## Why the exact integrated AP cannot run for 12 hours

The integrated board has a 300 s workload, 11 meter acquisitions, a 520 s
outer alarm and deliberately inert station and server identities. Extending
the host timeout would leave those limits intact. The
[registration](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_12h_catalog.json)
pins both sets of bytes separately. Neither fixture can populate the runnable BOOT, AP or seal fields.
Only the separately provisioned derivative below is bound for review.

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
identity. The rehearsal used no real credentials.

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

## Provisioned duration derivative

The operator advanced board02. The execution checkout retains the private
release under `workspace/private/outputs/s22plus-bv2-12h-board-1/`. The original
[SK02 closure](S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) remains the predecessor,
SHA-256 `35ed321ce0a51aed63af3dbefc81405762c428f423f6d3baf6c5c327e5b7f768`.
No consumed owner, grant, permit or run directory was imported.

| Artifact | SHA-256 |
| --- | --- |
| BOOT, 100,663,296 bytes | `e0dc673661f7e7c9154572fa5ede51b1f3abb8ad6fde09c016640b39b2533246` |
| AP, 40,867,881 bytes | `84b403d09a9f94642858d36e0e7d06aab3e0b38491741ea3e0b2dad749f1a67c` |
| `sealed/delivery.json` | `f881d16b23653aa4e53be0b879927803fdcece67ddc6406862573380151ca119` |
| Unapplied revision 166 patch | `9ae12c9171ffea1489fba662f193b1f71e09d4ff8a13848024f9de65beb041ff` |

[External provisioning](../../workspace/public/src/platform/base_v2/external.py)
checks the sealed SK02 archive against its AP and verifies the certificate
pairs. It restores only the station and server identity slots in the private
image. The client private key stays on the PC. The release references the
existing client credentials and WLAN witness key at their original paths.
The study identifier is a public digest of the new study name and prior
closure. Both certificates expire on 16 January 2027 UTC. No keys were
generated. Outside these slots only init changes from board02. The read-only
meter already has the 1,441-acquisition budget.

### Reset and evidence

**WLAN precedes the route.** The SK02 run 2 signed hello recorded one
CONTROL1 route write before USB authentication. Relying on a later USB
permit could repeat that write on reset. With the L1 filter installed,
the [bootstrap](../../workspace/public/src/platform/base_v2/route.inc)
checks the station stages locally and sends one authenticated request on
the existing LAN witness port. The host durably consumes it before replying.
The reply covers the boot ID, a fresh challenge and BOOTTIME. No reply,
wrong reply or spent owner prevents entry to the route code. The unchanged
attach gates can still refuse COM_USB. Only the same boot may then proceed
over USB TLS. The signed station events confirm prior bootstrap stages at
relay time. Their timestamps do not time the original module loads.

The station witness must match the route peer. The workload still requires
the separate one-shot USB permit, active watchdog, three schedutil readbacks
covering eight CPUs, r4 DONE and guardian promotion. The authenticated A
reply exports all three policies and the full r4 frame for independent
decoding. USB pulls retain the raw trace prefix and BV21 tails. On healthy
completion the coordinator emits one authenticated LAN datagram after
verified disable and close, with the original boot challenge, time and
kick count. It never waits for an acknowledgment. Missing evidence cannot
establish clean disarm. Failure after arm still withholds feeds and
disarm. The independent guardian and reserved original-A path remain.

### Offline qualification

The board and both duration VM archives reproduced byte for byte. The
loader passed 20 cases and 1,051 aligned copies. QEMU entered at EL1 and
EL2 and rejected EL3. Two BOOT/AP builds matched. The final AP passed
the retained bubblewrap parser with empty device and sysfs trees.
All four mechanical classes passed. The initial block-reference scan
flagged generic strings in BusyBox, libc and libsystemd. Each binary
matched SK02 exactly. `review-inputs/mechanical.json` retains the three
specific exceptions and the two modules requiring manual review, brcmfmac
and the meter. The independent attended review covers their reachable
uses and the other undecidable classes. No autonomous enrollment.

VM evidence is under `activation/qualification/` in the private rehearsal
directory above. Both RAM guard modes had one promotion, 21 refusals
and no duplicate. With the same guest and a different boot ID, the
spent owner refused the route before USB and returned with zero rows.
The injected panel failure returned armed with zero rows and no promotion.

| ARM64 station | Elapsed wall seconds | Samples | H / S / U | Wraps | Kicks at close |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same-boot TLS gate | 305.124 | 11 | 6 / 6 / 2 | 0 | 62 |
| Real-time 1,800 s | 1,805.100 | 61 | 31 / 31 / 7 | 1 | 362 |
| 40×, modeled 43,200 s | 1,080.221 | 1,441 | 721 / 721 / 145 | 45 | 8,643 |

All three observed one permit, one forced lease renewal, zero transient
misses, no fallback, verified shutdown and normal modeled return. Only the
full model yields `HEALTHY_12H`. The trace holds the last sampled kick
count. The authenticated close includes kicks after that sample.

Retain the failed development trials too. The first accelerated fixture
mixed simulated gauge time with kernel uptime. Two further 60× trials
returned armed. A 40× trial stopped in the health predicate. These
traces do not isolate a single cause. The final 40× fixture waits for
the simulated gauge alarm and records stop-site diagnostics. It keeps
kernel timestamps for the ring and close. The sealer checks their scaled
difference and separately checks supervisor time. The success applies
to `test02`, `modeltest05` and `binding01`, with `spent01` and `panel01`
as the negative controls. No board deadline changed.

These are diskless ARM64 runs with public fixtures, simulated radio,
panel, gauge and watchdog, and network namespaces containing only
loopback. They establish neither physical WLAN-first enumeration nor
the current LAN, DHCP router or time peer. OLED darkness, actual
governors and watchdog bite, charger behavior and recovery from a
wedged handset remain unproved. PC USB power differs from a wall charger.
Keep the original private closure and delivery in main. Merge, adopt the
unchanged revision 166 patch and refresh the receipts against those exact
bytes before preparing the one attended task. Fresh D0 and separate
approval remain mandatory.

### Independent execution review

Independent Codex returned **PASS_GO** with no blocking findings for
[the attended service](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_dd4e8c8c84e1859a67f71adcc17b61b8f0068d2c599d2e6b5c38eb84f03e8ccf_review.json) and [terminal v191](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v191_review.json).
Proposal `472fd44a862c71da35020e09433dd190042681c74cfc18c8ad66f94c63e6a7d7` covers
`394424b9a2..6edb248b5a` with the separately pinned revision 166 projection.
The reviewer verified 109 archive members, the three exact SK02 binary
matches and both changed modules. Six UFS byte matches crossed ELF
metadata or pointer boundaries. No block nodes were present.

The 176 service and 274 terminal source pins anticipate the reviewed patch
on main. Both worker pins are unchanged. Keep v191 unselected until the
operator adopts the exact patch and verifies the merged bytes. The
independent review grants no authority. Loss of the one-way shutdown
report leaves disarm unproved. Physical enumeration, darkness, bite and
handset endurance remain open. All 85 focused H0 checks passed.

## PC dock reseal · 19 December 2026

Revision 166 is now in force. Two readiness starts on the first
preparation stopped during host checks. Neither produced a completed D0,
approval, grant, dispatch or device effect. The original task directory
was archived intact and its file inventory rechecked before preparing
one fresh task at the registered path. Private records, including the
prior delivery, inventory, fresh local address and route captures and
review delta, are in `workspace/private/outputs/s22plus-bv2-12h-lan-reseal-20261219/`.

The dock returned at ifindex 2 instead of 3. The existing qualifier
verified the same name, MAC, IPv4 address and direct route. The strict
watchdog and LAN checks passed on the host. **Pinning ifindex is fragile.**
Dock reconnection or a boot-order race can renumber the interface. A
follow-up should identify the PC link by name and MAC and resolve its
current index at use time. This reseal retains the existing strict check.

Only the LAN measurement and dependent pins changed. BOOT, AP, isolated
parser evidence, code, credentials and VM inputs remain unchanged.
Authenticated replay verified all 61 and 1,441 samples. The current
delivery seal is `050d48357b96f8b88f224e80a2896c72cb67018e7d56de16fb6f860c824fc452`.
Independent Codex returned **PASS_GO** with empty findings for the
176-source execution review, 185-source SESSION V1 and 274-source
terminal v193. Both worker pins remain unchanged. The delta from
`89ce5ce4d3` is `6fb0a739d311e3c95014e58b013e664d1651baaa271fe1cd4068e55b8fcae911`.
BV2 remains attended only. The fresh preparation grants no authority.

## Attended owner correction · 19 December 2026

The first approved entry was refused at the terminal's direct-directory
name check. The registered name lacked the required H0 date segment.
Two completed readiness observations and a saved approval existed, but
no grant, dispatch intent, operation or handset effect followed the
refused request. The approval was never consumed and cannot be reused.

The complete prior directory is retained under
`workspace/private/outputs/s22plus-bv2-12h-owner-fix-20261219/superseded/`.
Its inventory matched before and after the rename. The fresh owner is
`workspace/private/outputs/s22plus-bv2-12h-attended-h0-20261219-1/`.
The [regression test](../../tests/test_s22plus_base_v2_registration.py)
calls the gateway's actual path check for every registered attended owner.
It reproduced the original refusal and passed after the registration fix.
No gateway, contract, BOOT, AP or delivery seal changed.

Independent Codex returned **PASS_GO** with empty findings for the
execution review, SESSION V1 and terminal v194. The reviewed delta from
`d9bc1baf07` is `ee75f4250982e8ddeb8ac95baa86370d6c02ad333f21b3aef7d965a11eb208b2`.
The worker inputs are unchanged. The fresh task requires its own
foreground D0 and exact returned approval.
