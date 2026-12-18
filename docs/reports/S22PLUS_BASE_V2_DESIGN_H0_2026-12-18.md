# S22+ base v2 design and L0 integration · 18 December 2026

**H0 only, draft, all layers inactive.** SM-S906N / g0q / S906NKSS7FYG8.
The [single capability draft](../operations/S22PLUS_BASE_V2_CAPABILITY_DRAFT.md)
contains the proposed conditions. The [routing patch](../operations/S22PLUS_BASE_V2_ROUTING_PROPOSAL.patch)
adds two informational links only. No contract bytes were activated. No
handset access, live runner, enrollment, grant, external network or download.

The first useful unit is one short RAM boot with the same Linux, DTB,
station and watchdog path as the successful soak, plus mandatory r4.
The product destination is installed Debian as host PID 1. A RAM probe
image does not provide a persistent server or a general SSH login.

## What was actually reused

All digests below are SHA-256. Worktree base `a4493b1a8b` is the rev 164
docs-cleanup draft. The run-2 report exists on the main checkout at
`790ecc7912:docs/reports/S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md`, outside
this branch. Its owner ran at `b2a8e6014b`. The retained carrier record
has digest `e65fe5bdab081cd000e1186c015a32cab946a8e7ffd741f4d6af622f3a72b02b`.
The consumed AP was `a7c77e76897a279ab546a438b2a60044b81ea9dde2d8010ca945a0f861bc618e`.
The twelve-hour trace recorded 721 HTTP checks, 721 SSH banners, 145 USB
pulls, 1,441 samples and healthy A return. Display state was unobserved.
The old payload has no r4 module. A lit splash is plausible, not measured.

| Capability and evidence | Exact source or retained bytes used to make the decision |
| --- | --- |
| [Base v1](S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) and [SMP8](S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md) | `d79477b0b7` AP `c3a0853436e727b516746a659e0c07ea734f77a0769419d7b530c068f3a344da` and `82b465f0f1` SMP AP `2e76657f19bcaeca1275f75c27b06740d305823eea1925348a4503c10e3a9c87` proved installed read-only Debian and key-only SSH. Only the SMP DTB is used directly, `2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19`. |
| [Performance family](S22PLUS_SERVICE_PERF_2026-12-14.md), `a5f7bf7e54` | SK02 Image `3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c`, config `c10c95e33f7952108205a06da8f877fb60d772ff4a7ce15cfba6966320b71911`. 7.2.11-g0q-ram-h0 defaults to schedutil. No CPU cap, clock/domain sweep or governor writes. |
| [Watchdog and hands-off W3](S22PLUS_W3_USB_2026-12-13.md), `0da499ed86` | Run-2 lifecycle `reg.ko` `a70a96a4a3bbca77b18c0fb3b46f14252bc80e05ceeba3b3e962139d87025295`, Gunyah `driver.ko` `3dde355986e45b799119c46e099d41d5bda0547d82edc91db0ed83921c87c24a`. SK02 extracts the coordinator and Download guardian from retained `long/owner.c` `736fd778985677684cfbbaab5c601a57e6eb7da1226d1f683eb79759f48444d7` and `long/io.c` `35e4b4f7d987a521e2878caee8196833a54bf1b221bd3b3bbc1bb495b40fce31`. |
| [Session OLED](S22PLUS_SESSION_OLED_2026-12-14.md), `60138f8673` | r4 `g0q_dsi0_panel_off.ko` `b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6`, unchanged session reader `ec89fbe5d525622b9d50641348e991300045b7fd66679db0841c4b635620f19c`. Two earlier DONE results, one visual observation. |
| [USB route](S22PLUS_MAINLINE_MAX77705_ROUTE_H0_2026-11-25.md), `807c012dd2`, and SK02 station | Exact `board.inc` `370f7fb827756be111c125857b60a35b982d7ca5df86eb3ab7063562108ab515`, relay `c2cec71131523612834329f9a14878245c1803c3bd7a5ba3294405667d199a92`. Conditional COM_USB, USB-first STA1. |
| Wi-Fi, SSH, HTTP and ring, `4c927c4ccf` | Run-2 build receipt `8397459d2c8404e974015eccde63dffa1d4ca764eabc73a0ba882272c592567e`, station `0bad9253323c08fc5a0bbd96cd8b77ba218282aa7c963dfe1b25a008e5545baf`, sshd `92ab0b03133151a40e95fabd42059450ed00ba4de0e07e8f2b73ce320f2bb077`, generated endpoint `f981b67b70b7b7c9e681a272e00adb431d9a652390ba61600669c734ec02b13f`. |
| [Soak diagnostics](S22PLUS_V2_SOAK12H_DELIVERY_H0_2026-12-17.md) | Meter `9c0306ec235ff4e0e1b1a890d9875daaa96a446f97239b5a1abd6dafa2697d48`, PC power module `f279fe7a26e6f3d087d7b5b2c6115e74a284ef7cac7b7dcd5c343db3c3cf208d`. 17 CPU zones, battery, link/lease, watchdog, memory and log counters. No skin sensor guarantee. |

