# Project History

**English** · [한국어](PROJECT_HISTORY.ko.md)

> **This document is narrative, not evidence.**
>
> Nothing here grants device authority, and nothing here is the canonical record
> of any claim. The canonical record for each item is the linked report, plan, or
> campaign ledger; current state is defined by the binding target registry in
> `AGENTS.md` and by each `GOAL*.md`. **Where this document and a canonical
> record disagree, the canonical record wins.**
>
> Evidence terms (PROVED / observed / designed / unproved) are used exactly as
> defined in [`../devices/README.md`](../devices/README.md). Do not combine
> results from different runs into a new end-to-end success.

This document traces the repository from its first commit to the present, at the
granularity of eras. Its purpose is to record what opened and closed when — and
**why direction changed.**

- Span: 2025-11-13 to 2026-12-25
- Commits: 7,960, merges included
- Active days: 213, with one pause of five months
- Targets: Galaxy A90 5G → Galaxy S22+ → Galaxy S20+ 5G

Totals and era counts were measured with git at commit `9b285d53c1`, by author
date. An earlier version of this page gave 125 active days up to 2 September.
Git shows 123.

Day-level detail belongs to `git log`, not to this file. Information that can be
regenerated is not frozen into documentation here.

---

## At a glance

| # | Era | Span | Commits | What it left behind |
| --- | --- | --- | ---: | --- |
| 1 | Seed and dormancy | 2025-11-13 – 2026-04-22 | 4 | Feasibility study only; then five months of silence |
| 2 | Reaching PID 1 | 2026-04-23 – 04-30 | 72 | Native `/init` as PID 1 on the day work resumed; module boundaries fixed |
| 3 | Becoming a console | 2026-05-02 – 05-08 | 114 | `0.9.0`–`0.9.59`: remote shell, app layer, long soak, hardening |
| 4 | Splitting the axes | 2026-05-09 – 05-18 | 136 | Flash axis separated from research axis; host harness and broker |
| 5 | The Wi-Fi campaign | 2026-05-19 – 06-06 | 1,754 | Native WLAN association, DHCP, IP traffic. The hardest stretch |
| 6 | Contract-based operation | 2026-06-07 – 06-13 | 319 | `AGENTS.md`, `GOAL.md`, `tests/`. The character of the work changes |
| 7 | The hardware stack | 2026-06-14 – 06-27 | 903 | Audio → video → input → direct GPU rendering |
| 8 | Kernel REPL and Debian | 2026-06-28 – 07-05 | 608 | Runtime kernel call proofs, self-flash, Debian PID 1 / SSH |
| 9 | A second device, a formal process | 2026-07-06 – 07-31 | 914 | S22+ rebuilt kernel boots; `/init` exec accepted; risk tiers formalized |
| 10 | Three devices and going public | 2026-08-01 – 09-02 | 942 | S20+ joins; OSS surface; deep USB frontier work |
| 11 | A native console and a place for data | 2026-09-03 – 09-17 | 413 | S22+ console, status display, own ext4 partition |
| 12 | Debian on the vendor kernel | 2026-09-19 – 10-27 | 182 | Debian from boot to SSH, twice in a row; then the choice of mainline |
| 13 | Mainline, from silence to USB | 2026-10-28 – 11-26 | 342 | Twenty silent images, one cable replug, one USB switch write |
| 14 | Storage, Wi-Fi and the first long stays | 2026-11-27 – 12-22 | 841 | S22+ disk, Wi-Fi, eight CPUs, 12 hours in one boot |
| 15 | Short contracts and two servers | 2026-12-23 – 12-25 | 416 | One-page contracts; Debian on both phones; S22+ files survive a restart |

---

## Era 1 — Seed and dormancy

**2025-11-13 – 2026-04-22 · 4 commits**

The repository was named `A90_5G_rooting` and had exactly one target, the Galaxy
A90 5G. Work consisted of a feasibility study and documentation of whether a
static `/init` could run on a vendor kernel (Phase 0). Then **no commits for
roughly five months.**

The gap is not a blemish to be smoothed over in the narrative; it is part of why
the project came back with a much clearer direction.

---

## Era 2 — Reaching PID 1

**2026-04-23 – 04-30 · 72 commits**

The founding assumption closed on the day work resumed. Stage 0 baseline capture
→ Stage 1 → Stage 2 → **Stage 3, where a native Linux `/init` entered as PID 1**
on the stock Samsung Linux 4.14.190 vendor kernel.

The project's identity changed the same week. The 04-25 commit
`Reframe project around native init userspace` redefined the goal from "rooting"
to **"a self-built native userspace on a vendor kernel."** The repository was not
actually renamed for another three months, but the turn happened here.

Established in this era:

