# Android Native Init Lab

[![license](https://img.shields.io/github/license/Temmie-Tem/android-native-init-lab)](LICENSE)
[![repository boundary](https://github.com/Temmie-Tem/android-native-init-lab/actions/workflows/boundary.yml/badge.svg)](../../actions/workflows/boundary.yml)
[![last commit](https://img.shields.io/github/last-commit/Temmie-Tem/android-native-init-lab)](../../commits)

**English** · [한국어](README.ko.md)

**Running Linux on retired Android hardware.** The A90 work uses a custom
static `/init` on the vendor kernel. The S22+ and S20+ work now tests mainline
Linux, Debian and storage on the phones.

Start with [current experiments](docs/operations/CURRENT.md) for results,
open questions, recovery and the two lean runners.

<p align="center">
  <img src="docs/images/a90/01-debian-pid1-appliance.jpg" width="36%" alt="Debian 12.14 running as PID 1 on the A90">
  <img src="docs/images/a90/boot-sequence.gif" width="41%" alt="A90 native init booting on the stock Linux 4.14 vendor kernel">
</p>

<p align="center"><sub>
Two separate A90 runs, on different builds, recorded on the physical device.<br>
<b>Left</b> — Debian 12.14 with <code>/usr/sbin/init</code> as PID 1 on an ext4 root,
with Dropbear SSH on the local USB-NCM link and a loopback HTTP service also
reached through an outbound Cloudflare Quick Tunnel.<br>
<b>Right</b> — a native-init cold boot on the stock Samsung Linux 4.14 vendor
kernel, from the Samsung splash through the USB serial gadget coming up to the
HUD.<br>
<a href="docs/devices/A90_VISUAL_EVIDENCE.md">More A90 visual evidence and run references →</a>
</sub></p>

## Why this approach

For an unsupported Android device the usual options are:

| Path | Hardware support | Cost |
| --- | --- | --- |
| Keep stock Android | Good | The entire Android framework comes along |
| Custom ROM | Good | Still Android; still the framework |
| Mainline Linux port | Poor initially | Per-model GPU/display/USB/power bring-up |

This project explores the gap between them: **vendor kernel + native
Linux-style userspace**. Vendor drivers keep working, the Android framework is
gone, and control starts at PID 1.

```text
vendor bootloader
  -> stock or source-matched rebuilt Android vendor kernel
    -> custom static /init (PID 1)
      -> serial console / display HUD / input
      -> logging and runtime layer
      -> USB gadget, networking, server-oriented userspace
```

## Why it might matter beyond these devices

The device-independent output is not the individual device ports — it is the
**method**.

Bring-up work on locked-down hardware is normally ad hoc, undocumented, and
occasionally destructive. This repository is an attempt to make it auditable and
repeatable:

- a binding safety contract ([`AGENTS.md`](AGENTS.md)) that classifies every
  action by risk tier — host-only, connected read-only, transient control, and
  boot-only transfer;
- mandatory pre-declared rollback, no-replay rules, and target isolation, so a
  failed experiment cannot quietly brick a device or contaminate another target;
- reproducible candidate identity, evidence ledgers, and host-side validation
  that must pass before any device is touched.

## Current scope

Research currently spans three maintainer-owned devices. The architecture and
validation methodology are developed around device-independent boundaries where
practical. See the [device progress guide](docs/devices/README.md) for the
evidence-bounded overview.

- **Galaxy A90 5G (`SM-A908N`)** — custom native PID 1, ACM/NCM, native Wi-Fi
  and audio, plus bounded Debian PID 1/SSH/display results. The [H41 recovery work](GOAL_A90.md#selected-bounded-unit-h41-rollback-recovery-dormant)
  is dormant. Isolated Debian server work remains paused.
  Memory-boundary research on its SM8150 runs as a separate derived project,
  [soc-memory-boundary-lab](https://github.com/Temmie-Tem/soc-memory-boundary-lab).
- **Galaxy S22+ FYG8** · [Goal](GOAL.md) · [Lean contract](docs/operations/S22PLUS_LEAN_CONTRACT.md).
  A small file survived a reboot. The Debian installation needs separate approval.
- **Galaxy S20+ IYC2** · [Goal](GOAL_S20PLUS.md) · [Lean contract](docs/operations/S20PLUS_LEAN_CONTRACT.md).
  Linux started a cold UFS link and read at gear 3. Sustained reads remain open.

Target-specific source, helpers, reports, rollback identities, and safety gates
stay explicitly separated. A result on one target never authorizes a device
action on another.

## What this is not

- Not a completed Debian/Ubuntu/Red Hat port.
- Not a project to restore the Android framework, apps, SurfaceFlinger, or Zygote.
- Not a general-purpose custom ROM.
- Not an environment that immediately supports camera, modem, or GPU
  acceleration, which depend on Android vendor userspace.
- Not a rooting, bypass, or exploit-practice project. Nothing here is a method
  for reaching devices, services, accounts, or networks belonging to anyone else.

## How work is validated

Follow the [experiment workflow](docs/operations/EXPERIMENT_WORKFLOW.md).
The [V1 baseline](workspace/public/src/legacy/s22plus_v1/README.md) and
[V2 platform](docs/operations/S22PLUS_PLATFORM_V2.md) are historical for new
lean runs. Keep prior recovery with its original owner.

Changes move through bounded units with an explicit completion criterion.
Start with available evidence and focused host checks; reuse unchanged build
and validation results. Independent review applies to the contract, execution,
and safety changes named in [`AGENTS.md`](AGENTS.md#review-rules).
Use device validation when the question requires it, under the selected
target's recovery and approval rules. Results and their evidence are recorded
in the target logs linked from [CURRENT](docs/operations/CURRENT.md).

AI coding agents, including Codex, are used for implementation and analysis
inside those same boundaries. The contract is the authority, not the agent.

The test suite is host-only and touches no device. Run tests for the changed
area first, expanding coverage when the change or a failure requires it;
see [test guidance](CONTRIBUTING.md#running-the-tests). Documentation-only
edits normally need content, link, and diff checks rather than image builds.

CI also tests the historical V1 snapshot and isolated V2 code. The **Repository boundary** badge asserts exactly one
thing: the public tree satisfies the identifier boundary in
[`docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md`](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md).
It is not a test-suite status — the full suite depends on maintainer-private
fixtures and is not run in CI.

## Repository layout

| Path | Contents |
| --- | --- |
| `docs/` | Documentation index, project status, per-cycle reports |
| `docs/operations/` | Risk tiers, device-action process, per-target contracts, campaign ledgers |
| `workspace/public/src/native-init/` | Native init source closure |
| `workspace/public/src/scripts/` | Analyzers, validators, build and revalidation helpers |
| `workspace/public/archive/` | Historical script and native-init provenance |
| `workspace/private/` | Local private inputs, images, build outputs, raw logs (not published) |
| `tests/` | Host-only regression suite |

## Key documents

- [`GOAL.md`](GOAL.md) / [`GOAL_A90.md`](GOAL_A90.md) / [`GOAL_S20PLUS.md`](GOAL_S20PLUS.md) — current frontier and next bounded unit per target
- [`AGENTS.md`](AGENTS.md) — binding safety contract and absolute device boundaries
- [`docs/operations/ENGINEERING_INVARIANTS.md`](docs/operations/ENGINEERING_INVARIANTS.md) — cross-target build, addressing, and record-keeping invariants
- [`docs/README.md`](docs/README.md) — documentation map and the index of which file is authoritative for what
- [`docs/devices/README.md`](docs/devices/README.md) — per-device progress, established results, and open boundaries
- [`docs/overview/PROJECT_HISTORY.md`](docs/overview/PROJECT_HISTORY.md) — how the project got here, era by era (narrative; not evidence)
- [`CHANGELOG.md`](CHANGELOG.md) — historical A90 native-init and boot-image history; not the current multi-device status record
- [`README.ko.md`](README.ko.md) — Korean counterpart. This file is the structural canonical; the Korean page follows its section skeleton and carries additional local operating detail

## Safety, scope, and ethics

This work is performed only on local devices that the repository owner
personally owns and maintains a recovery path for. Nothing here should be read
as a method for accessing third-party devices, services, accounts, or networks.

This repository may reference real flashable binaries and vendor-specific
images. Before any experiment, confirm the current boot/recovery/vbmeta state
and a recoverable known-good image.

Device serials and other private identifiers are not published; see
[`docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md`](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md).

## Contributing

Most of the useful work here needs no device — analyzers, validators, tests, and
documentation are all host-only. See [`CONTRIBUTING.md`](CONTRIBUTING.md), and
[`SECURITY.md`](SECURITY.md) for reporting security-relevant findings.

## License

Original documentation, scripts, and source in this repository are MIT licensed —
see [`LICENSE`](LICENSE).

Vendor firmware, kernel sources, patched AP/TWRP images, and other proprietary
components are **not** covered by that license, are not distributed here, and
remain under their own terms. Third-party components vendored into the published
tree (such as AOSP `mkbootimg`) keep their own licenses. See [`NOTICE`](NOTICE).

## A note on the repository name

This repository was originally named `A90_5G_rooting`, when the Galaxy A90 5G was
its only target. It was renamed after the research expanded to the Galaxy S22+
and to a reusable, device-independent native PID 1 method. Historical paths and
target-specific `a90_*` identifiers are retained where they remain technically or
historically meaningful.