## Integrated L0 + L1

The [integration record and contract delta](S22PLUS_BASE_V2_INTEGRATION_H0_2026-12-18.md)
supersede the build identities below. The recheck-only L0 replaces just
brcmfmac. The combined board uses the protected kernel, that same module
and the BV21 meter. Its PC observer keeps authenticated USB snapshots.
Neither archive carries working board credentials.

## Round 3 L0 · BV21 battery telemetry

**H0 passed on fixtures. No device admission.** The board and VM share the
[acquisition decoder](../../workspace/public/src/platform/base_v2/battery.inc)
and [wire and module changes](../../workspace/public/src/platform/base_v2/battery.py).
The previous SK02 version, 324-byte layout and signed traces remain intact.
The 336-byte BV21 row appends VCELL in µV, acquisition completion BOOTTIME
in ms and the full charger detail byte. Signed battery current in µA,
SOC percent and temperature in m°C retain their original units. Reuse
the station's per-boot MAC derivation with an authenticated new response
version. Old and new parsers reject each other's layout.

The pinned PC meter now performs 11 acquisitions, 30 seconds apart, within
the short observation only. After the existing adapter and chip checks,
a temporary, kernel-arbitrated client reads only MAX77705 DETAILS_01
(0xb4 at charger address 0x69). No bus scan, interrupt clear, charger probe
or charger write. The address follows FYG8 `drivers/mfd/maxim/max77705.c`
line 77. The retained vendor charger source `max77705_get_charger_state`
lines 177–208 maps the low nibble. Preserve the raw byte, distinguish
charging, full, not charging and discharging, and fail on unknown states,
charger watchdog expiry or read failure. This is charger-reported state,
independent of net battery current and SOC. It does not certify termination.

The helper publishes immutable readings by ordinal. Each ring row consumes
the corresponding reading and rejects age ≥5 s. The coordinator stops
feeds on publication age ≥35 s. Replay checks timestamps, byte consistency,
range, sequence and MAC. The [verifier](../../workspace/public/src/platform/base_v2/verify_l0.py)
retains each decoded row in `battery_samples` alongside the authenticated
trace receipt. This is short-window functionality. A missing or slow
hardware source must fail closed.

**Private evidence.** Paths are relative to
`workspace/private/outputs/s22plus-base-v2-h0-20261218/`. The new manifest
is `telemetry-board01/manifest.json`, SHA-256
`a70c0ac1903d19f34d0e6d34fc209fe3ecd717efc7121d8f47205ddc1694e8ff`.
It supersedes the historical build for this comparison only.

| Object | SHA-256 |
| --- | --- |
| ARM64 meter module | `e9fc9d6dbcf694d3c4c1b6f6a045bde1ae32900710098dfa4e08deaae49647e5` |
| Board init | `80ca700f21e9a50467f49cbde56cd6a2592ceac5d9fe2ea13eeb12bdfe79d362` |
| Board archive | `90c5af6e8143aa402365d555e517491243b2307353a131ddf75e1e5bce28782d` |
| BOOT | `4f2dda9cf9ae015901af97620b53b6339571dbdd505c2007135a9f6c99c85018` |
| AP | `71fc84491973b1d35bf41fc9302388b43433a9ea9d17438cdf590abfe626d02c` |
| VM archive | `a841d3d3767474fd262ebb4fe00f81de098a90eb83f784d7b6fa1cf789a72e0c` |