- Serial console and host bridge, sysfs and input probes, and a blind menu driven
  by physical buttons alone with no display
- The `cmdv1` / `cmdv1x` framed shell protocol — the common channel for every
  host-side tool since
- HUD, KMS/draw, display calibration
- The `v80`–`v87` module split that fixed the **module boundaries still in use
  today**: `init_main` / `util`·`log`·`timeline`·`dev`·`storage` /
  `console`·`shell`·`cmdproto`·`run` /
  `metrics`·`kms`·`draw`·`hud`·`input`·`menu`

---

## Era 3 — Becoming a console

**2026-05-02 – 05-08 · 114 commits**

From the `0.9.0` (v100) remote shell prototype through `0.9.59` (v159) — **the
only period in which research cycles and actual flashes moved one-to-one.** With
the entry point secured, the work turned to making a console that could be
operated repeatedly.

- Service manager view, diagnostics bundles, app-layer split (about /
  displaytest / inputmonitor / cpustress)
- Static BusyBox 1.36.1 with a toybox fallback — while deliberately keeping the
  native PID 1 shell independent of BusyBox
- The long-soak layer: foundation → status → correlation → supervisor → host
  disconnect classifier, plus power and thermal trends
- Hardening batches 1–6 (`0.9.24`–`0.9.26`) in response to an external security
  review
- Kernel capability inventory; pstore, watchdog, and tracefs feasibility

The rules for the two version axes (actual flashes `0.9.x` versus research cycles
`vNNN`) live in
[`../operations/VERSIONING_POLICY.md`](../operations/VERSIONING_POLICY.md) and
[`VERSIONING.md`](VERSIONING.md). Per-version history is canonically recorded in
[`../../CHANGELOG.md`](../../CHANGELOG.md).

---

## Era 4 — Splitting the axes

**2026-05-09 – 05-18 · 136 commits**

After `v159` the **numeric version and the research cycle separated.** Real
flashes became rare while research cycles advanced independently. This is the
first point where the recognition that flashing is expensive and risky is
reflected in how the work is organized.

- `v160`–`v169` stability axis: NCM TCP, storage IO, process concurrency,
  scheduler latency, USB recovery
- `v170`–`v177` host harness: observer API, module runner, evidence bundle,
  long-run supervisor, safety gate
- `v185`–`v195` communication broker: protocol, backend, audit, auth hardening
- `v232`–`v241` attempts to reproduce Android linker, property, and namespace
  behaviour, ending in a map of linker early-abort call sites

That last item is the on-ramp to the next era: bringing up Wi-Fi would require
imitating parts of the Android runtime inside a native environment.

---

## Era 5 — The Wi-Fi campaign

**2026-05-19 – 06-06 · 1,754 commits (22% of the repository)**

The hardest stretch of the project. The Qualcomm WLAN stack is not a single
kernel driver but a set of components waiting on each other — CNSS ↔ QRTR ↔ WLFW
↔ ICNSS ↔ modem/eSoC ↔ PMIC — and all of it had to be reproduced by hand without
the Android framework.

Major waypoints:

- Private property namespace proof, execns private Binder devnodes, VNDK linker
  paths, VINTF Wi-Fi declaration collection
- Native Wi-Fi SELinux handoff proof, policy load, scan-only gate
- Modem subsystem hold/offlining, QRTR registration, service-manager ordering
- SSCTL boot proofs (`0.9.65`–`0.9.67`) and the qrtr-ns boot hook (**`0.9.68` /
  v724, 2026-05-24 — the last entry in the changelog; later A90 images are
  recorded elsewhere**)
- Peripheral manager boundary tracing, per-proxy timing reduced from 2159 ms to
  800 ms, mdm_helper SELinux context repair, eSoC trigger routes
- PMIC pinctrl and GPIO reproduction, WLAN-PD DIAG sessions, the macloader gate

**Result (PROVED, run-scoped):** in separately journaled bounded experiments the
internal ICNSS/qcacld WLAN path reached association, DHCP, and IP traffic. Native
`wlan0` link-up and a minimal scan gate closed on 2026-06-05; connect and ping
validation were enabled on 06-06.

- Host analysis: [`../reports/WLAN0_ASSOCIATION_REGULATORY_HOST_ANALYSIS_2026-06-05.md`](../reports/WLAN0_ASSOCIATION_REGULATORY_HOST_ANALYSIS_2026-06-05.md)
- Baseline QA hold: [`../reports/NATIVE_INIT_WIFI_BASELINE_QA_HOLD_2026-06-06.md`](../reports/NATIVE_INIT_WIFI_BASELINE_QA_HOLD_2026-06-06.md)
- Later ownership evidence: [`../reports/A90_NATIVE_WIFI_OWNERSHIP_PERMANENCE_EVIDENCE_H0_2026-08-15.md`](../reports/A90_NATIVE_WIFI_OWNERSHIP_PERMANENCE_EVIDENCE_H0_2026-08-15.md)

