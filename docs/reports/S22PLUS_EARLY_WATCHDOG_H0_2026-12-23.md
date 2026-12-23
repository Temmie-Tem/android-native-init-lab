# S22+ FYG8 early watchdog, host-only study, 2026-12-23

The opt-in early-ACM BV21 boot first enabled the modeled watchdog at **1.137597 s**
of kernel BOOTTIME in the normal ARM64 VM. The first fresh active check completed at
1.138 s. The coordinator made its first checked kick at 60.080 s on the **same**
open file. That covers about 58.94 more seconds of this startup than waiting for
that kick. Across the five armed boots the enable time ranged from 1.121 to 1.157 s.

**Residual exposure.** The entire interval from kernel start through enable
remains uncovered, about 1.14 s in this VM. This includes kernel initialization,
initramfs unpack, PID 1 mounts and console, guardian startup, the platform and
CPU checks, module probes and the beginning of open. Bootloader time and time
before the kernel clock starts are outside the measurement. A kernel or whole
machine stall in this interval can still require physical recovery. A repeating
pre-permit stall after arm could also cause repeated boots before the host can
refuse re-entry. The VM provides no handset timing, confirmed reset cause,
Download enumeration, restore, or unattended qualification.

## Choice and limits

The [retained 30-minute run](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md) reached
service at about 60 s. Its generated board_live.inc waited for permission,
the 60 s gauge floor and fresh limits before the first open. The
[W12 lifecycle](S22PLUS_W12_LIFECYCLE_2026-12-13.md) established active
flags and disabled-state behavior. [W3](S22PLUS_W3_USB_2026-12-13.md)
observed a different boot and hands-off return after a pending stall. The
reset source remained unresolved.

The retained 7.2.11 ACM sources are under the sibling ACM worktree's private
outputs/acm/kernel/source. In drivers/watchdog/gunyah_wdt.c, probe tries
to stop, and start programs equal 32,000 ms bark and bite then enables.
watchdog_dev.c starts the device on open. The active watchdog needs no core
heartbeat worker here, since max_hw_heartbeat_ms is unset. The generic
drivers/firmware/qcom/qcom_scm.c discovery UUID differs from FYG8's measured
UID. A built-in driver alone would still need registration and open, and
could bind during registration before the separate pre-driver read. Upstream
also installs a 1 ms restart handler absent from the retained BV2 module.
Keep CONFIG_GUNYAH_WATCHDOG=m, the W12 registrar and the existing driver.
Both rebuilt byte-for-byte against the retained ACM tree.

## Ownership and recovery

The [overlay](../../workspace/public/src/platform/base_v2/acm_early/watchdog/early_build.py)
operates only on private copies of the pinned early-FSA board and public VM
sources. Existing builders select the original path. A fresh build of the
unmodified 1,800 s init reproduced the donor hash. No guardian, kernel, DT,
radio protocol or service timer change is required.

1. PID 1 waits for the independent return owner, its pidfd and the Download
   platform check. Before early ACM it loads the [WREG2 registrar](../../workspace/public/src/mainline/s22plus_wdt_h0/g0q_wdt_lifecycle.c),
   requires all eight UIDs then all eight clean states, checks disabled before
   driver load and open, and checks the device and driver binding. One open
   must give Gunyah identity, magic close, timeout 32 and fresh ACTIVE.
   The early state grants no service permission or long-timer credit.
2. The [early owner](../../workspace/public/src/platform/base_v2/acm_early/watchdog/early_wdt.inc)
   queues the open file via SCM_RIGHTS towards itself on the existing private
   ready pair and closes its descriptor **before fork**. PID 1 alone retrieves
   it before admitting the observer. The receiver socket stays above the
   relay's fixed descriptor slots. The guardian and station helpers never
   inherit an open watchdog descriptor.
3. Only PID 1 can feed early. Each newer observer checkpoint under 500 ms old
   buys at most one checked ping. The two intentional waits to 32 and 60 s
   wake the observer in steps of at most five seconds, checking the guardian
   and, after permission, the wire and SSH processes. Completed route, peer
   and startup steps publish progress. A blocked call cannot refresh it.
   There is no catch-up loop, helper feeder or ping from the guardian.
   A 15 s gap or the 105 s ceiling ends the early path. This can return a
   slow but otherwise healthy startup earlier, especially if pre_route takes
   15 s. A live helper alone proves no progress.