Both guest builds reproduced with the same fixture inputs. The meter
module matched its repeat, both BOOT and AP packages reproduced, 20 loader
cases and 1,051 copy comparisons passed, and QEMU entered EL1/EL2 and
refused EL3. [H0 identities](../../workspace/public/src/platform/base_v2/h0_identity.py)
use public, deliberately insecure VM vectors. Board TLS and SSH identities,
SSID and station configuration are inert placeholders. This package cannot
be used for live service. No management or signing keys were generated,
copied or read. The VM used restricted loopback only.

* `telemetry-vm01/trial-9f65630s` completed 27 station stages, panel DONE,
  305.174 s observation, six HTTP replies, six SSH banners and two USB
  pulls. No misses, reset or fallback. All 11 synthetic rows matched the
  programmed sequence. Voltage ranged from 3,906,250 to 3,918,750 µV,
  current from −6,250 to +31,250 µA, SOC from 96 to 98%, temperature
  31.0 °C and age 46–48 ms. All four charger states appeared. The owner
  logged 62 modeled kicks, disarmed and returned unarmed at 368.905 s.
* `telemetry-refusal01/trial-2jbqrs6s` injected a modeled panel packet
  error. The guardian returned armed and unpromoted at 60.153 s with no
  rows. No physical DSI, charger bus, charging regulation, Gunyah reset or
  automatic Android restoration was tested.
* The 13 focused tests passed including the [new telemetry and key directory tests](../../tests/test_s22plus_base_v2_telemetry.py).
  The SK02 suite passed 15 and skipped its unavailable historical run-1
  fixture. No live wire, decoder or current owner was changed.

## Initial build and replay (9ca24f39d4, historical)

All relative evidence paths here start at
`workspace/private/outputs/s22plus-base-v2-h0-20261218/`. The retained
[station builder](../../workspace/public/src/platform/soak12h/build_board.py)
renders each prior guest again. [L0](../../workspace/public/src/platform/base_v2/build_l0.py)
compares the generated inputs with run 2, shortens both timerfds and
associated deadlines, and inserts the [local panel check](../../workspace/public/src/platform/base_v2/panel_gate.inc)
between the first active kick and guardian promotion. Its local socketpair
keeps the exact session reader frame separate from the STA1 wire protocol.
Only init and new credential contents may differ before adding the single
panel member. Both variants compile and reassemble twice with identical
per-variant private inputs. This describes the earlier build only. The current H0 builder uses
public VM fixtures and an inert board identity.

| L0 output | SHA-256 |
| --- | --- |
| Board init | `a812d2ce4a0bcdfe3aab7e0421d9836aeb1fd26a4bbe11c27eda3c923842e191` |
| Board initramfs | `cc283cb4e7b284a5c161111b2a892a1ddfcd06730f107adc56ed7c40f034d98e` |
| uniLoader | `ae4a3f0f1a8daea6bb7858b3c14590768ef3b9867510da9b5c38ec4a43398449` |
| BOOT, 100,663,296 bytes | `7160e55fd27587f518d94b50f04e2c00dc46be2e5e584533a8a2be1439dcb500` |
| Single-member AP, 39,577,641 bytes | `ef871a901f53fdfe55e94026dd29974818d75cdcb51116ffd5dad4a042e5f5d6` |
| Final VM archive | `f31481cbe31b2309a80604ee6e64c7e8a728d9dd9cd4b808034425af4d873253` |

The [packager](../../workspace/public/src/platform/base_v2/package_l0.py)
uses retained uniLoader `7781b33c87ccde3e57bb744c5b8bccdbedfa4bc3`,
patched for FYG8. It keeps the checked original outer ramdisk and trailer.
The retained signature cannot authenticate a changed kernel. Both repacks
matched. The offline parser found the exact kernel, DTB and guest archive
once each. The output is under
`board01/carrier/workspace/private/package/pack-a/` as `boot.img` and
`odin4/AP.tar.md5`. No Odin invocation. The loader ran 20 Unicorn cases
including handoff, 1,051 copy comparisons and three QEMU entry cases
(EL1/EL2 entered, EL3 refused).