The methodological lesson survives on the A90 device page: after a long detour
chasing the external SDX50M/eSoC/PCIe path, the real gate turned out to be the
**internal modem path**. That pattern — chase the wrong layer for a long time,
find the real gate, close it behind a safety checkpoint — repeats in every epic
that follows.

---

## Era 6 — Contract-based operation

**2026-06-07 – 06-13 · 319 commits**

Immediately after Wi-Fi closed, the workspace was reorganized, the transport
layer was made common, and Wi-Fi autoconnect and HUD surfaces were productized.
Then, **on 2026-06-12, the character of the project changed.**

`AGENTS.md`, `GOAL.md`, and `tests/` were all created that day. From this point:

- Work follows the cycle `STATE → SELECT → DESIGN → IMPLEMENT → STATIC VALIDATE
  → DEVICE → REPORT → COMMIT`
- Every claim carries an evidence grade (PROVED / observed / designed / unproved)
- Device work does not open without a binding target contract
- A large regression suite lands on 06-13, creating a host-only validation layer

The immediately preceding thread — classifying the limits of kernel observation
(V2191, BPF, JOPP/ROPP slide, kallsyms symbolization) — carries forward into
kernel-internals research.

**Every result after this point was produced under an evidence contract.** Read
earlier results with that difference in mind.

---

## Era 7 — The hardware stack

**2026-06-14 – 06-27 · 903 commits**

The era of waking dormant vendor hardware one subsystem at a time.

**USB gadget runtime control** — `usb status`, mass-storage expose/remove,
identity rodata patching, multi-LUN. v2321 was promoted as a rollback
checkpoint.
[`../reports/NATIVE_INIT_V2321_USB_CLEAN_IDENTITY_RODATA_LIVE_2026-06-14.md`](../reports/NATIVE_INIT_V2321_USB_CLEAN_IDENTITY_RODATA_LIVE_2026-06-14.md)

**Audio / ADSP** — the hardest problem of this era. It began with a tinyalsa
inventory and moved into reproducing ACDB (the audio calibration database).
Through the cal12 mem-handle blocker, reverse engineering a send-v5 deadlock, and
the AFE topology gate, a SET-cal capture and replay path was completed.

> **PROVED (run-scoped):** in a bounded live run the SM8150 audio card was
> materialized, the required calibration and routes were replayed, PCM
> write/drain was performed to the internal speaker, routes were cleaned up, and
> the device returned via the exact rollback path.
> [`../reports/NATIVE_INIT_V2814_AUDIO_CORE_PROMOTION_CANDIDATE_MARKER_LOSS_TOLERANT_LIVE_2026-06-19.md`](../reports/NATIVE_INIT_V2814_AUDIO_CORE_PROMOTION_CANDIDATE_MARKER_LOSS_TOLERANT_LIVE_2026-06-19.md)

**Video and input** — frame streaming, A/V sync, a compact stream format,
followed by a doomgeneric port, a serial-based input bridge, and DRM plane and
pageflip cadence tuning. This is the first point at which display, input, and
audio all run at once.

**GPU** — direct Adreno control. Through shader output, cache invalidation, and
clip guardband work, reaching triangle rendering on KMS, compute shaders, and 2D
textures.

**Kernel security track opens** — a PROCA/FIVE UAF candidate was recorded on
06-27 and empirically triggered at Tier-0 (non-fatal; the device survived).
Controllability of passive UAF reclaim closed as **NEGATIVE**.
[`../reports/KERNEL_SECURITY_TIER2_KASAN_LITE_RECLAIM_DUMP_2026-06-28.md`](../reports/KERNEL_SECURITY_TIER2_KASAN_LITE_RECLAIM_DUMP_2026-06-28.md)

---

## Era 8 — Kernel REPL and Debian

**2026-06-28 – 07-05 · 608 commits**

On 06-28 it was recorded that **a static kernel `.text` patch boots under RKP
(VIABLE)**, and the goal was re-chartered to a Tier-2 runtime kernel REPL. After
fixing ULEB128 root decoding in the kallsyms extractor, a system emerged for
calling kernel functions at runtime and proving their contracts (`filp_open`,
`kernel_read`, `memchr`, `kmemdup`, and many more).

This era records several operator corrections — "the blocker is a MAP mislabel,
not allocator ABI"; "the map audit is UNSOUND, do not rewrite the decoder off
it"; "a resident session must PACK the session, not target one symbol." The
practice of **leaving wrong directions in the record and reversing them** dates
from here.

In parallel, self-dd self-flashing acquired fail-closed guards and fault
injection tests and reached a live host self-flash pass.