4. After the original permit, policy, battery, thermal, lease, radio and
   contact checks and the final helper fork, the coordinator requests takeover.
   PID 1 sends the same open file and last feed time, closes, then publishes
   RELEASED. Only then can the coordinator receive. A fresh first service kick
   acknowledges takeover. Missing the 1.2 s handoff ends the trial. There is no
   reopen, fallback feeder or return to early feeding. Service keeps its own
   kick count, panel gate, promotion, five-second checks and healthy-only
   DISABLECARD, disabled readback, close and signed shutdown.
5. Ordinary early stops use the existing guardian's RESTART2 download path.
   An armed error never deliberately magic-closes or disables the timer.
   A final reference dropped on fork failure or process death can cause one
   watchdog_release ping in Linux. It cannot sustain feeding. The independent
   lean-contract review returned PASS_GO for the overlay and rendered init
   with this advisory. That review grants no device authority.

## VM evidence

The same diskless, eight-vCPU fixture ran all cases under the requested
vm3.lock with flock -w 3600, an outer timeout and an isolated network
namespace. The [fixture](../../workspace/public/src/platform/base_v2/acm_early/watchdog/fixture.py)
uses the retained ACM Image and the public 300 s BV21 donor. It restores the
board's 32 s floor, the real Linux watchdog core, device, driver and ioctls
in place of the VM null sink. Virtual board discovery and SMCCC responses
replace handset inputs. WREG2 still executes both CPU passes. The
[existing timer model](../../workspace/public/src/mainline/s22plus_wdt_h0/g0q_gunyah_wdt_reg.c)
records BOOTTIME at successful enable and returns the W12 active flags.
A model expiry calls emergency_restart. QEMU records PSCI independently.
The two virtual NICs, mailbox, sensors and panel are fixtures. The VM checks
the Download syscall arguments and substitutes poweroff at that final call.

| Injection | Enable from kernel start | Observed result |
| --- | ---: | --- |
| PID 1 stalls after guardian readiness, before arm | None | No enable, ping or reset. The still-running guardian requested Download at 165.508 s. A kernel-wide hang would lose this software path. |
| PID 1 stalls just after verified arm | 1.157488 s | No ping or Download request. PSCI SYSTEM_RESET. Last console and PSCI file modification times differed by 31.999 s on the host, an approximate cross-check of the 32 s model. |
| Observer stalls after filter, PID 1 stays alive | 1.120948 s | Zero pings. Download request at 16.125 s. |
| Ordinary refusal just before ACM | 1.146341 s | Zero pings or stops. Download request at 1.157 s. |
| Coordinator stalls after release, before receive | 1.142908 s | 16 early pings. Release at 60.057 s, no further ping, no promotion. Download request at 61.271 s. |
| Normal authenticated station | 1.137597 s | 16 early pings, 62 service kicks, 11 samples and one verified disable at 368.805 s. Download request at 368.813 s. |

On the normal boot the guardian was ready by 1.111 s. WREG2 reported at
1.128 s, disabled checks at 1.129 and 1.136 s. Guest descriptor censuses
found zero while queued, one in PID 1 after fork, zero at release at 60.056 s
and one in the coordinator at 60.079 s. The kernel queue holds a reference
during each zero-descriptor interval. Ownership between samples follows from
the close-before-fork and close-before-publication order. The first checked
service ping followed at 60.080 s and promotion at 60.086 s. The timer
model counted 78 pings and a single successful disable. The BV21 replay
verified 62 service kicks via signed shutdown, all 11 rows, no fallback
and zero transient H/S/U misses. The 300 s VM service and the packaged
1,800 s board have different duration constants. No 30-minute run of
this new image is claimed.

The [VM checker](../../workspace/public/src/platform/base_v2/acm_early/watchdog/verify_vm.py)
replayed all six boots. It also refused 24 in-memory
mutations of the evidence, including duplicate starts, unknown flags,
incomplete CPU masks, a descriptor present across fork, an extra release
ping, the wrong reset type and a wrong restart destination. The private
`refusals.json` records the tested changes.