The standalone BV21 commands use new output names from the worktree root. Each VM uses
restricted loopback endpoints, no tap, disk or device forwarding. For the
last command use the trial directory printed by the positive VM.

```sh
L=workspace/public/src/platform/base_v2
nice -n 19 python3 -B "$L/build_l0.py" board new-board
nice -n 19 python3 -B "$L/package_l0.py" loader new-board
nice -n 19 python3 -B "$L/package_l0.py" package new-board
nice -n 19 python3 -B "$L/build_l0.py" vm new-vm
nice -n 19 python3 -B "$L/panel_refusal.py" new-vm new-refusal
nice -n 19 python3 -B "$L/verify_l0.py" new-board new-vm TRIAL_DIRECTORY
```

## Initial VM evidence and limits (historical)

The [replay](../../workspace/public/src/platform/base_v2/verify_l0.py)
checks member and build hashes, station witness, boot-bound probe MACs,
schedule, panel ordering, guardian and terminal state. The private
`board01/manifest.json` joins the packages, inputs, two build records
and positive trial. Each build record includes the complete archive member
hashes, generated source hashes and compile command.

* **First-generation positive** `vm02/trial-r5n43kdn` passed all 27 STA1 stages.
  The 1,320-byte modeled panel frame passed before promotion at guest
  60.062 s. The 305.094 s observation received one USB permit, six HTTP
  replies, six OpenSSH banners and two USB pulls (3,876 USB response bytes
  including permit). All 11 samples verified with zero transient misses,
  no reset and no fallback. The last sample counted 59 periodic feeds.
  The owner reported 62 kicks including the initial and subsequent feeds,
  disarm rc 0 and unarmed return at 368.781 s. The short classifier has
  no twelve-hour verdict. No renewal, GTK rekey or ring wrap occurred.
  Authenticated replay passed. Manifest SHA-256
  `c1f1d680209621da92fb84113f7367a1ce9e27d1735f50eeae10d611cd818bd4`.
* The sandbox initially denied loopback. A second launch found a module
  name collision between the loader and session VM helpers. Selecting the
  session helper fixed it. The first completed trial
  `vm01/trial-l1j5rfm6` ran 305.102 s of probes. The final build uses the
  corrected import path from the start. Both VM init binaries hash to
  `975ee8636ac51e09813fab73cd310301a5a8be8ee03b8a39f63d95dad5053300`.
* The [refusal control](../../workspace/public/src/platform/base_v2/panel_refusal.py)
  changed only the modeled cached panel result in the first VM to the
  retained packet-two abort. `refusal01/trial-vibx_tv_` returned at
  60.342 s with zero samples, no promotion and the modeled watchdog armed.
  A missing permit response alone was insufficient for this result.

Checklist reconciliation covers artifact, ABI, wire, timing, route and
semantic distinctions. Both init binaries are static AArch64. The VM boots
the exact Image on two virtual CPUs with virtual NICs and synthetic
telemetry. Its reader opens a model file instead of loading DSI hardware.
The VM simulates watchdog operations and powers off on return. It cannot
verify eight real CPUs, governor selection, panel light, radio/USB routing,
Gunyah, reset or Android recovery. SSH checks the OpenSSH banner only.
The HTTP endpoint serves authenticated diagnostic replies. The board
checks the pinned module's completion frame locally. Full panel decoding
and signed shutdown/governor export are still required for live proof.

The SK02 coordinator requests Download. Android restoration is a separate
host action. A reviewed host binding for this duration, permit consumption,
refused reset re-entry, route-write suppression on a spent boot and the
exact A return remain open. In particular USB setup precedes authentication
in this guest. Never infer cross-boot exclusion from the in-RAM permit.
The old W3 proof and normal SK02 return do not cover this change.

## Layer choices and unresolved risks

* **L0 → L1.** The integrated kernel forces `panic=5` and builds in inet
  filtering, conntrack and nft_ct. Hard-lockup detection depends on a
  second CPU. Real eight-core coverage and reset disposition remain open.
  No exclusive RAM region supports pstore. The guest clock steps once
  after the first valid time sample and slews thereafter. All safety
  deadlines stay independent of wall time.
