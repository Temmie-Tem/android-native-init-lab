# FYG8 base v2 · integrated L0 and L1 · 18 December 2026

**H0 only. No activation or device authority.** Merge `892f888c32`
joins the [BV21 telemetry board](S22PLUS_BASE_V2_DESIGN_H0_2026-12-18.md)
at `6a6a2d817b` and the [original L1 study](S22PLUS_BASE_V2_L1_H0_2026-12-18.md)
at `2a6776a1b2`. Git reported no textual conflicts. The L1 overlay still
selected the older fixtures and compiled the 324-byte SK02 meter. It now
takes the 336-byte BV21 source and header from the same verified directory,
binds the new power module and uses authenticated BV21 replay.

## Contract delta for independent confirmation

Only the [inactive draft](../operations/S22PLUS_BASE_V2_CAPABILITY_DRAFT.md)
changes. The private `contract-integration.patch` is the exact diff against
`6a6a2d817b`. The [routing proposal](../operations/S22PLUS_BASE_V2_ROUTING_PROPOSAL.patch)
and all active contract bytes are unchanged.

* **L0** replaces the board record and BOOT pins and names brcmfmac
  with completion recheck enabled. Keep the existing USB pull schedule
  and retain each authenticated tail on the management PC. Unknown
  crash causes stay unknown.
* **L1** binds the protected Image, resolved config, board record and BOOT.
  State all three default-drop policies, first-valid clock step and later
  slews, short polling budget, buddy and hung-task behavior, absence of
  pstore and the changed VM cases.
* **L2** specifies two bounded slots for later crash evidence. Design
  only. No exception for a new write or change to the first nonce test.
* No change to L3, L4, Android return, the 72-hour condition, attendance,
  authority, recovery ownership or no-replay.

## What changed in the images

All private paths start at `workspace/private/outputs/s22plus-base-v2-h0-20261218/`.
The isolated L0 build is `recheck-board01/`. The L1 build, trials and
receipts are under `integrated-kernel/`. Hashes are SHA-256.

| Object | Digest |
| --- | --- |
| L0 archive | `610cb23c02488661b62ae939af16a4c87bd2f0bf44647d20f1076a0e4078f32f` |
| L0 BOOT | `37bae1e5b43a70df499d1fe25eb6184f95aa58b083ebb584289a24a6dbaaee82` |
| L0 AP | `e61a8f59373ab1610fc98aa11e7672531d2b13aa98fb440a30f5f4ad5e5dfcc1` |
| L0 manifest | `40db5ccc43be7f69fdf8449aefdbcb92383a1c74728d44c0a0ecf55059de3bb5` |
| Protected Image | `feb2fb3f88c2f1b0e38363ce73b608104b591364488ff06b2df58e2a8eb0e39d` |
| Protected config | `f7e65db3501aa6150bd649c6a12db462198b08640ab76b359491c3dd91ccc7b8` |
| Module inventory | `db63d678969077ca41cbbc6147e9aeda520d237bae99e2a1ccafd02c97d3410c` |
| Combined init | `bd61041d0de66d521c959656565a38965315414fe05a8afc3bbe572caef113e0` |
| Board time helper | `5530523f14e0ad29d3d7fb5b651aeac7cdfd137db04413d28f4e5eef2efd3ced` |
| Board rules | `55fcfcc3eb7441b9c3b0af411031ca07a49e96365115388bad48a521f45fe5fe` |
| Combined archive | `f05f0922e16992053b9f145d31830a9ccc744f9a27a6bc9e9e9ee5c777c0f991` |
| Combined loader | `664b05884f2ecf4accb5c0168790829a4327d2255943bc226f37a3debb780a69` |
| Combined BOOT | `784d7589ceb26c0c3d06b96d3f7f084403ebf0771764e55ea95737a38f3b95db` |
| Combined AP | `538cc649151977819fc37fb4a9af6060745f544d628b4c33c26e3ed18c722694` |
| Combined VM archive | `8935c7fe6196f49ab839c31191194f2b3b68a05c811f6be4b29f78dcf9cbe5da` |

The [L0 overlay](../../workspace/public/src/platform/base_v2/build_l0.py)
rejects a donor other than `2bdde2fb8c49e5d478006f0477d8b826ff9ae962d40239316d5ca0334945a335`.
Only `network/modules/brcmfmac.ko` changed among 100 entries. Repacking
the prior archive after that one replacement reproduced the new bytes,
including order and metadata. The new hash is
`a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a`.
The unchanged station passes no parameter override. The retained
`wifi-ab` report at `883af957f9:docs/reports/S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md`
showed recovery of missed interrupts and late producer indices in a model.
A 1,000 ms late marker still stalled. The station VM uses virtio and
cannot establish a handset fix or the cost of completion polling.