## Private delivery and reproduction

All paths below are relative to this worktree. The output root is
`workspace/private/outputs/s22plus-early-wdt-h0-20261223/`.
The sole AP is `delivery/AP.tar.md5`. The station file is
`delivery/delivery.json`, including the name, size and SHA-256 of the
compressed member. Its absolute private references bind this checkout.
Only init, identity/binding and wifi.key changed in the 109-entry archive.
The binding and station key are fresh. The retained station TLS identity
and LAN plan remain private. The outer signature does not authenticate
the modified BOOT. There is no catalog entry, task, grant or device action.

| Object | SHA-256 |
| --- | --- |
| AP, 40,867,881 bytes | `3e25dd8c025726931005e54e6ec1ee841c8e1ed63c2c38fc5e15dc54c773a19d` |
| boot.img.lz4, 40,860,981 bytes | `b0154b27c433034b6b928daa53c59169b2e29a0932a2bf11c89105cde2acc506` |
| BOOT, 96 MiB | `fe2592cae32ea75189122f7a5c9f2712b99691db6319537cc9230eb8bd419a5a` |
| BV21 delivery | `09bc8d3269df9cd7cf6b87cfe85b6ba63bc426e062dc3cce3d67de9c597d7c38` |
| Reviewed board init | `8c06250f458e1c1a6ee6fcf88edc532b4c518b099f169c0c59c536a9ebaaa52a` |
| Reviewed early_build.py | `dcd61ed393b2d922b19a014fad6ad340823d40eb33708274aa3a6bb24b042655` |
| Reviewed early_wdt.inc | `df9e95722434fa8ca69fdd6af478941e7ffff45b8f5412ab678a52b9712d9439` |

The final AP check found the exact loader, kernel, DTB and archive, verified
the embedded init and all seven network fields, and audited the ELF layout.
The [offline acceptance check](../../workspace/public/src/platform/base_v2/acm_early/watchdog/accept.py)
copied the live lean reader from /home/temmie/dev/android-native-init-lab
and rechecked its bytes. The candidate parser returned the exact member above.
Station construction and preflight passed using retained raw LAN captures
in place of live observation. The minimum test window was 3,287 s including
the runner's reserve. Insufficient return time, a changed BOOT
digest and a missing serial each failed. This tests input acceptance only.

From the repository root with fresh private destinations and the retained
inputs present, the opt-in commands are

```sh
w=workspace/public/src/platform/base_v2/acm_early/watchdog
python3 -B "$w/fixture.py" vm2
"$w/run.sh" vm2 trial1 stop between observer miss normal before
python3 -B "$w/verify_vm.py" vm2 trial1
python3 -B "$w/package_wdt.py" build
python3 -B "$w/package_wdt.py" finish
python3 -B "$w/accept.py"
```

The source baseline was `e5cfc0459a6efd084730803949c4711dcaa79c6a`. The live
`s22plus_lean.py` copy hashed to
`c7073e77e92b4b53f3e750af72f3af077846a7f95c39ad7bdd64265e10572fa9`.
Private evidence includes `vm2/build-sk02.json`, the consoles and PSCI
traces under `trial1/`, `trial1/matrix.json`, `reference/checked.json`,
`board/build.json`, `board/loader/result.json` and `accept.json`.

The packaged loader matched both qualifications under `qualified/`. All
20 loader cases and 1,051 aligned-copy checks passed. QEMU entered at EL1
and EL2 and rejected EL3 as expected. The retained loader checks and six
early-ACM regression tests also ran with the same VM lock and timeouts.
All 89 lean and delivery tests passed. See `qualification.sh`,
`acm-tests.log` and `unittest.log`. Python compilation, shell syntax,
ARM64 file inspection, receipt comparisons, links and whitespace checks
passed. Builds used up to four jobs. The worktree's private area stayed
under 1 GB. All launched guests and test processes exited. No device,
ADB, Odin or physical USB access, staging or commit occurred.