The server-distro epic then opened:

- D0 Debian rootfs builder and host staging → **D1 chroot MVP** → **D2 SSH inside
  the chroot** → D4C userdata format and populate
- The WSTA series: Debian STA Wi-Fi, a packet filter control plane, an outbound
  tunnel, a seccomp loader, a durable HUD presenter, cold-boot persistence
- [`../reports/A90_PHASE3_DEBIAN_NETWORK_SSH_OWNERSHIP_H0_2026-08-03.md`](../reports/A90_PHASE3_DEBIAN_NETWORK_SSH_OWNERSHIP_H0_2026-08-03.md)

Debian PID 1 itself was confirmed later, at the end of July:
[`../reports/A90_V3404_D3_WORK_COPY_POSTMORTEM_DEBIAN_PID1_PROVEN_2026-07-31.md`](../reports/A90_V3404_D3_WORK_COPY_POSTMORTEM_DEBIAN_PID1_PROVEN_2026-07-31.md)

---

## Era 9 — A second device, a formal process

**2026-07-06 – 07-31 · 914 commits**

The **Galaxy S22+ (`SM-S906N`, FYG8)** joined on 07-06, to test whether the
methodology was device-independent. The start was not smooth: a recovery loop, a
disabled-vbmeta blocker, and a factory reset recovery.

**M series (securing a boot evidence channel)** — Magisk boot capture, pstore and
ramoops attempts, and then the host finding that *real persistence is Samsung
`sec_debug` (debug_level), not mainline ramoops*. EUD closed on a TZ gate
(rc:-22), and work pivoted to the DTS-exact QMP-PHY power substrate.

**O series (positive control)** — proving that stock ACM actually works first, so
that the observation apparatus itself is validated.
[`../reports/NATIVE_INIT_V3403_S22PLUS_O0_STOCK_USB_CONTROL_LIVE_2026-07-10.md`](../reports/NATIVE_INIT_V3403_S22PLUS_O0_STOCK_USB_CONTROL_LIVE_2026-07-10.md)

**R series (kernel rebuild)** — closing Full-LTO R1 and static R2, then:

> **PROVED:** a source-matched rebuilt kernel booted Android on the real device.
> [`../reports/S22PLUS_FYG8_R3C1_LIVE_RESULT_2026-07-12.md`](../reports/S22PLUS_FYG8_R3C1_LIVE_RESULT_2026-07-12.md)

> **PROVED:** a direct native candidate reached an `/init` exec that was accepted
> from the current PID 1 state.
> [`../reports/S22PLUS_FYG8_R4W1D_F1_LIVE_PASS_2026-07-21.md`](../reports/S22PLUS_FYG8_R4W1D_F1_LIVE_PASS_2026-07-21.md)

**The safety system was formalized in the same period.** On 07-21,
[`../operations/DEVICE_ACTION_RISK_TIERS.md`](../operations/DEVICE_ACTION_RISK_TIERS.md)
and
[`../operations/DEVICE_ACTION_PROCESS_V2.md`](../operations/DEVICE_ACTION_PROCESS_V2.md)
made the D0/D1/F1 risk tiers, the boot-only F1 procedure, and a reusable F1
adapter into a common layer. The resumable Odin transition core, one-shot live
policy, and the rule that a consumed candidate is permanently retired also date
from here.

On 07-19 the repository was renamed from `A90_5G_rooting` to
**`android-native-init-lab`** — the end of the single-device project.
[`../reports/REPOSITORY_RENAME_ANDROID_NATIVE_INIT_LAB_2026-07-19.md`](../reports/REPOSITORY_RENAME_ANDROID_NATIVE_INIT_LAB_2026-07-19.md)

The **P-series USB frontier** began on 07-24. An SSUSB timeout was recorded as
the frontier for the first time. It held until the first accepted USB banner on
[2 September](../reports/S22PLUS_FYG8_P325_F1_ACM_PRIMARY_PASS_2026-09-02.md). UCSI race
analysis, the PMIC GLINK activation path, and kprobe-based electrical boundary
measurement all closed in this window.

Evidence index:
[`../reports/S22PLUS_FYG8_NATIVE_PID1_USERSPACE_EXPERIMENT_EVIDENCE_LEDGER_2026-07-22.md`](../reports/S22PLUS_FYG8_NATIVE_PID1_USERSPACE_EXPERIMENT_EVIDENCE_LEDGER_2026-07-22.md)

---

## Era 10 — Three devices and going public

**2026-08-01 – 2026-09-02 · 942 commits**

Three tracks ran at once. That did not last: the A90 was parked, and the two
newer phones moved to mainline Linux in Era 13.

### A90 — the self-built kernel track

