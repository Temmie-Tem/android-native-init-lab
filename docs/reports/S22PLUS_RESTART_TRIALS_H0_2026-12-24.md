# S22+ FYG8 · restart1 and stall1 · 24 December 2026

**H0 PASS_GO. Attended only.** Use restart1 first. Confirm its evidence and healthy Android closure before considering stall1. One imported AP for one operation. [Revision 176](../operations/S22PLUS_LEAN_CONTRACT.md) covers single-member BOOT and automatic restoration with matching attended authority. Confirm the operator accepts the new reset risks. No storage consent needed. Never leave either installed. No phone operation, live import or session check here.

## 1 · Operator card

| Delivery under workspace/private/outputs | AP SHA-256 | Expected time from transfer to Download |
|---|---|---|
| restart1 | `699b9fc06dfe5dc1914939a95c64433e3042fab1c2602526add65b38df48e734` | About 6–7 min |
| stall1 | `ca942270f5158ab17e3d74a7e122e61730b994529c4edb0b17d5f5acdcc38a01` | About 7–8 min |

After merge, from the main checkout import only the selected delivery. The second line is for a later run.

```sh
python3 workspace/private/tools/lean/import_delivery.py ../android-native-init-lab-honey/workspace/private/outputs/restart1 restart1 60
python3 workspace/private/tools/lean/import_delivery.py ../android-native-init-lab-honey/workspace/private/outputs/stall1 stall1 60
```

Stay awake. Confirm physical Download access, stock backup, recovery owner and ≥60% battery. Keep the known PC data cable on its bound port, PC awake on the same LAN. The runner reserves 240 + 1,900 + 680 s (47 minutes). Allow additional setup time. BV21 schedules 300 s. This is a reset test.

