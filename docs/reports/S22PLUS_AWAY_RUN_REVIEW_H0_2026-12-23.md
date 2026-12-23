# S22+ FYG8 away-run review · 23 December 2026 · H0

**Keep all four attended.** All retain the BV2 return design. Only load retains both the tested
kernel and the short schedule. None has an exact-image, hands-off healthy handset close in the
[supplied runs](S22PLUS_LEAN_RUNS_2026-12-23.md), as required by the [lean contract](../operations/S22PLUS_LEAN_CONTRACT.md#session).

| Image | Away run | Reason | One-sentence `unattended` explanation |
|---|---|---|---|
| debian | NO-GO | A rebuilt kernel and systemd handoff have only VM return evidence. | The RAM guardian watches the coordinator across systemd exec and stops on stale health, but this kernel and PID 1 combination lacks a handset return. |
| honey | NO-GO | Debian's return code is identical, with a larger root and more services. | HoneyDispatch inherits Debian's independent guardian and watchdog and adds unit checks, but this AP lacks a hands-off handset return. |
| load | NO-GO | The short return code remains, but the workload has no handset trial. | The BV2-30M kernel, guardian deadlines and watchdog remain in place with stricter local heat stops, but this load AP lacks a hands-off handset return. |
| soak72 | NO-GO | The alarm and meter now span 72 hours, tested only in a model. | The BV2 guardian still owns a single absolute deadline and the sampler cannot renew it, but the extended schedule lacks a handset return. |

**Leave the field unset now.** These sentences document the comparison. No sentence qualifies a different AP.
[The runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py#L117) accepts *any* nonblank string in mixed mode
with a different qualifying AP for the same target and scope, even a refusal. The contract has no such exception.
Smallest fix — require the existing exact AP match for every away run and remove the mixed-mode fallback.

## What was compared

At `e5cfc0459a` I checked the sealed [BV2-30M](S22PLUS_BV2_30M_FSA_SUCCESSOR_H0_2026-12-21.md) and
`s22plus-lean-images/{panic,debian,honey,load,soak72}` read-only. Each AP trailer verified. Its sole
`boot.img.lz4` expanded to the retained 96 MiB BOOT v4 and matched the delivery and available task pins.
I read the embedded uniLoader payloads, kernel configs and gzip/XZ newc entries, compared module bytes
and checked AArch64 instructions for timers, feed, disable, panel checks and restart. SHA-256 prefixes follow.

| Image | AP | BOOT | uniLoader | Kernel | Initramfs | Early `/init` |
|---|---|---|---|---|---|---|
| BV2-30M | e5b6ac688535 | 4f27fbdfa5e0 | 5d614309b312 | ac4f605ad97d | f1ba3d963989 | 004adcd67d18 |
| panic | a93a5c754822 | 64d8305830c6 | ebcb522d3870 | ac4f605ad97d | 2d7594929bc4 | 9bd874a72526 |
| debian | 1bcd9dacacc2 | 4aa36e975104 | 3222ad201372 | 3ba97f7c218a | ca100148903e | 0f30d253c59c |
| honey | 1e1be04e7b16 | 20318addd273 | 8dad2dc8bb0c | 3ba97f7c218a | 4377181fb302 | 0f30d253c59c |
| load | 14f3d7724fea | 955207d7b9a9 | fe078fffbaea | ac4f605ad97d | 204361640a85 | f096ee48347b |
| soak72 | e5185d7ece26 | d0982f517245 | 57f33b8f9ad7 | ac4f605ad97d | 182931af4520 | 01d4bb803aa4 |

All six carry DTB `2c9f4152421d`, the same outer ramdisk, station transport and 13 module names.
Only soak72 changes a module, the read-only power meter. Registration, Gunyah driver and panel match.
Loader differences outside the payloads are consistent with sizes, alignment and relocated addresses.
Differences in the first 45,056 bytes are confined to two size/offset fields and ADRP/ADD/LDR operands.
All initrds fit. Debian and Honey leave 5,772,536 and 2,547,104 bytes respectively. A loader or unpack
stall can still precede every guard. New bindings, filter rules and keys can deny startup or contact,
which ends service early. Against BV2-30M the panic archive changes only init, binding and the Wi-Fi key.
Only its init contains the deliberate crash path. Normal BV2-30M ended at boot +1,869.214 s.

## Return and failure paths

* **Startup.** Before [early ACM](../../workspace/public/src/platform/base_v2/acm_early/early.inc), native PID 1 starts a
  separate [RAM guardian](../../workspace/public/src/platform/soak12h/board_guard.inc) with private mounts and an absolute
  820 s BOOTTIME timer. PID 1 names one coordinator. Without promotion the native wait ends at 150 s
  if still running, and the guardian breaks at 165 s. Setup can park before a guardian exists.
  A kernel hang before watchdog open, including on the refusal boot, has no proven timed reset.
* **Arm and panel.** After permission and fresh readings, at 60 to <105 s the coordinator alone opens
  the 32 s Gunyah watchdog. Helpers fork first. The first verified feed precedes the unchanged
  [panel-off check](../../workspace/public/src/platform/base_v2/panel_gate.inc) for DONE, four starts, four completions and flags.
  Failure stops service with the watchdog armed. Success permits one [verified alarm switch](../../workspace/public/src/mainline/s22plus_soak_h0/guard.h).
  The command receipt cannot prove physical darkness.
* **Service failure or PC loss.** [Feeds](../../workspace/public/src/platform/soak12h/board_live.inc) target 5 s, require a gap <15 s,
  a live guardian, valid lease, radio and fresh observations. WLAN age ≥90 s or USB age ≥330 s ends
  eligibility, so losing both trips the shorter limit or an earlier failure. On failure after arming,
  the coordinator signals stop and parks with the descriptor open. The guardian also checks CPU, ping
  and gauge ages against 2, 15 and 35 s respectively.
  It can request Download without the PC. BOOT restoration and Android verification need the PC.
* **Success and hangs.** Full healthy completion disables and verifies the watchdog, then closes it.
  Native PID 1 sends D on coordinator exit. Debian and Honey use the guardian's coordinator pidfd.
  The guardian checks time and reboot-mode readiness, then attempts `RESTART2("download")` once.
  A blocked coordinator loses feeds. A working armed watchdog should reset about 32 s after its last ping.
  A frozen guardian can still look alive by pidfd. If service finishes and disables the watchdog,
  the frozen guardian cannot act on its timer. A blocked restart can likewise strand the phone.
  To cover that gap, keep the watchdog armed without more feeds through restart and adapt the
  clean-close proof that currently requires disable. This would change the tested success path.
* **PID 1 death or panic.** Actual global init exit panics Linux. Both kernels force `panic=5` and
  `watchdog_thresh=5`. Panic and bite can reboot the candidate without selecting Download.
  The [host](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py#L416) records route consumption before
  replying once. A new boot needs a fresh [boot-bound reply](../../workspace/public/src/platform/base_v2/route.inc) within 8 s and before
  boot +90 s. After consumption or PC loss, refusal precedes service and systemd and leads to D.
  A reset before consumption has no spent-permit protection. The one handset panic reached Download
  76 s after the note, with no second service. Reset cause, repeated early failures and total hangs remain unproved.

## Image-specific limits

* **Debian and Honey.** Only `BLK_DEV_SD` changes in the embedded kernel config, from enabled to disabled.
  No change to the Download driver is apparent. The [handoff](../../workspace/public/src/platform/base_v2/resident_ram/handoff.inc)
  execs the same systemd (`46044b7912af`) as host PID 1 after admission. Its three watchdog settings are zero.
  The [guardian and coordinator survive exec](../../workspace/public/src/platform/base_v2/resident_ram/ram_build.py).
  A blocked manager or probe cannot refresh the timestamp from a successful check of systemd, SSH
  and local HTTP. With no first health result by the
  103 s startup wait limit, the coordinator exits unarmed and its pidfd wakes the guardian.
  At ≥5 s stale health, active checks stop feeds and trigger return independently of PID 1.
  Frozen PID 1 yielded armed VM returns at [64.798 s](S22PLUS_RESIDENT_INTEGRATION_H0_2026-12-23.md)
  and [64.795 s](S22PLUS_HONEYDISPATCH_RAM_H0_2026-12-23.md). Honey checks eight units instead of five,
  plus socket and PID files. A hung app can still look active until the ordinary deadline.
* **Local heat stops.** The handset checks all 17 required zones about every 200 ms and the gauge every 30 s.
  Invalid readings or ages ≥750 ms / ≥35 s stop service. Battery ≥45 °C or peak ≥70 °C trips locally.
  [Load](../../workspace/public/src/platform/load72_h0/study.inc) tightens these to 42/65 °C. Its separate CPU and transfer
  workers cannot feed. A 1 s CPU or 5 s transfer stall stops load. Incomplete work blocks clean disarm.
  No PC acknowledgment is needed. A trip can precede the next transmitted row, so the PC may see only loss.
  These stops end the experiment. They cannot isolate power or establish safe charging in Download.
* **Load and soak72** retain native PID 1. Both fork their new helpers before opening the watchdog.
  The last of six load windows ends at service second 1,798. A blocked transfer cannot
  block the coordinator. The long run adds no CPU load phases.
* **Soak72.** The [extended meter and timers](../../workspace/public/src/platform/load72_h0/images.py) allow 8,641 readings
  through boot +259,350 s, 25–35 s apart, and at most 51,900 feeds. Milliseconds fit 32 bits.
  Hourly slab copies use nonblocking delivery to a separate child. Its loss costs evidence only.
  Neither traffic nor diagnostics can renew the timer. The [72 h VM](S22PLUS_LOAD_AND_72H_PREP_H0_2026-12-23.md) was accelerated.
  The final scheduled reading is due before boot +259,305 s. The finish allowance is strictly under
  20 s from the measurement endpoint, even with a late final pull.

| Seconds | debian / honey / load | soak72 |
|---|---:|---:|
| Measurement from service start S | 1,800 | 259,200 |
| Feed eligibility ends by S + duration + 20, with S <105 | <1,925 | <259,325 |
| Absolute wire loop / feed cutoff | 1,949 | 259,349 |
| Native PID 1 wait if present / watchdog window limit | 1,960 | 259,360 |
| Guardian alarm / exclusive latest Download request check | 2,020 / 2,025 | 259,420 / 259,425 |
| PC task return budget after transfer attempt | 3,400 | 260,800 |

**No finite worst-case uptime for any image.** The guest limits use one boot's clock. Soak72 can exceed
72 hours during startup and finish. Its last restart check is before 72 h 3 min 45 s, or 33 min 45 s
for the short images, and before 825 s on unpromoted boots. A late or failed platform check skips the
syscall. Timers need a runnable guardian, reset starts a new clock, and Download itself may wait indefinitely.

## Reading this under the proposed revision 174

The reviewer judged against the live contract, which still needs an exact-image
return. The operator asked for the wider rule, and its patch is not applied yet.
Applying that rule to the measured bytes above:

* **load** — same kernel, DTB, guardian, deadlines and watchdog as the proven
  image. Eligible for an away run once revision 174 is live.
* **debian, honey** — the kernel differs (`BLK_DEV_SD` disabled) and has never
  booted on the phone. The rule excludes the first boot of a new kernel, so the
  first run is attended.
* **soak72** — the timers and the power meter module changed. First run attended.
