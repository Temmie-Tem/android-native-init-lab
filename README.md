# Android Native Init Lab

[![repository boundary](https://github.com/Temmie-Tem/android-native-init-lab/actions/workflows/boundary.yml/badge.svg)](../../actions/workflows/boundary.yml)
[![lean host tests](https://github.com/Temmie-Tem/android-native-init-lab/actions/workflows/lean-host.yml/badge.svg)](../../actions/workflows/lean-host.yml)
[![license](https://img.shields.io/github/license/Temmie-Tem/android-native-init-lab)](LICENSE)
[![last commit](https://img.shields.io/github/last-commit/Temmie-Tem/android-native-init-lab)](../../commits)

**English** · [한국어](README.ko.md)

**Turning old Samsung phones into small Linux servers, one measured step at a time.**

A Galaxy S22+ here runs Debian on mainline Linux, from RAM and from its own
storage, with Wi-Fi and SSH. Android is not running during these tests, and each
one ends by putting it back. Results link to the runs that showed them,
and the failed runs are kept too.

<p align="center">
  <img src="docs/images/s22plus-native-runtime/05-boot-to-native-hud.gif" width="25%" alt="S22+ booting into its own status screen, drawn by PID 1">
  <img src="docs/images/a90/boot-sequence.gif" width="28%" alt="A90 booting a custom init on the stock vendor kernel">
  <img src="docs/images/a90/01-debian-pid1-appliance.jpg" width="24%" alt="Debian 12.14 running as PID 1 on the A90">
</p>

<p align="center"><sub>
Filmed on the real phones, in three separate runs on Samsung's vendor kernels.
Left: S22+ status screen. Middle: A90 cold boot. Right: Debian as PID 1 on the A90.<br>
The mainline servers below run with the panel off.
More pictures: <a href="docs/devices/A90_VISUAL_EVIDENCE.md">A90</a> ·
<a href="docs/devices/S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.md">S22+ boot</a> ·
<a href="docs/devices/S22PLUS_DISPLAY_VISUAL_EVIDENCE.md">S22+ display</a>
</sub></p>

## Where it stands

As of 25 December 2026. [Current experiments](docs/operations/CURRENT.md) has the live state.

| | Galaxy S22+ (`SM-S906N`) | Galaxy S20+ 5G (`SM-G986N`) | Galaxy A90 5G (`SM-A908N`) |
| --- | --- | --- | --- |
| **Role** | Home server candidate | Quick test bed | Where the project began, now paused |
| **Chip** | Snapdragon 8 Gen 1 | Snapdragon 865 | Snapdragon 855 |
| **Kernel** | Mainline 7.3.11 (disk server still on 7.2.11) | Mainline 7.3.11 | Samsung vendor 4.14 |
| **Debian** | From RAM, and from the phone's storage | From RAM | Bounded runs as PID 1 |
| **Wi-Fi and SSH** | Yes | Yes | Yes, in bounded runs |
| **Storage from Linux** | Read and write | Read only | Read and write, in bounded runs |
| **Details** | [Goal](GOAL.md) · [device page](docs/devices/S22PLUS.md) | [Goal](GOAL_S20PLUS.md) · [device page](docs/devices/S20PLUS.md) | [Goal](GOAL_A90.md) · [device page](docs/devices/A90.md) |

### What the S22+ has shown

| Result | Evidence |
| --- | --- |
| Six hours as a RAM server without a Wi-Fi drop, once per kernel version | [Runs 28 and 32](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| Debian on its own storage for 30 minutes, with `apt`. A PC renewed the write permit every 45 s | [Run 35](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| Files and packages still there after the phone restarted | [Run 38](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| The phone resets and starts again once the watchdog is no longer fed. The log does not name the reset source | [Run 34](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| Wi-Fi and login return 61 s after a self restart, without the PC | [Run 36](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |

These are separate runs. No single run has shown all of it together.

### What is still missing

- Recovery from an interrupted disk write without the PC
- Unattended disk writes
- A stay of days on a charger, with no PC attached
- Wired LAN
- Lower idle power

## How a phone starts Linux here

```mermaid
flowchart LR
    A["Boot ROM<br/>Qualcomm"] --> B["XBL<br/>starts RAM"]
    B --> C["ABL<br/>Samsung bootloader"]
    C --> D["Our loader"]
    D --> E["Mainline Linux"]
    E --> F["Our PID 1"]
    F --> G["Debian"]
    classDef ours fill:#1f6feb,color:#fff,stroke:#1f6feb
    class D,E,F,G ours
```

In normal runs only the blue part changes, and it lives in the BOOT partition. The bootloader
stages stay as Samsung shipped them, so Download mode remains available to put
the original BOOT back. That is the main reason a failed kernel does not mean a dead phone.

- **S22+** uses [uniLoader](workspace/public/src/mainline/s22plus_canary_h0/README.md) with a patch for this model.
- **S20+** uses [its own small loader](workspace/public/src/mainline/s20plus_y2q_h0/mainline-handoff/),
  because in emulation uniLoader stopped at some of the addresses this phone's bootloader can choose.
- **A90** keeps Samsung's kernel and replaces only `/init`.

## Problems worth reading about

- **Wi-Fi died after about 970 packets.** The driver was using packet ID 0.
  Reserving that number stopped the stall, allowing it again brought it back.
  [Runs 16 to 20](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md)
- **Memory ran eleven times slower than on Android.** No driver had asked the
  hardware for more bandwidth. [Runs 14 and 15](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md)
- **The first mainline boot showed nothing.** The logo froze and USB stayed silent.
  [ML001](docs/reports/S22PLUS_MAINLINE_ML001_RUN_2026-10-28.md)
- **We audited the wrong kernel.** The symbols under study did not belong to the
  image on the phone. [Project history](docs/overview/PROJECT_HISTORY.md)

## How the work is done

1. Ask one question that a run can answer.
2. Test on the PC and in a virtual machine first.
3. Send one image to the BOOT partition of one phone.
4. Watch over USB or Wi-Fi for a fixed time. Heat, battery and watchdog limits run on the phone itself.
5. Restore the original BOOT and check that Android is healthy.
6. Write down what happened, also when it failed.

Storage writes and other new risks need separate consent from the owner.
AI coding agents, including Codex and Claude, write much of the code, reviews and reports inside the same rules.

| Read this | For |
| --- | --- |
| [Current experiments](docs/operations/CURRENT.md) | Latest results and the next question |
| [Experiment workflow](docs/operations/EXPERIMENT_WORKFLOW.md) | How a run is planned and closed |
| [S22+ contract](docs/operations/S22PLUS_LEAN_CONTRACT.md) · [S20+ contract](docs/operations/S20PLUS_LEAN_CONTRACT.md) | What a run may do to each phone |
| [`AGENTS.md`](AGENTS.md) | Binding safety rules for people and agents |
| [Device guide](docs/devices/README.md) | What each phone has and has not shown |
| [Project history](docs/overview/PROJECT_HISTORY.md) | How it got here, wrong turns included |
| [Documentation map](docs/README.md) | Everything else, and which file is authoritative |

## Repository layout

| Path | Contents |
| --- | --- |
| [`docs/`](docs/) | Reports, contracts, device pages, history |
| [`workspace/public/src/mainline/`](workspace/public/src/mainline/) | Mainline kernel patches, loaders and phone images |
| [`workspace/public/src/platform/`](workspace/public/src/platform/) | Server platform: PID 1, guardian, disk gate, clients |
| [`workspace/public/src/native-init/`](workspace/public/src/native-init/) | The A90's custom `/init` |
| [`workspace/public/src/scripts/`](workspace/public/src/scripts/) | Runners, validators and build helpers |
| [`tests/`](tests/) | Host-only tests, no phone needed |
| `workspace/private/` | Firmware, images, keys and raw logs. Not published |

The badges cover [public-tree identifier checks](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md)
and the lean host tests. The full suite also needs private inputs and does not run in CI.

## Limits

- This is research on phones the maintainer owns. It is not an installer or a custom ROM,
  and the images fit one exact model and firmware.
- Camera, modem, GPU and sound are not goals for the servers.
- Nothing here is a way into devices, accounts or networks of other people.
- Before trying anything similar, have the exact stock firmware and a tested way back.
- Device serials and other private identifiers are [kept out of the public tree](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md).

## Contributing

Most useful work needs no phone: analyzers, tests and documentation. See
[`CONTRIBUTING.md`](CONTRIBUTING.md), and [`SECURITY.md`](SECURITY.md) for security reports.

## License

Original code and documentation are under the [MIT license](LICENSE). Samsung
firmware, kernel sources and vendor images are not covered and not distributed
here. Third-party parts keep their own licenses, see [`NOTICE`](NOTICE).

The repository was called `A90_5G_rooting` until July 2026, when it grew beyond the A90.
Older `a90_*` names remain where they still mean something. Memory-boundary
research on the A90's chip lives in
[soc-memory-boundary-lab](https://github.com/Temmie-Tem/soc-memory-boundary-lab).