Resident install and a reviewed D1 fast loop were activated, and switch_root was
proven repeatedly. On 08-10, **H15–H17 qualified a direct read-only UFS
handoff**, removing the previous multi-gigabyte SD work-copy dependency.

A devtmpfs exposure incident on 08-12 led to abandoning the earlier
shared-namespace design in favour of a smaller **isolated Debian** architecture:
[`../plans/A90_HEADLESS_NATIVE_WIFI_ISOLATED_DEBIAN_DESIGN_2026-08-14.md`](../plans/A90_HEADLESS_NATIVE_WIFI_ISOLATED_DEBIAN_DESIGN_2026-08-14.md)

The self-built kernel track advanced on 08-21–23: exact Snapdragon LLVM 10.0.7
was obtained, reproducing the unchanged CFP/JOPP/ROPP configuration; H34
identified an artifact inconsistency in which `rtic_mp` was missing while a stale
stock RTIC DTB was retained; and the public MPGen locator was repaired to reach a
deterministic reproduction.

- [`../reports/A90_EXACT_SNAPDRAGON_LLVM_1007_STOCK_REBUILD_H28_H0_2026-08-21.md`](../reports/A90_EXACT_SNAPDRAGON_LLVM_1007_STOCK_REBUILD_H28_H0_2026-08-21.md)
- [`../reports/A90_H34_RTIC_MP_STALE_DTB_HOST_CAUSAL_ANALYSIS_H0_2026-08-22.md`](../reports/A90_H34_RTIC_MP_STALE_DTB_HOST_CAUSAL_ANALYSIS_H0_2026-08-22.md)
- [`../reports/A90_RTIC_LOCATOR_REPAIRED_DETERMINISTIC_REBUILD_H0_2026-08-23.md`](../reports/A90_RTIC_LOCATOR_REPAIRED_DETERMINISTIC_REBUILD_H0_2026-08-23.md)

**This is PROVED host-side structural consistency, not a boot result.** The H35
package was reviewed as a bounded canary, but the live transaction failed before
the candidate write, so H35 is **unproved** and cannot be replayed:
[`../reports/A90_H35_NATIVE_RECOVERY_COMMAND_PREWRITE_FAILURE_2026-08-23.md`](../reports/A90_H35_NATIVE_RECOVERY_COMMAND_PREWRITE_FAILURE_2026-08-23.md)

### S22+ — deep work on the USB frontier

P3.xx continued. Two findings in this era moved the frontier.

**First, on 08-11 the suspicion shifted.** After the in-kernel path was refuted,
the Max77705 D+/D− mux became the candidate, and intensive work on 08-17–20
established: the mux is switched by modprobe; the bootloader writes COM_OPEN, so
the inheritance premise is refuted; the meaning of all five CONTROL1 values; RDX
bring-up is five calls and a failed MUIC probe is silent; NoAutoIBUS survives a
reboot.

**Second, on 08-21 a defect in the observation basis itself surfaced** — *the
vmlinux being audited did not belong to the Image that was actually flashed.* The
discipline that candidate runtime must be read from materialized sources comes
from here.

Static closure and comprehensive audit of that time:

- [`../reports/S22PLUS_FYG8_P319_SSUSB_UDC_PLAN_CLOSURE_H0_2026-08-24.md`](../reports/S22PLUS_FYG8_P319_SSUSB_UDC_PLAN_CLOSURE_H0_2026-08-24.md)
- [`../reports/S22PLUS_FYG8_USB_COMPREHENSIVE_INVESTIGATION_AUDIT_H0_2026-08-30.md`](../reports/S22PLUS_FYG8_USB_COMPREHENSIVE_INVESTIGATION_AUDIT_H0_2026-08-30.md)

On 08-29 a **proportional pre-F1 autonomy lane** was defined for the S22+ alone.
That authority does not transfer to any other target.

### S20+ — the third device

The **Galaxy S20+ 5G (`SM-G986N`)** joined on 08-12 as an isolated D0 onboarding
target. Unlike the A90 and S22+, it is the only device that started entirely
under the contract and risk-tier system.

- Exact onboarding: [`../reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md`](../reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md)
- Stock artifacts: [`../reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md`](../reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md)
- Phased design: [`../plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md`](../plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md)
- Native canary N1: [`../reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md`](../reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md)
- USB substrate: [`../reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md`](../reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md)
- N3-U0 (dormant): [`../reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md`](../reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md)
- Autonomous research infrastructure (inactive): [`../reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md`](../reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md)

A boot recovery canary F1 and a TWRP T2 recovery owner were activated on 08-31,
and TWRP boot identity D0 was proven on 09-01. **The N3-U0 ACM path and the
autonomous research infrastructure are host-qualified but deliberately not
activated.** No later phone run of either is recorded.

### Public surface