The [kernel](../../workspace/public/src/platform/base_v2/build_l1_kernel.sh)
reproduced the L1 Image and config from the retained performance sources.
The [module build](../../workspace/public/src/platform/base_v2/build_l1_modules.sh)
applied the pinned patch from that same Wi-Fi commit in private output and
matched all 13 board modules, including brcmfmac, r4 and the BV21 power
reader. An initial whole-port build also produced two unused vendor modules.
The final recipe selects only the required brcmfmac and WCC targets. No
unused module was packaged. The [L1 overlay](../../workspace/public/src/platform/base_v2/build_l1.py)
adds nine files and changes init. Only the VM forces a DHCP renewal.
Both board archives reproduced on repeat builds. Each carrier passed 20
loader cases including kernel handoff, 1,051 copy cases, actual QEMU EL1/2
entry and EL3 refusal. BOOT and AP matched across two packages per carrier.
The [packager](../../workspace/public/src/platform/base_v2/package_l0.py)
uses the retained RAM layout and rederives L1 Image geometry, config and
placement. Both boards retain inert identities. Neither can serve live.

## Clock and evidence handling

One [SNTP worker](../../workspace/public/src/platform/base_v2/l1_time.c)
starts after the station witness and before watchdog open. It closes
inherited descriptors, exits with its coordinator and has no restart path.
Five BOOTTIME slots 60 s apart use the bound private LAN peer. Validate
source, origin, framing, timestamps, leap and stratum as in L1. A failed
sample never consumes the first step. The first successful CLOCK_REALTIME
set consumes it. Only ADJ_OFFSET_SINGLESHOT follows, with STA_UNSYNC still
set and no RTC write. This source lacks cryptographic authentication.
A bad peer can misdate logs and affect wall-clock consumers. Deadline,
watchdog and grant checks never rely on it.

The [PC collector](../../workspace/public/src/platform/base_v2/host_tail.py)
uses the existing fsynced raw log and authenticated USB replies. It retains
up to 32 rows per accepted pull in exclusive per-trial files with boot ID,
sequence, trace-prefix length and SHA-256. The L0 manifest reconstructs both
snapshots from the unchanged prior VM trace in a fresh directory. L1
records them during observation. Replay verifies the snapshots independently.
For a fresh standalone L0 service run, use the same `host_tail.capture()`
context around `build_l0.qualify(src)` that the L1 builder uses. The
standalone builder by itself records raw transactions only.
An abrupt end leaves the earlier snapshot available even when the full run
cannot pass. Before the first pull there may be no rows. After it, up to
one pull interval plus detection delay can be missing. No new polls or
device-side crash code. A VM panic notifier supplies direct evidence only
in the isolated fault fixtures. Their host records bind reason, old and
new boots and raw console. Never join these reasons to a service boot.
A handset loss without direct evidence leaves the reason unknown.

No pstore carve-out is available. After L2 qualification only, propose
one named preallocated 32 KiB native_data file. Alternate two 16 KiB
slots with a version, release, boot ID, generation, row count, last 32
binary BV21 rows (10,752 bytes), optional witnessed reason and checksum.
Write during normal progress at most once per 300 s within an explicit
budget, including journal and metadata. Sync and read back the inactive
slot before advancing. Read both on next startup under read-only noload,
keep the latest coherent generation, report torn or stale state and
preserve the prior valid copy. No panic-time I/O, replay, raw access,
new mount or logging during the initial nonce test. No L2 implementation.

## ARM64 VM qualification

Retained ARM64 QEMU with two virtual CPUs, restricted loopback-only service
probes and internal guest-only packet tests. No physical NIC, handset,
external network or mounted disk. Firmware, charger, panel and Gunyah
hardware behavior and physical Download or Android recovery remain open.