1. Watch ACM. Require early arm, ordered Wi-Fi, one signed route, USB mutual TLS, activation, panel off and sensors. Expect signed USB near +5 s and WLAN near +65 s from promotion. Look for `TRIAL check=primary`, then `verified_feed` after 75 healthy seconds.
2. **restart1** requests plain Linux RESTART once. **stall1** stops feeding while keeping sensing and local checks alive. Expect reset about 32 s after `withhold`. This tests starvation, without W3’s IRQ-off injection. Neither experiment sends a clean finish.
3. Look for USB disappearance, a fresh kernel banner and a different `boot_tag`. Expect the same BOOT to log `rescue`, then `local_ssh`. Check the second boot also darkens the panel. Try the seeded lab key on WLAN port 2222 with the pinned host key. Expect `rescue_end` after 120 s and armed Download. Missing Wi-Fi can cause earlier Download. A login never extends the wait.
4. As in [run 2](S22PLUS_LEAN_RUNS_2026-12-23.md#run-2-one-deliberate-kernel-panic), the [runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py) needs no change. [ACM](../../workspace/public/src/platform/base_v2/acm/collect.py) can reopen. The signed station observes only the first session. Expect BOTH_LOST or NO_PROOF. The owner waits for a newer settled Download on the same lane, restores once and verifies changed Android and original BOOT. Require ANDROID_CLOSED_HEALTHY separately. Missing logs leave the transition unproved. Neither a disconnect nor a new boot identifies the reset source.

**Intervene.** Check the original owner immediately for a late-inhibit alarm, no reset 38 s after withholding, no new boot or Download 120 s after transfer or disappearance, or no return by 300 s of a boot. Isolate power first on danger. Never interrupt a transfer or assume a pending bite cleared.

* Already in Download needs no keys. When safe and frozen with no transfer, leave the PC cable connected. Hold [Side and Volume Down](https://www.samsung.com/us/support/troubleshoot/TSG10013246/) together until restart (Samsung specifies over 7 s). With a dark panel watch for the reboot edge on the PC.
* At that edge release Side, keep Down and add Up. Hold [both volumes](https://lineageos.github.io/lineage_wiki/devices/r0s/) until Warning. Release both and [short press Up to Continue](https://technastic.com/samsung-download-recovery-mode/). Never long-press Up on Warning.
* Upload or ambiguity means stop and preserve the owner. Only reserved recovery. Never retry an uncertain action. Family guidance checked 24 December against [FYG8 stock keys](S22PLUS_STANDALONE_H0_2026-12-24.md). The switch timing with cable already connected is unproved.

<div style="break-before: page"></div>

## 2 · Engineering and review

[server5-73](S22PLUS_SERVER5_7311_H0_2026-12-24.md) keeps the run 30 Linux 7.3.11 Image, DTB and lifecycle pair. This avoids a new port and preserves Debian, the meter and operator SSH. The kernel disables UFS, SCSI disk, NVMe and USB storage. No persistent counter. Only init, five station identity members and enrollment authenticator change. No charger or thermal policy changes.

**One admitted boot.** [consume_route](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py) persists the challenge before replying and runs once. A fresh boot ID and nonce invalidate the old reply. Without its exact 32-byte reply in 8 s and before uptime 90 s, an associated boot takes local rescue. It starts no activation listener and cannot trigger the trial. If reset precedes the first request the first *admitted* boot may be later. A diskless guest cannot identify its physical ordinal. A third boot also defaults to rescue. Repeated hangs before arm, in rescue or during Download can still loop. The [pre-arm gap](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md) includes firmware and Linux setup.

**Bounds.** Start by 105 s, promotion cap 165 s, guardian 260 s, last Download dispatch before 265 s per boot. Keep the 5 s health, 750 ms CPU, 35 s gauge, 65 °C CPU, 45 °C battery and ≤35% return. Only a committed stall changes the 15 s feed guard to 38 s. At feed age ≥14 s in that phase, inhibit Download before and after platform checks. On late failure request slice freezes and retain the armed descriptor. A missing bite needs human recovery. These are dispatch bounds. A [delayed shutdown](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md) can outlive the timer.

**Private diagnostics.** `selector` is one read of the exact matched SPMI SDAM reboot cell, raw byte 0–255, bits 1–7 yielding 0–127. No value gates service. Failure logs errno. ABL may already have consumed it. PON cause unavailable. Local 7.3.11 qcom-pon.c exposes no cause reader. Avoid raw fault logs. Record any [Upload screen](S22PLUS_PMIC_PON_ABNORMAL_RESET_IS_THE_WALL_2026-07-09.md) privately. The DT lacks mode-normal. A null restart argument selects no reboot-mode write. Explicit Download remains mode 21. The boot tag is a correlation hint only. CPU, battery and SOC samples use the 30 s ring.

**Reviewer map.** [Source](../../workspace/public/src/platform/base_v2/restart_trials/render.py). Exact generated lines against the six-hour donor under each private scratch directory, `capped/board-final/review.diff`.

| Scope | New line numbers |
|---|---|
| Both | trial.inc 1–66, action.inc 1–27, init.c 181–183/213–217/292/317, route.inc 57–68 |
| Both | board_live.inc 222/225/272/281–294/315/339/343/366–369/372–380/398–400/415 |
| Both | board_guard.inc 20–21, guardian_prefix.inc 5–7, radio_wire.inc 57–60/95, ram_guard.h 22, watchdog.inc 38 |
| restart1 | board_guard.inc 98–123 |
| stall1 | board_guard.inc 74/101, download.inc 1/3, inhibit.inc 1–27 |

**H0.** Independent PASS_GO for these deltas (init SHA-256 prefixes `5ceade683a3c`, `8987c39ffb19`). Both passed 20 loader cases, 1,051 copies, EL1/2 entry, EL3 refusal, duplicate package comparison, 818-member readback, lean reader and isolated main importer. Replayed 16 runner tests, runs 2/28/30 (USB 5.1–5.2 s, WLAN 65 s), 782 gauge rows and all 16-bit SOC words including 25603. Decode saturates at 100%. W12 active flags accept 1 with or without bit 31. Action at 75 to under 82 s is local policy. Rendered restart gate passed healthy inputs and 13 named refusals with values and limits.

**QEMU.** One reset per positive case, signed activation, different boot, refused second route, pinned SSH, two-minute rescue, armed Download at 184 s. QMP reset 32.930 s after host feed observation. Fault tests preceded the logging refinement. Only action.inc and the restart1 neutral guard changed. Stuck rescue stopped at 2,023/2,000 ms CPU age. With Wi-Fi down, Download came at 44.6 s with six early feeds and zero stops, before handoff. Silence and invalid replies gave rescue only. At +16.229 s after withholding, an injected fault inhibited Download. System and active HoneyDispatch slices accepted freeze requests before reset. Virtual board and meter only. Physical reset cause and rescue remain unproved.

## Useful later

[Gunyah v8, 18 Nov 2025](https://lists.openwall.net/linux-kernel/2025/11/18/825) matches the 32 s maximum in the local driver. [PSCI command resets, 29 Oct 2026](https://lists.openwall.net/linux-kernel/2026/10/29/904) are a lead only. Checked the 7.3.11 psci_sys_reset branch and exact DT. Firmware choice unknown. [Asahi](https://asahilinux.org/docs/hw/soc/wdt/) inherits an armed timer. Checked 24 December against [W12](S22PLUS_W12_LIFECYCLE_2026-12-13.md). Here Linux opens it. No matching FYG8 reset guarantee emerged from lore, postmarketOS, sibling Samsung ports, LineageOS, vendor code or errata.

## Traps seen elsewhere

**Contradicted.** A fresh boot alone cannot prove a bite. [W3](S22PLUS_W3_USB_2026-12-13.md) measured re-entry with cause unresolved. [PMK8350 RFC, 7 Sep 2026](https://lists.openwall.net/linux-kernel/2026/09/07/2361) questions legacy spare layout. Use the matched cell only. [Freezing](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html) is asynchronous. Checked 24 December against QEMU. A write cannot prove completion. [Linux-next](https://docs.kernel.org/next/watchdog/watchdog-api.html) checked against watchdog_dev.c the same day. Closing can ping.