* **L2.** The [link policy](../operations/S22PLUS_MAINLINE_UFS_CAPABILITY_V2.md)
  does not admit arbitrary media I/O. The [static Android32 table](S22PLUS_ANDROID32_AND_MINIMAL_ANDROID_H0_2026-09-16.md),
  [physical mount](S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md)
  and [bounded write](S22PLUS_MAINLINE_UFS_NATIVE_WRITE_4D_H0_2026-11-29.md)
  resolve a stale 128 GiB description in the rescue note. Entry 41 is
  50,189,568 × 4,096 bytes, 191.4580078125 GiB. On December 18 the operator
  selected exclusive server use of this extent. Activation still requires
  operator-applied contract bytes. The [earlier 4d result](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md)
  covers a specific marker. L0 has no UFS host driver. Reintroduce only
  a gated stack and prove final queue confinement before writing.
* **L3 candidate selected, still denied.** The [charge risk assessment](S22PLUS_BASE_V2_CHARGE_RISK_H0_2026-12-18.md)
  selects a single supervised decrease to 4.20 V. Aged Android FV is
  4.29 V and boot firmware may request 4.35 V. The operator has no plug.
  No permanent charge-control or thermal change, repeated write or general
  charger probe follows. A future local-API cutoff is optional.
* **L4 approved in intent.** One exact RECOVERY installation with stock
  restoration, intrinsic FYG8 PARAM effects for selection and exit, a
  scoped signed BOOT repair from rescue and a two-failure threshold.
  No misc/BCB writes. All remain inactive pending operator-applied bytes.

## Recovery routing on FYG8

The [earlier rescue study](S22PLUS_INDEPENDENT_RESCUE_DESIGN_H0_2026-12-16.md)
correctly left physical selection and bite survival open. Its initial size,
pre-armed latch and later preference for BOOT-only rescue are superseded
for this design. I rechecked the [July reboot analysis](S22PLUS_FYG8_BOOTLOADER_REBOOT_REASON_AND_RETAINED_MEMORY_STATIC_RE_2026-07-11.md)
and [October ABL pipeline](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md)
against `/mnt/android-lab-sd/extract/bl-fyg8/abl.elf`. The nested
LinuxLoader PE again hashes to
`b1ee37a2be13a557fa05a6e603fa81c827b3d8be410df1a61145f050c67cde28`.
The following are static observations at PE RVAs. Nothing was booted.

| Mechanism | What the retained bytes establish | Write and design consequence |
| --- | --- | --- |
| Qualcomm/Samsung restart reason via PMIC SDAM | The actual SMP DTB resolves the reboot-mode phandle to PMK8350 SDAM 2, offset 0x48, one byte, bits 1–7. Recovery = 0x01, bootloader = 0x02, Download = 0x15. The retained config enables NVMEM reboot-mode. | **Selected.** A controlled Linux reboot requests the recovery reason without writing a UFS command partition. Firmware has separate PARAM effects below. |
| IMEM restart cookie | Stock DT includes `restart_reason@65c`. Samsung's command code treats recovery as Qualcomm predefined and updates its secondary reason. The [vendor mapping](S22PLUS_FYG8_LANE_W_REBOOT_REASON_PRODUCER_CONTROL_DESIGN_2026-07-11.md) leaves the PON value to the Qualcomm notifier. | Memory write, no command partition. No independent FYG8 recovery selector or reliable failure counter established. Do not write IMEM or dump cookies. |
| misc / bootloader control block | LinuxLoader `0x1a70` calls `0x30bf0`. At `0x30ec8–0x30edc` a match on `boot-recovery` sets the recovery flag. A separate skip path and later flag handling exist. | Issuing it requires a persistent misc write plus defined clearing. Not selected. Recognition does not prove precedence, one-shot consumption or safe contents. |
| Hardware keys and boot failures | The Korean key path has a USB-data condition. Some ABL load failures can launch Odin. A kernel hang after handoff does not return into that branch. | No Linux partition request. Keys require attendance. Neither mechanism counts healthy Debian starts. |
| Durable failure count | No trusted firmware counter for this service was established. Android slot logic and pre-kernel completion are insufficient. | Small filesystem writes only in the adopted native_data window. No counter in PARAM, misc, IMEM, RPMB or an unallocated gap. |

