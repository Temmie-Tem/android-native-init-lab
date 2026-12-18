# FYG8 BV2-12H activation review · 2026-12-18

**19 December · ANDROID_CLOSED_HEALTHY / NO_PROOF.** The single operation
is consumed. [Return analysis](#bv2-12h-return-and-host-only-close) reproduced
a missing ELF interpreter before WLAN or USB setup. The physical reset
trigger remains unknown (`T/closed.json:1`, `O/terminal.json:1`, `H/pid1.log:1–7` below).
The [repaired board](#root-interpreter-repair-and-board-layout-qualification)
is an H0 successor. Revision 166 remains spent.

**Initial H0 review · 18 December.** The operator selected one combined L0 + L1
RAM soak. Revision 165 was then in force. The private revision 166 patch
covered only these layers. The draft reviews at `21dccc653d`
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
The worker inputs were unchanged. The fresh task required its own
foreground D0 and exact returned approval.

## BV2-12H return and host-only close

**19 December 2026, KST.** The leading explanation is an immediate guardian
return after the observer failed to execute `/l1-filter`. The image defect
is reproducible. The handset supplied no guest witness identifying the
branch that actually returned it to Download. There was no authenticated
soak start or confirmation of panel darkness (`O/terminal.json:1`, `H/checks.jsonl:2`,
`H/sealed-layout.log:1–5`, `H/pid1.log:1–7`).

### Evidence key

Paths are relative to the execution checkout at `700d50d562` unless
qualified. Private references below use these prefixes.

| Prefix | Directory |
| --- | --- |
| P | `workspace/private/outputs` |
| T, O, J | `P/s22plus-bv2-12h-attended-h0-20261219-1/task-1`, `T/operation-0001`, `O/journal` |
| X, R | `T/source-snapshot/workspace/public/src`, `X/scripts/revalidation` |
| W, B | `P/s22plus-bv2-12h-board-1`, `W/board-repeat` |
| S, E | `P/s22plus-v2-soak12h-board-20261217/board-run2`, `P/s22plus-v2-soak12h-attended-h0-20261217-2/task-1/operation-0001/io-mainline-evidence/station` |
| K, I | `P/s22plus-performance-h0-20261214/src`, `../android-native-init-lab-basev2/workspace/private/outputs/s22plus-base-v2-h0-20261218/integrated-kernel` |
| H | `P/s22plus-bv2-12h-return-h0-20261219` (private offline checks and redacted host USB chronology) |
| L, C | `workspace/public/src/platform`, `docs/operations/S22PLUS_BASE_V2_CAPABILITY.md` |

The registered `s22plus_mainline_task_v1.py close` rechecked the original
owner, journal and retained health under the session lock and saved the
raw index, timeline and close. **15 journal rows, one N transfer, one
original-A transfer, one original control, zero device actions by closure.**
No new Android capture, D0, grant, dispatch or replay. Seven saved health
captures support the healthy terminal (`R/s22plus_mainline_task_v1.py:1256–1290,1313–1323`,
`R/s22plus_native_session_v3.py:477–495`, `O/recovery-health.json:1`,
`H/checks.jsonl:2`, `T/closed.json:1`).

| Record | SHA-256 rechecked in `H/checks.jsonl:1` |
| --- | --- |
| `T/task.json:1` | `7928a3ec1f6069b27c25ee34c23f2e50c67ddf5dc002dda1c4b07159276f41d8` |
| `T/grant.json:1` | `3440e5f0b9882d9ad08797fd522f0e07885c387df46d919bc9549f1a6a352b17` |
| `O/operation.json:1` | `0189340d50b6b7dc422b92ee8dccce8631e7d57337871b67e42b22d717ee7c42` |
| `O/terminal.json:1` | `6293e8062f9226916537b90a86bd3b0aac58fb0a9d1a9620207bba2c0c1b316a` |
| `T/timeline.json:1` | `2fb089b48e5e19b4600566ea7e9c3fc4c0d8f12e4f8b59994928b6e8d142e3dc` |
| `T/closed.json:1` | `4ac69581f85fbc9f7bedfcddaa7fc4feb82b74aaab883a5c85d5c2fd07750565` |

### What the PC observed

Grant-relative seconds come from `T/timeline.json:1`. Approximate wall
times use the journal files' modification times. USB events use the host
kernel journal and the saved endpoint birth time, independently of when
the recovery observer started (`H/evidence.py:11–43`, `H/checks.jsonl:3–4`).

| KST | Observation | Evidence |
| --- | --- | --- |
| 02:24:35.745 → 02:24:37.310 | N intent → done, grant +28.569 → +30.134 s | `J/0005.json:1`, `J/0006.json:1` |
| 02:24:37.383 | Evidence started. Outgoing Download disconnected at 37.561 | `J/0007.json:1`, `J/0008.json:1`, `H/host-usb.jsonl:1–3` |
| 02:25:07.003 | New Download node. No intervening Linux gadget enumeration | `O/io-mainline-auto-recovery/endpoints/receipts/odin-snapshot-000000.json:258–280`, `H/host-usb.jsonl:3–6` |
| 02:26:43.656 | `TimeoutError` after 126.273 s of evidence collection, 96.653 s after node birth | `J/0009.json:1`, `H/checks.jsonl:4` |
| 02:26:44 → 02:26:47.565 | `EXACT_DOWNLOAD_OBSERVED`, original A intent → done at +158.842 → +160.390 s, Odin 1.503 s | `O/io-mainline-auto-recovery/observation.json:1`, `J/0010.json:1`, `J/0011.json:1`, `J/0012.json:1`, `H/checks.jsonl:2,4` |
| 02:27:33.640 | Recovery health complete, grant +206.464 s | `J/0013.json:1`, `J/0014.json:1`, `T/timeline.json:1` |

Download re-enumerated **29.443 s after disconnect** on the same host
monotonic clock. Node birth was 29.693 s after the N completion record
and **31.258 s after N intent**. The latter interval includes transfer
and boot. Under ordinary clock progression that leaves too little time
to finish a guest BOOTTIME 32 s wait and return. The PC interval cannot
be treated as a guest timer measurement (`H/checks.jsonl:3`,
`H/host-usb.jsonl:3–5`, `B/init.c:198–203`).

The host creates `station/network` before waiting for the BV21 UDP
challenge. It calls the USB endpoint waiter only after the route exchange.
The recorded stop at launch +128.083 s fits the UDP receive deadline at
launch +128 s. No stack trace proves the precise syscall. Only the empty
network directory remained. No `route-consumed.json`, station `consumed.json`
or `trace.jsonl` existed. The terminal's missing permit error is downstream
of the timeout. The operation itself remains consumed (`X/mainline/s22plus_root_handoff_h0/apt_release_owner.py:25–30`,
`R/s22plus_early_station_v1.py:111–125,185–221,267–290`, `H/checks.jsonl:2–4`,
`J/0009.json:1`, `O/terminal.json:1`, `O/consumed.json:1`).

`original_a_return_proved=true`. Both `automatic_recovery_trigger_proved`
and `automatic_recovery_proved` are false. So are `mainline_pid1`,
`authenticated_usb`, `native_admitted` and `replay_authorized`. PID1 execution
on silicon remains unobserved. The operator did not see the screen
(`O/terminal.json:1`, `T/closed.json:1`, `H/checks.jsonl:2`, `C:224–227`).

### Which code actually shipped

I followed both task N pins through delivery, qualification and carrier
to their own build records. The BV2 chain is `T/task.json:1`,
`W/sealed/delivery.json:1` (seal `050d4835…`),
`P/s22plus-bv2-12h-lan-reseal-20261219/qualification.json:1`,
`W/sealed/carrier.json:1`, `B/build-sk02.json:1`. I unpacked each AP and
found exactly one copy each of its pinned kernel, DTB and compressed
initramfs inside BOOT's kernel section. The embedded IKCONFIG matched
each retained build config byte for byte. All 109 BV2 and 99 SK02 archive
member digests matched. Both static PID1 binaries rebuilt identically,
including BV2's 22 verified generated inputs (`H/provenance.py:23–50,80–91`,
`H/provenance.jsonl:1–2,8–9`, `S/build-sk02.json:1`).

| Sealed BV2 component | SHA-256 from `H/provenance.jsonl:1,3` |
| --- | --- |
| AP | `84b403d09a9f94642858d36e0e7d06aab3e0b38491741ea3e0b2dad749f1a67c` |
| BOOT | `e0dc673661f7e7c9154572fa5ede51b1f3abb8ad6fde09c016640b39b2533246` |
| Image | `feb2fb3f88c2f1b0e38363ce73b608104b591364488ff06b2df58e2a8eb0e39d` |
| Kernel config | `f7e65db3501aa6150bd649c6a12db462198b08640ab76b359491c3dd91ccc7b8` |
| PID1 | `47a2ce55456241159d73e994a33185723d7e1cc007a6f21f215ea309885c9cd6` |
| L1 filter | `1132eb22c179659be5d076fc0491820dc34c1a796a7272b3743e503c620b640b` |

Both retained builds resolve their kernel source link to K. The cited
kernel files match the historical L1 `kernel-sources.sha256` inventory
(`docs/reports/S22PLUS_BASE_V2_L1_H0_2026-12-18.md:62–82`).
The seal directly identifies the Image. The build links, config and
inventory establish the source comparison. Builder citations below
match the recorded donor hashes (`H/provenance.py:37–43,62–79`,
`H/provenance.jsonl:6–7`, `L/base_v2/build_l1_kernel.sh:19–32`).

### Why this board fails before WLAN and USB

1. **The board needs a mount that it has yet to create.** The observer
   unshares its mount namespace, opens the local release socket and calls
   `child("/l1-filter",NULL)` before the first timed wait. The executable's
   ELF `PT_INTERP` is `/lib/ld-linux-aarch64.so.1`. That entry is a symlink
   to `/run/net/lib/ld-linux-aarch64.so.1`. The real loader exists under
   `/network/lib`. Only the later `station()` creates `/run/net` and
   bind-mounts `/network` there (`B/init.c:183–203,303–307`,
   `B/route.inc:22–41`, `H/provenance.jsonl:1–3`, `H/comparison.jsonl:4–6`).
2. **The filter cannot reach its rules.** Linux opens the interpreter during
   exec and propagates the lookup failure. The helper exits 82, its waiting
   observer exits 83, and PID1 sees raw status 21248. No nft operation or
   station startup is needed to produce this failure (`K/fs/binfmt_elf.c:882–911`,
   `B/init.c:85–88,192`, `L/base_v2/l1_filter.c:10–22`, `H/sealed-layout.log:1–5`).
3. **An early exit requests Download immediately.** PID1 first establishes
   the guardian, allowing 3 s for readiness. Startup failure there parks.
   After releasing the observer PID1 checks it every 50 ms, ending on
   exit even before the 150 s pre-epoch ceiling. It requests `D` and parks.
   The guardian can also break on channel hangup before that message.
   Its unpromoted 165 s cutoff and 820 s alarm are upper bounds. Neither
   inserts a delay after child death (`B/init.c:251–301`, `B/board.inc:14–17`,
   `B/guardian_end.inc:2–33`, `B/guardian_prefix.inc:5–18`,
   `B/board_guard.inc:64–115,120–131`, `B/ram_guard.h:15–22`).
4. **Only the guardian asks for this destination.** Before the early alarm
   plus 5 s it checks the reboot-mode driver, supported modes and DT cell
   including Download magic 21. Failure exits 73. Success calls
   `RESTART2("download")` and a returned call exits 74. The kernel runs
   restart notifiers and the matching NVMEM reboot-mode writer before
   restart. There is no receipt that these handset checks or the write
   succeeded (`B/download.inc:1–3`, `B/board.inc:108–168`,
   `I/kernel/.config:4300–4302`, `K/kernel/reboot.c:101–107,288–299,788–796`,
   `K/drivers/power/reset/reboot-mode.c:82–115,214–215`,
   `K/drivers/power/reset/nvmem-reboot-mode.c:20–40`, `O/terminal.json:1`).

### What changed since SK02

[SK02 run 2](S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) reached
`HEALTHY_12H` with the same symlink, static init and static transport.
It waited until guest +32 s, initialized the switch monitor, bound USB,
authenticated the peer and only then ran `station()`. It had no early
dynamic filter. Its signed hello recorded one route write. The first
event stamped guest 37.253 s arrived 64.207 s after host launch.
This illustrates the boot and delivery overhead without assuming a fixed
boot time for BV2 (`S/init.c:190–225,293–297`, `S/board.inc:694`,
`E/consumed.json:1`, `E/event-00.json:1`, `H/checks.jsonl:5`,
`R/s22plus_early_station_v1.py:38–64`, `H/host-usb.jsonl:9–12`,
`H/provenance.jsonl:1–3`, `S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md:3–7`).

BV2 added the panel module, L1 rules, filter, clock helper and six
libraries. Shared members changed only for the study binding, init,
brcmfmac and the PC-power meter. The USB board code matches SK02 exactly
(`H/provenance.jsonl:3`, `H/comparison.jsonl:3`). Its callers changed.

| BV2 stage after successful filter exec | Ordering and bounds |
| --- | --- |
| WLAN | Absolute BOOTTIME 32 s wait, entry before 60 s, recovery readiness, station including modules and `/network/fw`, station completion before 85 s, authenticated route challenge with 8 s poll and acceptance before 90 s. Failure returns through the observer exit path (`B/init.c:198–201,303–336`, `B/route.inc:22–61`). |
| PC peer | The dock ifindex is checked on the PC at readiness, binding and peer validation. The board verifies a same-boot reply. A missing reply can prevent USB, but this wait requires successful filter and station startup first (`R/s22plus_mainline_task_v1.py:967–974`, `R/s22plus_mainline_m4_v1.py:595–600`, `X/mainline/s22plus_wdt_h0/watchdog_owner.py:1197–1198`, `R/s22plus_early_station_v1.py:80–88,267–290`, `B/route.inc:43–60`). |
| USB | Only after permission and a second readiness check does `mx_begin()` precede gadget setup and UDC binding. The possible single COM_USB write comes **after binding**, during the 120 s peer window, after 3 s continuously unattached and fresh status gates. There is no evidence it ran (`B/init.c:44–62,125,201–211`, `B/board.inc:75–105,235,328–338,495–588,635–648`, `H/checks.jsonl:2`). |
| Diagnostics and watchdog | The module-error and hang fixtures are VM-only. No `/diag` shipped. The authenticated A permit precedes the gauge and watchdog. The coordinator waits until at least +60 s, verifies safety and then loads and opens the 32 s Gunyah watchdog. The panel gate comes later. Neither the panel nor that watchdog explains this early return (`B/init.c:127–136,290–292,326–332`, `H/provenance.jsonl:3`, `B/endpoint.inc:32–61`, `B/board_live.inc:169–185,255–281,305`, `I/kernel/.config:4754`). |

### Why qualification passed and what reproduced offline

The station builder preserves an existing loader entry, adding a regular
file only when absent. L1 adds the executable and its libraries and
inserts the call before the wait. Provisioning retains the donor layout.
Both qualified VMs (1,800 s and 40× 43,200 s) already had the interpreter
as a regular executable file at the ELF path. Its bytes match the board's
`/network/lib` copy. Neither VM tested the dangling link. The VM branches
also substitute USB, module loading, watchdog and poweroff for board paths
(`L/soak12h/build_board.py:204–232,235–247`, `L/base_v2/build_l1.py:71–80,111–113,131`,
`L/base_v2/provision.py:93–122`, `W/sealed/realtime-source.json:1`,
`W/sealed/model-source.json:1`, `H/comparison.jsonl:1–2`, `H/provenance.jsonl:3–5`,
`B/init.c:194–204,326–332`, `B/board_live.inc:169–178`, `B/board_guard.inc:123–130`).

Three diskless ARM64 checks used the sealed kernel on QEMU virt with
no network device. The private RAM subsets retained the respective
filter, rules, libraries and links, leaving out credentials and hardware
payloads. The first two ran the original child routine and the observer
through filter startup. The third exec'd the byte-identical board init as
PID1 with a console observer. These were isolated diagnostics, with no AP
rebuild, seal change or physical return test (`H/subset.py:1–10`,
`H/diagnostic.c:14–50`, `H/arm64.sh:1–7`, `H/pid1-case.py:1–8`,
`H/pid1-probe.c:14–51`, `H/pid1.sh:1–7`).

| Layout | Measured result |
| --- | --- |
| Sealed board | Executable present, interpreter unresolved. Direct exec probe returned `ENOENT` (2), helper 82, observer 83 (`H/sealed-layout.log:1–5`). |
| Qualified real-time VM | Same filter, regular interpreter, `L1 nft rc=0`, observer 0 (`H/rt01-layout.log:1–4`). |
| Sealed layout with original PID1 | Observer 83, guardian 73, PID1 reported 21248 and parked at 5. Both local sockets existed, `/run/net` did not. QEMU lacks Samsung reboot-mode readiness, so this reaches the refusal branch before the physical request (`H/pid1.log:1–7`, `B/download.inc:1–3`, `B/board.inc:108–130`). |

### Reset alternatives and evidence ranking

BV2 changed SK02's forced `panic=0` to `panic=5 watchdog_thresh=5`.
The command line overrides the compiled zero timeout. Soft lockup has
a nominal 10 s threshold, hard lockup uses the buddy detector, and hung
task defaults to 120 s. These are distinct from the service watchdog
(`I/config.diff:1–20`, `I/kernel/.config:603–605,9362–9378`,
`K/kernel/watchdog.c:291,444–449,647–655,904–907`,
`K/kernel/hung_task.c:53,356`, `K/kernel/panic.c:74,719–743,1216`).

On panic the emergency path calls `machine_restart(NULL)`, bypassing
the orderly restart notifier that carries `"download"`. ARM64 restart
can reach PSCI reset. Gunyah's optional restart handler programs a 1 ms
reset and requires its driver. Neither specifies Samsung Download.
Qualcomm SCM's dump-mode setting concerns full/mini dumps. Its default
is off here. There is no observed upload or crash record. Firmware's
destination following an exceptional reset remains unverified
(`K/kernel/reboot.c:93–107,288–299`, `K/include/asm-generic/emergency-restart.h:5–8`,
`K/arch/arm64/kernel/process.c:130–144`, `K/drivers/firmware/psci/psci.c:309–324`,
`K/drivers/watchdog/gunyah_wdt.c:136–148,190–202`,
`K/drivers/firmware/qcom/qcom_scm.c:39,139,153–158,2842–2853,2883–2884`,
`H/host-usb.jsonl:1–6`, `C:262–274`).

| Rank | Explanation and discriminating handset evidence |
| --- | --- |
| 1 · strongest | Filter exec failure followed by a ready guardian. It reproduces through guardian entry and explains the early Download path without a timeout. A same-boot exec error plus PID1 status 21248 and an orderly Download reason would identify it. Status 83 alone also covers other helper failures (`B/init.c:85–88,293–301`, `H/pid1.log:1–7`, `B/download.inc:1–3`). |
| 2 · possible earlier exit | Failed observer namespace or local socket setup could take the same return path first. Observer 20 or 21 would distinguish it. A failure before guardian establishment parks and would require a separate reset mechanism (`B/init.c:183–192,251–277`, `B/board.inc:14–17`). |
| 3 · unresolved | A pre-PID1 boot failure, panic, lockup or external watchdog followed by firmware fallback needs a boot-stage trace, matching panic record or reset latch tied to N. The reset code above supplies no direct evidence of that chain (`O/terminal.json:1`, `C:224–227,262–274`). |
| Disfavored | A peer, station, gadget, COM_USB or later watchdog fault requires passing the broken exec and reaching later time gates. A valid same-boot route witness, USB hello or watchdog permit would contradict this ordering diagnosis. None was recorded (`B/init.c:192–221`, `B/board_live.inc:257–281`, `H/checks.jsonl:2–4`). |

I made no Android-side read. The useful read would be an already retained
bootloader reset-history entry identifying **the N → Download transition**,
including an orderly reason versus panic or watchdog and a boot-sequence
identifier. A current Android boot reason alone cannot identify that earlier
transition after original A. The N kernel has pstore disabled. Leave the
trigger unknown without direct evidence (`I/kernel/.config:8637`,
`O/terminal.json:1`, `C:224–227,262–274`).

### Proposed fix and qualification

At close, no fix or reseal had been applied. For a separately authorized derivative,
change just the root
`/lib/ld-linux-aarch64.so.1` link target to
`/network/lib/ld-linux-aarch64.so.1`. That executable already exists.
Keep the separate supplicant-root link to its own bound `/run/net`.
Keep filtering before network listeners, WLAN permission before USB,
the one-write gate, watchdog and guardian ordering unchanged
(`H/comparison.jsonl:4–6`, `B/init.c:192–205,303–322`, `C:72–78,119–122,249–255`).

1. Unpack final AP again. Check the member delta, ELF interpreters and
   recursive library resolution in the actual pre-mount root and later
   supplicant view. Keep this image as a failing fixture. Require the
   corrected board layout to load the real rules before `/run/net` exists
   and to fail closed on an absent interpreter or rejected table
   (`H/provenance.py:23–61`, `H/sealed-layout.log:1–5`, `C:249–255`).
2. Use that layout in ARM64 qualification. Check allowed and denied
   traffic, station, spent-route refusal on re-entry, USB ordering,
   panel success and refusal, both watchdog endings and the real-time
   and full-model runs. Repeat the final isolated parse, seal, binding
   and independent review for changed inputs (`C:15–18,35–43,72–78,229–234,268–274`,
   `L/base_v2/provision.py:93–112`).
3. Any future handset comparison needs new authority. The current one
   is spent. Its first useful witnesses would be the authenticated
   pre-USB route request, same-boot USB hello and observed OLED state.
   No short trial or repeat is authorized here (`C:11–13,35–49,72–79`,
   `R/s22plus_early_station_v1.py:116–125,267–290`, `O/terminal.json:1`).

## Root interpreter repair and board layout qualification

**19 December · H0 only.** The operator selected the link-only repair.
The private root for the successor is `N = P/s22plus-bv2-12h-board-2`,
with VM evidence in `Q = N/qualification`. In this section `V` means the
new checkout's `workspace/public/src/scripts/revalidation`. The earlier
prefixes still identify the first operation and its frozen source snapshot.

### One changed member

The builder now directs the early root interpreter to
`/network/lib/ld-linux-aarch64.so.1`. Re-encoding the consumed board with
that single target change reproduced the new packaged initramfs byte for
byte. Its 109 members retain order and modes. PID1, all libraries, modules,
firmware, kernel, DTB, station identity and the public BV21 domain are
unchanged. The supplicant's private root still resolves through its own
`/run/net` mount. The filter, WLAN witness, USB gate, watchdog and guardian
ordering are unchanged (`L/base_v2/build_l1.py:75–95`,
`L/base_v2/provision.py:36–55,163–198`, `L/base_v2/seal_bv2.py:154–167`,
`B/init.c:183–205,303–322`, `N/board-repeat/build-sk02.json:1`).

### How the VM now catches the fault

The board and VM start with the same pinned, inert board02 archive.
VM substitutions cover public identity slots, the simulated coordinator,
virtio station and lease scripts, peer-specific rules and time helper.
The original station ELFs, modules, firmware and library links remain in
place. Simulated setup, radio scripts and panel data are materialized
in guest RAM after filter exec. An initial H0 attempt exited 87 when
PID1 read the simulated diagnostic selector before the observer created
it. The VM now reads the same public selector from memory at that point
(`L/base_v2/provision.py:36–87`, `Q/short01/serial.log:245`,
`Q/rt02/init.c:110–125,145–153,210–214`).

The final AP check locates the unique embedded archive in the verified
BOOT and checks four views. The early root has no `/run/net`. The station
has its bind mount and exported library path. The WPA chroot has its own
loader link and bound station subtree. The service view uses normal root
library directories. Resolution stays within those views, including
recursive dependencies, with no host library fallback. An unsupported
search rule, wrong ABI, missing interpreter, unresolved dependency, loop
or layout mismatch stops qualification. The failed first AP remains a
negative fixture. Keep this check while startup depends on packaged ELF
paths and review it when namespaces, ABI or loaders change
(`V/s22plus_bv2_layout_v1.py:24–221`, `tests/test_s22plus_bv2_layout.py:23–107`).

The board, 1,800 s VM, 40× VM, short binding trial and panel-refusal VM
all yielded layout digest
`d3f7804ec2a2fc567639ff36b5144082c512df460d860bbca785e818ae0c2a73`.
The check covers 63 ELF objects, with 13 relocatable modules and 50
resolved userspace objects. The launch check was also rerun against the
unchanged trial inputs after its addition. The seal compares the actual
trial archives to the final AP (`L/base_v2/qualification.py:11–31`,
`L/base_v2/seal_bv2.py:154–192`, `N/sealed/qualification.json:1`).

### Failure and packet checks

* A missing interpreter produced errno 2 and helper exit 82. A rejected
  table produced nft return −1 and exit 1. Both returned unarmed before
  route or USB, with zero rows. The VM guardian can power off before
  PID1 prints its wait status, so these two fixtures report the failure
  in the waiting observer (`Q/missing-02/console.log:2–4`,
  `Q/reject-02/console.log:5–7`, `L/base_v2/layout_cases.py:36–85`).
* The isolated packet test used the actual board rules and time helper.
  It accepted bound HTTP, SSH, DHCP and the station witness, rejected the
  other HTTP peer, LAN access to USB control, an unrelated UDP port and a
  duplicate ruleset. One cold step and two slews passed. Both virtual NICs
  were on an internal QEMU hub (`Q/network-01/console.log:2–21,49–50`,
  `Q/network-01/result.json:1`, `L/base_v2/layout_cases.py:20–33,55–68`).
* Spent permission denied re-entry. A panel error kept the short guardian
  and armed watchdog without promotion. Both RAM guard modes recorded
  one promotion and 21 refusals with no duplicate (`Q/spent02/refusal.json:1`,
  `Q/panel03/refusal.json:1`, `N/sealed/ram-0.json:1`, `N/sealed/ram-1.json:1`).

### Resealed candidate and timed checks

| Artifact | SHA-256 |
| --- | --- |
| BOOT | `444a189e81c0c6e7697efae7887e57e00ce19a5655207304d5434d7792fcc92a` |
| AP | `0257cacc525d1de184d26231b5f0af8765937aa2b6c30fece94e6233b550eca9` |
| `N/sealed/qualification.json:1` | `5eec0c59cc27df18e7192c933c61327e3b40dd75eca83f6c81269593d63c8917` |
| `N/sealed/delivery.json:1` | `08b826cecfcb017421dc93bdc328f694dc623e523c5f2b34052e77bf45cb099a` |

Both packages matched. There were 20 loader cases, 1,051 aligned copy
cases, successful EL1 and EL2 entry, and EL3 rejection. The isolated Odin
parser returned `ODIN_ACCEPTED_AP_NO_DEVICE`. All four mechanical classes
passed. The two modules needing human review match the consumed board
(`N/carrier/package/result.json:2–70`, `N/carrier/loader-tests/result.json:2–230`,
`N/carrier/entry-tests/result.json:2–34`, `N/carrier/odin/result.json:1`,
`N/review-inputs/mechanical.json:1`, `L/base_v2/seal_bv2.py:154–167,202–220`).

| ARM64 VM | Observed seconds | Samples | H / S / U | Wraps | Shutdown kicks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same-boot binding | 305.125 | 11 | 6 / 6 / 2 | 0 | 62 |
| Real-time 1,800 s | 1,805.109 | 61 | 31 / 31 / 7 | 1 | 362 |
| 40× model of 43,200 s | 1,080.231 | 1,441 | 721 / 721 / 145 | 45 | 8,643 |

Each used one permit, with zero transient misses and verified shutdown.
Only the model returned `HEALTHY_12H`. The 1,800 s and model traces passed
authenticated replay against repeat builds with identical archive digests
(`Q/binding02/trial-rfrpyadr/verified.json:1`, `N/sealed/realtime.json:1`,
`N/sealed/model.json:1`, `L/base_v2/seal_bv2.py:28–103`). This still leaves
handset station and USB attachment, actual panel darkness, 12 h endurance
and wedged recovery unproved (`C:94–115,224–234`).

### Successor admission

**PENDING_CONTRACT.** The registered successor directory is
`P/s22plus-bv2-12h-attended-h0-20261219-2`. It has not been created.
The new catalog pins the closed BV21 operation as predecessor and
preserves the first catalog byte for byte in
`s22plus_v2_bv2_12h_run1_catalog.json`. SK02 supplies the unchanged
identity. Run 1, its seal, approval, grant, operation and closure remain
in place (`V/s22plus_v2_attended_registry.py:724–816`,
`V/s22plus_mainline_m4_v1.py:778–812`, `T/closed.json:1`).

Ordinary preparation requires adoption. Its final inspection validates
the current binding again. Both inspection and the registered
`attended.py prepare --study BV2-12H` returned only the missing
base v2 adoption prerequisite. No successor task, approval
line, D0, grant, dispatch or device action was produced
(`L/controllers/fyg8_attended/attended.py:18–51,95–99`,
`V/s22plus_v2_attended_registry.py:818–850`,
`V/s22plus_mainline_task_v1.py:710–736`,
`P/s22plus-bv2-12h-review-v195-20261219/inspect-pending.log:1`,
`P/s22plus-bv2-12h-review-v195-20261219/prepare-pending.log:1`).

Revision 166 authorized one operation after SK02, and N was transferred
once. For another launch the operator would need to select the corrected
successor after the healthy BV21 closure in `C:35–43` and
`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md:3509–3519`, update
the incorporated capability digest, then bump `AGENTS.md:3–5` and its
DETAILS pin at `AGENTS.md:35–36`. The existing FYG8 target link can remain
if the study name and exception anchor stay unchanged
(`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md:53–58`).
The adoption reader must match those reviewed successor terms before
refreshing the contract-bound receipts and preparing a task. No contract
bytes changed here (`V/s22plus_v2_attended_registry.py:818–834`).

### Independent review and regression results

An independent Codex reviewer returned **PASS_GO**, findings `[]`, on
all three scopes against `2a2c0232b3`. The reviewed code and catalog diff
is `adacd315772370032d2319a483cddec7377232428c40608b536e7b66403cc013`.
The review bundle is `P/s22plus-bv2-12h-review-v195-20261219`, with
`delta.json:1` SHA-256
`21df544df444ba63ce07747a9352fa792fff0cd7dcb7cd309a663c13ee1d4252`.
The three readers verified their ordered source lists. The resident
worker did not change. BV2 remains excluded from automatic admission.

| Record | Sources | SHA-256 |
| --- | ---: | --- |
| [Attended capability](../../workspace/public/src/device-action/bindings/s22plus_v2_bv2_04829a1fb6b74160173c1ca9cf35ebfd885208f28b6d4f62f42f61235cb2a0a5_review.json) | 178 | `9b73b826e97b426993d494cc7f60b95c816efbb08acb817275a5b94df1f524f9` |
| [SESSION V1](../../workspace/public/src/device-action/bindings/s22plus_mainline_autonomous_session_v1_review.json) | 187 | `89d4962db8ef199c55ce400a584b89c9a6921c0a621006e0f9dd1767b04449da` |
| [Selected terminal v195](../../workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_v195_review.json) | 276 | `97cc19be71700b19d846aedb793c2c0da8a024093b468be5b5b39b4859370f3d` |

The reviewer noted that the initial spent-contract test would also have
failed on missing markers. The revised fixture keeps both digest links
and all markers valid while varying just the predecessor
(`tests/test_s22plus_base_v2_registration.py:131–151`). All 393 focused
tests passed, comprising 50 base/layout, 70 studies, 99 cycle, 113
terminal, 44 recovery and 17 additional LINK02 tests. The ARM64 gate
table covered 1,962 witnesses and 1,955,520 comparisons. Private logs
are in the bundle's `final-tests/` directory.