| Fixture | Evidence |
| --- | --- |
| Firewall, `net02` | All three policies read back drop. Both authorized WLAN TCP services replied. Wrong source and LAN access to USB control produced two input drops. DHCP and station witness UDP passed. Unlisted UDP failed. Recreating the table failed without replacing it. |
| Time, `net02` | With wall time initialized to 300 s, a bad origin left zero correction. The next reply stepped to 2040, pending correction zero. Two slews of 1,000,979 and 1,000,140 µs fell to 999,479 and 998,640 µs after 3 s. The last attempt reported unavailable after link down. |
| Direct panic, `direct01` | Trigger to panic 0.017 s, panic to PSCI reset 5.005 s, reset to new PID 1 1.920 s. |
| Soft lockup, `soft01` | Preemption disabled, interrupts enabled. 12.691 s, 5.004 s and 1.711 s respectively. |
| Hard lockup, `hard01` | Interrupts masked on one virtual CPU. Buddy panic observed at 18.219 s, then 5.004 s and 1.792 s. These host intervals include notification and emulation latency. No all-core or hung-task induction. |
| Panel refusal, `refusal01` | Packet-two failure produced an unpromoted armed return at 60.564 s with zero samples. |
| Service, `vm02/trial-qgg2p6js` | Filter installed before USB listen, 27 station stages, panel DONE before promotion. 305.096 s, six HTTP replies, six SSH banners, two USB pulls totaling 4,008 bytes, one renewal, no miss or fallback. Five unanswered time queries did not block service. |
| Telemetry and stop | 11/11 authenticated rows matched synthetic voltage, signed current, SOC, temperature, raw charger detail and all four status classes. Ages 26–28 ms. Host snapshots held 1 then 11 rows. 62 modeled kicks, clean disarm and unarmed return at 368.750 s. |

The final `integrated-kernel/board01/manifest.json` SHA-256 is
`43dd972f998efbe969085e5fab5f9c73b4351a4c19ea66a64910a385443bfb9a`.
It includes 74 direct inputs, links to per-member records, both tails,
service replay, the L0 manifest and five companion cases.

The VM service uses a synthetic battery and panel model. The combined
service archive excludes the [VM-only fault module](../../workspace/public/src/platform/base_v2/l1_vm_fault.c).
The [fault harness](../../workspace/public/src/platform/base_v2/l1_vm.py)
uses the same Image with minimal init, one trigger, emulated serial panic
notification and a new boot ID after PSCI reset. No timing claim for Gunyah
or physical recovery follows. Service tests cover banner availability only.
The real station driver, battery bus, panel and recovery path still need
separate handset qualification under an adopted scope.

## Reproduction and checks

Use the following order in the base-v2 worktree with the pinned round-3
inputs present and fresh destination names as shown. Existing evidence
is exclusive. Preserve it. These are H0 recipes only. The service and
loader-entry harnesses require local sockets. The case folder printed by
the service command replaces TRIAL.

```sh
L=workspace/public/src/platform/base_v2
nice -n 19 python3 -B "$L/build_l0.py" board recheck-board01
nice -n 19 python3 -B "$L/package_l0.py" loader recheck-board01
nice -n 19 python3 -B "$L/package_l0.py" package recheck-board01
nice -n 19 python3 -B "$L/verify_l1.py" wifi
nice -n 19 bash "$L/build_l1_kernel.sh"
nice -n 19 bash "$L/build_l1_modules.sh"
nice -n 19 python3 -B "$L/build_l1.py" board board01
nice -n 19 python3 -B "$L/package_l0.py" loader integrated-kernel/board01
nice -n 19 python3 -B "$L/package_l0.py" package integrated-kernel/board01
nice -n 19 python3 -B "$L/build_l1.py" vm vm02
nice -n 19 python3 -B "$L/l1_vm.py" network vm02 net02
for mode in direct soft hard
do
  nice -n 19 python3 -B "$L/l1_vm.py" "$mode" vm02 "${mode}01"
done
PYTHONPATH="$L" nice -n 19 python3 -B -c 'import build_l1 as l, panel_refusal as case; l.bind(); case.run(l.HOME/"vm02/vm", l.HOME/"refusal01")'
nice -n 19 python3 -B "$L/verify_l1.py" TRIAL
```

The [collector](../../workspace/public/src/platform/base_v2/verify_l1.py)
checks source receipts, archive repeats, embedded inputs, probe timing,
authenticated rows and saved tails. Build receipts include absolute paths.
The existing FYG8 checklist applies to ARM64 ABI, layout, wire, raw evidence
and failure attribution. Those checks covered the VM path. Live controls
and retention across a hardware reset remain unconfirmed.

All 23 focused tests passed, including [radio drift, time order and truncated
trace tests](../../tests/test_s22plus_base_v2_integration.py). The SK02
suite passed 15 with one unavailable historical fixture skipped. Both the
branch baseline and this round reported the same 432 documentation test
outcomes, including 23 failures, 16 errors and 24 skips. No changed outcomes.