The OSS surface was settled on 08-07 — correcting the NOTICE third-party list and
shipping mkbootimg's license, adding `.github`, and establishing the public-tree
identifier sanitization policy. On 08-09 the host test suite baseline and its
failure taxonomy were recorded, and the Korean README was completed on 08-10.

---

## Era 11 — A native console and a place for data

**2026-09-03 – 09-17 · 413 commits**

The S22+ had answered over USB from its own PID 1 for the first time on
2 September. The next two weeks turned that into something usable, still on
Samsung's kernel.

- Authenticated sessions, a read-only shell and a root console over USB:
  [P3.30](../reports/S22PLUS_FYG8_P330_F1_AUTHENTICATED_COMMAND_PASS_2026-09-03.md),
  [P348](../reports/S22PLUS_FYG8_P348_RETAINED_SHELL_PREPARED_2026-09-06.md),
  [P375](../reports/S22PLUS_FYG8_P375_ROOT_CONSOLE_H0_2026-09-09.md)
- PID 1 drew its own status on the panel. The pictures were
  [observed and filmed](../devices/S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.md), not read back
- The [first reusable native image](../reports/S22PLUS_FYG8_NATIVE_BASELINE_V1_H0_2026-09-10.md)
  and a [30-minute native stay](../reports/S22PLUS_P385_EXIT_P386_F1_PREPARATION_2026-09-11.md)
- A [Linux partition](../reports/S22PLUS_NATIVE_GPT_128G_LIVE_2026-09-15.md) next to
  Android, then [ext4 on it](../reports/S22PLUS_NATIVE_EXT4_FIRST_RUN_2026-09-17.md)

Not everything held. A longer native stay
[stopped answering](../reports/S22PLUS_NATIVE_RESIDENT_D0_2026-09-14.md) and the cause was not found.
On the S20+, the [P1 trial](../reports/S20PLUS_G986N_P1_RUN_RECOVERY_2026-09-08.md)
ended without proof of PID 1.

**Why the direction changed:** the console and the display were working. With a
partition of its own, the S22+ could now hold a real system. The next question
was Debian.

---

## Era 12 — Debian on the vendor kernel

**2026-09-19 – 10-27 · 182 commits**

It took a month to get from "Debian's init runs" to "Debian is usable".

The first attempt, [P401](../reports/S22PLUS_DEBIAN_P401_FIRST_RUN_2026-09-23.md),
never appeared on USB. [P410](../reports/S22PLUS_DEBIAN_HANDOFF_P410_FIRST_RUN_2026-09-30.md)
proved Debian's init as PID 1 on 30 September, but no service and no login.
A [review on 13 October](../reports/S22PLUS_DEBIAN_INTEGRATION_SYNTHESIS_2026-10-13.md)
found that three trials had carried the same wrong device name in one of our
own checks. It also said that this could not explain every failure.

[P456](../reports/S22PLUS_DEBIAN_MINIMAL_P456_RUN_2026-10-24.md) went through on
24 October: Debian from boot to SSH, with its services watched for
120 seconds. A [second boot](../reports/S22PLUS_DEBIAN_REBOOT_P458_SUCCESSOR_RUN_2026-10-25.md)
and an [installed package that survived a reboot](../reports/S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md)
followed.

On the S20+ the [P2 trial](../reports/S20PLUS_G986N_P2_RAM_SNAPSHOT_H0_2026-09-23.md) of 23 September
was the last on its vendor kernel. It ended without proof of PID 1, like P0
and P1. That phone then rested until late November.

Two failures in the same days had nothing to do with the phone.
[One run](../reports/S22PLUS_DEBIAN_REBOOT_P458_RUN_2026-10-25.md) stopped because
our own deadline had expired 2.2 seconds before the command was even recorded.
[Another](../reports/S22PLUS_DEBIAN_APT_P463_RUN_2026-10-27.md) stopped because the PC tool could not
read a Korean network name. A [cost review](../reports/S22PLUS_PROCEDURE_COST_AUDIT_H0_2026-10-27.md)
on 27 October called part of the procedure too expensive for the progress it brought.

**Why the direction changed:** on the same day an
[assessment](../reports/S22PLUS_MAINLINE_SERVER_ASSESSMENT_H0_2026-10-27.md)
recommended mainline Linux for a server without a screen. A public port for
the sister model S22 made a limited trial credible. The maintainer chose
mainline that day. Debian and the recovery steps could be reused. Everything
tied to the kernel had to be proved again.

---

## Era 13 — Mainline, from silence to USB

**2026-10-28 – 11-26 · 342 commits**