### Why a PON request still has storage effects

1. The table at `0xf40ec` maps 0x01 to `0x4aca0` (mode 2) and
   0x15 to `0x4ad08` (Download). The mode-2 caller at `0x4bf2c`
   reaches `0x4bf70`, then sets mode 2 at `0x4bff8`. The main path
   sets the recovery flag at `0x1900–0x1904` and passes it to the loader
   at `0x1c14–0x1c2c`, subject to intervening checks. This is much
   stronger than a matching string, but does not prove a physical boot.
2. The mode-2 path calls `ParamInitPartition` at `0x50cc0`. It includes a
   conditional type-0 write request at `0x50d8c` and a type-1 request at
   `0x51070` with an 8,344-byte logical input. At `0x4c000`, the mode
   recorder `0x4f108` reads a type-0 852-byte structure, replaces its
   first word and calls `ParamHandleData` with operation 1 at `0x4f150`.
   Operation 1 takes the block-write path at `0x4ef18–0x4ef68`, with
   block rounding. These are firmware **write attempts**, not measured
   media deltas. No generic PARAM permission or Linux writer follows.
3. On exit the leading candidate is Samsung normal reason **0x14**.
   The selector reads PARAM via `0x4f0b8` before dispatch. At `0x4ace8`
   existing modes 2 or 4 lead to `0x509d0` and a request to record zero
   through `0x4f108`. More specifically, `0x509d0` reads the type-1 record,
   clears a 256-byte subfield and requests write-back at `0x50a30`.
   This is a second firmware storage effect requiring review. No field
   meaning, persistence or successful erasure is inferred. The current
   DTB has no `mode-normal`. In the retained kernel
   `drivers/power/reset/reboot-mode.c` looks up the command and writes only
   nonzero matches. `nvmem-reboot-mode.c` writes the selected cell. The
   notifier does not propagate write failure as reboot failure. An empty
   reboot command cannot be assumed to clear the selected mode. Qualify a
   dedicated normal mapping and confirm the next BOOT and subsequent reset
   before accepting this route. A stuck selector must not loop.
4. The [stock recovery control](S22PLUS_FYG8_P319_USB_EXTERNAL_CORPUS_AND_RECOVERY_CONTROL_H0_2026-08-23.md)
   documents physical menu entry and exit without a host partition payload.
   That observation cannot exclude internal writes. The stock ramdisk's
   `system/etc/recovery.fstab` lists misc. Its `system/bin/recovery`
   (SHA-256 `d3cb722ea18b952d99823fb02bfaba43b49930a8436573fb60df93be6dec6bb8`)
   contains bootloader-message write failure, clearBCB and cache log strings.
   These show capability only. Resolve pending commands, stock behavior and
   firmware effects before even a stock selection trial. Do not classify it
   as a guaranteed write-free observation.

### Failure coverage and rescue image

The operator selected **N = 2**. A trusted BOOT initramfs commits one attempt on native_data
before launching installed Debian. An early root failure, panic or watchdog
reset after that commit leaves an uncleared attempt. On the next surviving
entry after N such failures, it durably marks rescue pending and requests a
controlled recovery restart. A successful health commit clears attempts.
The state uses fixed alternating records with generation and checksum and
durable publication. Never consume another reboot request if the previous
one is uncertain. No per-feed flash writes. The draft retains RAM diagnostics
when this state cannot be safely updated.

The selected route needs neither a speculative pre-armed reason nor survival
of a previously written reason through an uncontrolled bite. A bite skips
normal reboot notifiers. If BOOT cannot reach the counter, no Linux counter
can route that failure. A badly replaced kernel, early hang or dead storage
can still require physical Download. For that reason remote root updates
are the first operational target. Keep BOOT replacement attended. A frozen
first stage plus signed kexec payloads could move the decision earlier than
the replaceable kernel, but kexec handoff under Gunyah remains unproved.
It would not cover failure of the frozen stage itself.