[ML001](../reports/S22PLUS_MAINLINE_ML001_RUN_2026-10-28.md) showed nothing. The boot
logo froze and USB stayed silent. [ML002](../reports/S22PLUS_MAINLINE_ML002_RUN_2026-10-29.md)
looked like a boot loop. A [control run](../reports/S22PLUS_LOADER_ANDROID_LA001_RUN_2026-10-29.md)
with the same kind of loader and Samsung's kernel reached Android, so the loader could work.

The following images wrote markers into memory that survives a restart.
[ML010](../reports/S22PLUS_MAINLINE_ML010_RUN_2026-10-30.md) returned a trace that ended
at the 1,794th start-up function. Later images returned no markers at all.
No image up to [ML020](../reports/S22PLUS_MAINLINE_ML020_RUN_2026-11-04.md) ever appeared on USB.

[ML021](../reports/S22PLUS_MAINLINE_ML021_RUN_2026-11-04.md) changed one physical thing
on 4 November. The maintainer unplugged the cable at the phone and plugged it
back in. Linux, its PID 1 and USB answered at once, with the same functional
setup as ML020. The idea came from the S22 port's log. [Debian](../reports/S22PLUS_MAINLINE_ML022_RUN_2026-11-04.md),
[SSH](../reports/S22PLUS_MAINLINE_ML026_RUN_2026-11-05.md) and a
[return to Download on command](../reports/S22PLUS_MAINLINE_ML027_RUN_2026-11-05.md)
followed within a day, all from RAM.

Storage was slower. From ML036 to
[ML047](../reports/S22PLUS_MAINLINE_ML047_RUN_2026-11-11.md) each run ended at one of
our own checks. An [audit on 19 November](../reports/S22PLUS_MAINLINE_UFS_UPSTREAM_TOLERANCE_AUDIT_H0_2026-11-19.md)
lined them up. None had found a hardware fault. Each check was stricter than
the normal Linux driver.

The replug was explained in the same way, by looking at the whole setup.
Samsung's driver sets a USB switch chip, and mainline had no driver for it.
[One write](../reports/S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) to that chip
on 26 November made USB appear with an untouched cable.

The S20+ came back on 22 November, also on mainline. Its
[first kernel trial](../reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md)
was as silent as ML001.

**Why the direction changed:** with USB working on its own, each run could
report what happened. Storage, Wi-Fi and a real system were now open.

---

## Era 14 — Storage, Wi-Fi and the first long stays

**2026-11-27 – 12-22 · 841 commits**

The S22+ gained its missing parts within a week.

| Date | Result |
| --- | --- |
| 27 Nov | [First completed storage link](../reports/S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) |
| 28 Nov | [First write, read back by Android and by a second mainline boot](../reports/S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md) |
| 29 Nov | [First file on the Linux partition](../reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) |
| 1 Dec | [Wi-Fi joined the home network and reached the internet](../reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-reserving-control-buffers-bring-up-wi-fi-on-the-handset) |
| 2 Dec | [Installed Debian as PID 1, read-only, with SSH over the LAN](../reports/S22PLUS_INSTALLED_NETWORK_2026-12-02.md) |
| 3 Dec | [All eight CPUs](../reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md) |

Then the work turned to staying up and coming back.
A [deliberate stall](../reports/S22PLUS_W3_USB_2026-12-13.md) on 13 December ended in
a return without a hand on the phone. That made the
[first unattended run](../reports/S22PLUS_SESSION_FIRST_PREFLIGHT_2026-12-14.md)
possible a day later. The first 12-hour attempt
[ended after 45 minutes](../reports/S22PLUS_V2_SOAK12H_RUN1_2026-12-17.md), because our
rule gave up on a single missed reply. The [next one](../reports/S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md)
lasted the full 12 hours with every check answered, and two more followed.

The S20+ reached [PID 1 over USB](../reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md)
on 29 November, but only after a replug. Several
[trials without one](../reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md) stayed
silent on 3 and 4 December. The phone then rested until 23 December.

**Why the direction changed:** the procedure had become the slow part. From
17 to 23 December the common contract went from revision 159 to 171, often to
admit a single image. On 21 December a [new image](../reports/S22PLUS_BV2_30M_EARLY_ACM_FAILURE_H0_2026-12-21.md)
ended about 30 seconds after its transfer. The leading explanation was one of our own checks, which
refused a harmless sensor error. [The next run](../reports/S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md)
showed that the check would indeed have refused that boot.

---

## Era 15 — Short contracts and two servers

**2026-12-23 – 12-25 · 416 commits**

On 23 December each mainline phone got a contract of about one page. The
[S22+ text](../operations/S22PLUS_LEAN_CONTRACT.md) replaced a target
contract of more than 2,700 lines, the
[S20+ text](../operations/S20PLUS_LEAN_CONTRACT.md) one of more than 6,100.
One grant from the maintainer now covers repeated runs and image
changes. Permanent damage and loss of recovery stayed the hard limits. In less than
three days the logs recorded 38 S22+ entries and 57 S20+ entries. One on
each phone stopped before anything was sent.