Re-read the 104,857,600-byte stock `ap-fyg8/recovery.img` from the same
extraction. Its SHA-256 matches the active profile's stock recovery pin.
Header v2 has a 4,096-byte page, its own 1,721,428-byte DTB section
(byte-equal to retained vendor_boot's section) and 7,777,237-byte recovery
overlay table at offset 85,094,400 (byte-equal to the stock DTBO prefix).
ABL does not add vendor_boot here. Preserve the board-facing layout in an
independently checked v2 carrier. The L0 v4 BOOT is unsuitable as-is.
Bind the rescue loader's separate mainline DTB, all placements, header,
size and verification behavior. The [previous recovery loop](S22PLUS_STOCK_VBMETA_BOOT_RECOVERY_LOOP_FIX_2026-07-06.md)
makes stock verification settings and a proven normal exit essential.
No vbmeta change is proposed.

The rescue boots to RAM without Debian or native_data, keeps panel-off,
local power supervision and watchdog coverage, and provides private Wi-Fi
SSH and a USB ring. Its signed repair plan can select the previous verified
root, recover specific files and, only through a separate BOOT-only owner,
restore a matching kernel. Confirm the paired release before returning.
Both root slots share a filesystem. A corrupt disk never justifies automatic
fsck, unbounded writes or a rescue rewrite. Physical Download remains
independent of the rescue kernel.

**Impact on Android.** The current original-A restore only replaces BOOT.
Seven-capture final health also checks stock RECOVERY. Installing rescue
immediately invalidates that closure even if Android starts. Keep all prior
trials on stock recovery. Before changing RECOVERY, qualify an automatic owner
covering both stock RECOVERY and original BOOT restores, every intermediate
boot and the existing Android checks. Reserve both transfers and final
health at departure. This return remains mandatory through graduation.
The present BOOT-only runner cannot satisfy it. Never substitute a new
health pin for the required stock restore.

**Graduation and retirement.** The operator requires one uninterrupted
72-hour soak on L0–L4 after separate fault qualification. Use the intended
supply and load, all five battery fields, bounded resource growth, fresh
service and independent diagnostic evidence and an automatic healthy
Android close. At 30-second sampling this needs 8,641 acquisitions including
both endpoints. The short meter stops after 11 and cannot qualify it.
No time accrues across resets or data gaps. The pass qualifies the exact
release for the operator's separate retirement step. It does not perform it.
Until that step, keep the Android return path and its verified artifacts.

## Access and update recommendation

| Stage | Recommended exposure | Why and how to qualify |
| --- | --- | --- |
| L0 now | Isolated private lab LAN and USB only. No WAN routes or router forwards into the service. | The [actual guest](../../workspace/public/src/platform/soak12h/build_board.py) disables public-key, password and interactive authentication and root login. Its banner and diagnostic HTTP are health probes. Preserve that evidence. |
| L1 | Apply default-drop input and forwarding for both IP families before listeners. Restrict output to necessary control, station, reply and pinned time flows. | Test accepted and rejected peers, DHCP renewals, neighbor discovery, time loss and failed filter installation in isolated fixtures. An isolated router segment is the interim boundary before nftables. |
| Installed Debian and rescue | Key-only management from this host PC over private Wi-Fi or USB. For remote administration prefer an existing router VPN. No public SSH or remote rescue entry point. | [Base v1](S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) demonstrated key-only access over both transports. Retest pinned identities, denied passwords, non-admin peer rejection, key removal, independent rescue startup and continued USB diagnostics. |
| HoneyDispatch publication, later | Only an explicit HTTPS forward to a maintained reverse proxy. No automatic port mapping, router DMZ, or parallel global IPv6 listener. | Separate the application account and loopback backend from diagnostics and maintenance. Verify authentication, TLS renewal, bounded resource use, logs and withdrawal of ingress without disrupting management. No claim that HoneyDispatch is ready. |

### Host PC key procedure

This PC alone manages installed Debian and rescue. Run the
[key directory checker](../../workspace/public/src/platform/base_v2/key_home.py)
as the operator with the working directory set to the operator's home,
outside Git. From there use the absolute trusted path to the script
with `python3 -I -B`. Default mode validates an existing layout.
`--init` creates missing directories only. It refuses repository and linked
worktree ancestors, a Git override environment, unsafe owners, links,
unexpected files or permissive modes. It never reads key contents or
invokes a key generator. No operational keys were provisioned by this work.

1. Use `~/.s22plus-base-v2/`, outside all worktrees, mode 0700, with
   `admin/`, `rescue/`, `release/` and `pins/` also 0700. Use umask 077,
   0600 private files or 0400 for read-only material. Keep this directory
   out of sync tools, shell transcripts, repository backups and artifacts.
2. During separate operator provisioning, generate three independent
   passphrase-protected Ed25519 identities in the respective directories.
   Use the admin credential only for Debian and the rescue credential only
   for restricted rescue operations. Keep the release key encrypted offline,
   never agent-forwarded or authorized for login. Use it only for signed
   manifests. Pin fingerprints and server host public keys out of band
   under `pins/`. Never import PC private keys into the handset.
3. Provision distinct server host identities and restricted network material
   separately through an adopted device process outside this H0 workflow.
   Keep the rescue independent of the installed filesystem. Only trusted
   public verification and access material may enter release configuration.
   No real key material enters this repository or its output trees.
4. Keep two encrypted, disconnected backup copies in separate physical
   locations. Store passphrases separately. Restore to an owner-only
   directory outside Git on a trusted offline machine and compare the
   derived public fingerprints against the recorded pins. Test after
   rotation. Revoke compromised login keys from both access lists, and
   rotate release trust through the prior signer or attended reprovisioning.

Use one offline release signer distinct from login credentials. The existing
[APT evidence](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md) covers
Debian package provenance. It does not authorize a boot image or define a
compatible root. Verify the draft's signed release manifest and component
hashes locally, before selection and after installation. Stage root images
to the inactive slot with the active image intact. Verify kernel images
inside trusted rescue independently of the installed OS. Preserve an
off-device known-good signed pair and highest accepted generation.
A checksum detects torn state, not hostile modification. A compromised
running kernel or replaced trust root exceeds software-only rollback
guarantees. No claim of hardware anti-rollback or secure boot follows.

## Scope of this revision

This revision changes only H0 integration, verification and drafts. It
leaves active contracts and live owners untouched. Static inspection used the pinned ARM64 image
and DTB, retained FYG8 extraction, local Linux source, firmware call paths
and the stock recovery ramdisk. All device qualification and independent
activation review described above remain open.

## Initial L0 host validation (9ca24f39d4)

* All new Python modules compiled. The [five focused tests](../../tests/test_s22plus_base_v2_h0.py)
  passed, including the cross-compiled panel-frame checks under ARM64
  emulation. The SK02 H0 suite passed 15 tests and skipped the private
  run-1 fixture unavailable here.
* The baseline was `a4493b1a8b`. The same 216 existing modules selected
  by document filenames and goal, contract, operations and report references
  ran separately against an archived tree before and after the additions.
  The 2,750 reported tests had zero changed outcomes or failure sites.
  105 modules exited cleanly and 111 exited nonzero on both sides, including
  missing private inputs and historical assertions. The private comparison
  uses `doc-modules.txt`, `baseline/outcomes.json` and `current/outcomes.json`.
* The direct worktree `test_*docs.py` check also matched by test name and
  status. Both sides ran 432 tests with 23 failures, 16 errors and 24 skips.
  The existing incident-corpus assertion is one example. Neither comparison
  implies a green repository suite. No existing expectation was edited.
* The routing patch passes `git apply --check`. Local links, diff whitespace,
  repository boundaries and the incorporated-details digest were checked.
  This is H0 evidence only. Independent review remains pending.

## Remaining decisions and missing evidence

* Apply reviewed contract bytes before any new effect. The exact L3
  exception has not been lifted. Determine measurement uncertainty,
  cutoff and safe thermal envelope before an attended comparison.
* Bind server storage quotas, verified restore ownership, release pairs,
  PC pins, supply and workload. Prove the firmware's bounded effects,
  no BCB writes, normal exit, automatic two-image return and physical
  Download. Keep Internet publication separate.
* Qualify endurance hardware, alarms and recovery before the selected
  72-hour soak. Only the operator may apply retirement after it passes.