**The S20+ caught up in a day.** On 23 December it got
[USB without a replug, SSH, Wi-Fi, Debian and a dark panel](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md).
Storage reads followed the next day.

**Three slow problems found their cause.**

- S22+ Wi-Fi stopped after about 970 packets. Reserving packet ID 0 cured it,
  and allowing it again brought it back. [Run 19](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-19-packet-id-0-reserved-plus-a-dma-barrier-no-stall-in-30-minutes), [Run 20](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-20-id-0-allowed-again-stall-at-976-packets-cause-proved)
- S22+ memory was about eleven times slower than on Android. Nothing asked the
  hardware for speed. [Run 15](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-15-memory-is-slow-because-nobody-asks-for-speed)
- S20+ memory was slow for another reason. Linux had switched off one display
  clock. [Run 21](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-21-one-display-clock-keeps-memory-fast), [Run 22](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-22-gating-that-one-clock-alone-makes-memory-slow)

**The S22+ became a server in separate steps.** Six hours from RAM
([Run 28](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-28-server5-a-six-hour-debian-server-with-the-operator-logged-in)), a Debian on its own storage ([Run 35](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-35-server7-a-separate-debian-on-the-phones-own-disk)) and files that
survived a restart ([Run 38](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-38-server7-30b-the-same-debian-after-a-restart-of-the-phone)).

**Failures of these days, most of them ours.**

- A wrong address in our own code froze the S20+. Only the physical keys
  brought it back. [Run 30](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-30-u4-froze-the-phone-right-after-the-trigger-nothing-learned-about-ufs)
- The first disk write approved under the new S22+ contract refused itself. A second read-only
  flag was missing from the virtual machine. [Run 24](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-24-diskroot-s2-refuses-itself-before-the-write)
- Our own 65 °C limit ended the first Debian from disk. [Run 31](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-31-server6-short-first-debian-from-the-phones-own-disk-ended-by-our-heat-limit)
- Four away runs broke a contract rule about reserved memory. All four closed
  healthy. [Review](../reports/S22PLUS_RDX_AWAY_H0_2026-12-25.md)

**Open at the end of this page:** recovery from an interrupted write without
the PC, a stay with no PC attached, and the idle power of the S20+.
The A90 is paused. A [host study](../reports/A90_MAINLINE_ROUTE_H0_2026-12-23.md)
advised keeping Samsung's kernel on it for now.

---

## When each device joined

| Device | Joined | Repository state at the time |
| --- | --- | --- |
| Galaxy A90 5G (`SM-A908N`) | 2025-11-13 | The repository began as this device |
| Galaxy S22+ (`SM-S906N`) | 2026-07-06 | After the contract system, just before risk tiers were formalized |
| Galaxy S20+ 5G (`SM-G986N`) | 2026-08-12 | After contracts, risk tiers, and Process v2 were all in place |

The three devices do not pass authority to one another. A result on one device
never authorizes device work on another (`AGENTS.md`).

For per-device current state and frontiers, see
[`../devices/README.md`](../devices/README.md).

---

## What this document does not do

- **It does not state current status.** Current frontiers and next bounded units
  are defined by [`CURRENT.md`](../operations/CURRENT.md), `GOAL.md` (S22+),
  `GOAL_A90.md`, and `GOAL_S20PLUS.md`.
- **It does not grant device authority.** No device work opens on the basis of
  this file. Only `AGENTS.md` and the selected binding target contract create
  authority.
- **It does not combine runs.** Each PROVED note above holds only within the
  scope of its own run.
- **It does not carry day-level history.** `git log` is canonical for that.

## Related documents

- [`../devices/README.md`](../devices/README.md) — per-device progress and the evidence taxonomy
- [`../../CHANGELOG.md`](../../CHANGELOG.md) — native init and boot image version history
- [`../operations/CAMPAIGN_LEDGER_A90.md`](../operations/CAMPAIGN_LEDGER_A90.md) ·
  [`../operations/CAMPAIGN_LEDGER_S22PLUS.md`](../operations/CAMPAIGN_LEDGER_S22PLUS.md) — run outcome ledgers
- [`VERSIONING.md`](VERSIONING.md) — version axis separation rules
- Superseded predecessors: [`../archive/overview/PROGRESS_LOG_2026-04-23_2026-05-02.md`](../archive/overview/PROGRESS_LOG_2026-04-23_2026-05-02.md) ·
  [`../archive/overview/PROJECT_STATUS_A90_THROUGH_2026-06-19.md`](../archive/overview/PROJECT_STATUS_A90_THROUGH_2026-06-19.md)
