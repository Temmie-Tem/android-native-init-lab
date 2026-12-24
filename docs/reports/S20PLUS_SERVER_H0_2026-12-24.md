# S20+ RAM server on Linux 7.2.11 · 24 December 2026

**H0 GO for attended testing, 30 minutes first. HOLD for away use.** Both packages need a person to check the panel on this boot. Neither package has run on the phone. The [lean contract](../operations/S20PLUS_LEAN_CONTRACT.md) and runner are unchanged. Use a current, in-scope attended BOOT-only run, with the operator awake and able to enter Download throughout. This report grants no authority.

Under `workspace/private/analysis/`, each directory has `packaged/AP.tar.md5`, `packaged/pair.json`, fresh `keys/`, `link.env`, `connect.sh` and `s20`. Use only the matching set.

| Directory | Guest deadline from boot | Reserve return_seconds | AP SHA-256 |
|---|---:|---:|---|
| `s20plus-y2q-server30-20261224` | 1,800 s | 1,908 | `954b8fe5a5b496b90b08925da38edb0b2fba73743a58a861da92da898891f410` |
| `s20plus-y2q-server6h-20261224` | 21,600 s | 21,708 | `49975c36f3dccfe29aa25a8e4d38d6c882b8b7ce742e3f8a7751da6847a0144a` |

## What the phone can establish

[Run ledger](S20PLUS_LEAN_RUNS_2026-12-23.md), including the operator's checkout through run 40. Replayed observations from the original captures. No raw logs in this report.

| Runs | Evidence | Interpretation |
|---|---|---|
| 23, 31, 33 and 40 (7.3.11) | Lit frame counters advanced. After off, external TE acceptance and autorefresh cleared, DSI completed 3/3 sends. All four had a human dark result. | The DPU stopped refreshing. The host delivered its commands to its controller. |
| 23, 31, 40 | DSI busy, FIFO and lane status matched the dark tuple **while lit**. Run 33 was busy while lit. | Contradicts the proposed idle-link test. Zero busy alone would misclassify 3/4. |
| 27 and 29 | No paired off transition. Run 29 qualified the battery thermistor. Run 31 qualified the display sequence with it. Run 33 stayed an hour. | The battery channel gives no display measurement. |

**Confirmed absence in these captures.** No panel power-mode reply, independently sampled TE wire, backlight, ELVSS or measured panel rail current. The [IYC2 overlay study](S20PLUS_G986N_PANEL_OFF_H0_2026-12-23.md) identifies the S2DOS05 ELVSS value as a short-detection setting. PM8150L configuration, supply votes and the charger input or net cell current cannot establish light output. A retained frame can stay bright after scan stops. The host itself clears TE acceptance. DMA completion can coexist with a rejected command, partial sleep, always-on display or later re-light.

**Advisory only.** [03-panel-shadow.patch](../../workspace/public/src/mainline/s20plus_y2q_h0/server/03-panel-shadow.patch) compares the stopped host and completed sends with the operator's answer in `Y2Q shadow`. The existing off routine also checks stable counters after the command waits. No new bus transaction. Both independent inputs below are absent, so the verdict is always unknown. Log `still-lit` on disagreement. Never infer consent from an idle host.

**Proposed test, unqualified.** Require a fresh panel-originated DCS GET_POWER_MODE byte with display D2 and sleep-out D4 both clear, plus an independent panel-specific ELVSS/current measurement in a calibrated non-emissive band. First prove both change from live, reject a stuck zero, repeat after settling and continuously recheck during any future long stay. Independently validate against light measurements including dim, black frame, AOD, partial commands and delayed wake. No numeric rail threshold is justified yet. A TE wire monitor would corroborate. Do not enable DSI turnaround or touch PMIC rails from these images.

**Draft only for later operator review**

“An away extension may replace human darkness confirmation only while an independently qualified, fresh panel power-mode reply and independent non-emission measurement agree, with missing, stale or contradictory evidence ending the extension immediately.”

First qualify both APs attended. Future away use still needs the operator's applicable away authorization, qualifying hands-off record and all exclusions checked before launch. Sleeping counts as away. An attended grant cannot become an away grant during the run.

## Guardian delta and actual limits

[01-guardian.patch](../../workspace/public/src/mainline/s20plus_y2q_h0/server/01-guardian.patch) is the deadline and cooling change. [02](../../workspace/public/src/mainline/s20plus_y2q_h0/server/02-home-ssh.patch) changes WLAN ingress separately. **Independent review PASS_GO for attended use.** Both advisory findings were addressed in 03. Skip an abandoned worker's snapshot and log early panel health or busy refusals. The last patch adds VM inputs only.

* Admission must happen before uptime 540 s. Without it the normal deadline stays at 552 s. At 552 s require services, dark confirmation, prior admission, valid sensors, charger and a pulse aged **under 30 s**. Invalid duration falls back to 552 s. A missed 10 s beat fits. Loss of eligibility after extension requests Download at the next guardian check. Earlier boot-failure slots remain in force.
* Require zero cooling and peak below 58 °C to admit. Once admitted, levels 1–4 may persist for **less than 60 continuous seconds**. Only level zero resets the clock. A 66 °C sample, level 5 or timeout disallows extension. Existing throttling, minimum hold at 68 °C, two 70 °C peaks, TSENS loss and danger paths remain. Run 40 logged level 4 at 231 s and level 1 at 271 s. The 60 s allowance leaves 20 s beyond that observed interval.
* Other limits remain those of [base v1.2](S20PLUS_BASE_V1_H0_2026-12-23.md). CPU freshness under 700 ms, battery and gauge under 2 s, thermistor 10–40 °C, verified full off byte, status bits 1 and 3 clear, 3.10 ≤ cell V < 4.35, raw SOC 1–25,625. These are local safety limits. RepSOC is unsigned Q8.8 and Samsung truncates the 100.0% bin. No new charging, watchdog, storage, rail or reset code.
* Replayed 35/38/20/2/12/48 distinct status times for runs 23/27/29/31/33/40 through the compiled predicates. All 155 passed the power subset, including 25,603. Observed cell range 4.308–4.321 V. Missing confirmation or thermistor still refused. Replay assumes fresh clocks and prior admission, with cooling age measured from the first captured nonzero sample. It cannot certify continuity between samples.

## Service and run instructions

The [server adapter](../../workspace/public/src/mainline/s20plus_y2q_h0/server/) uses the [merged server5 sources](../../workspace/public/src/platform/base_v2/resident_ram/) at `1c8a493ea5`. Only common Debian tools and libraries come from the pinned server5 archive. The station configuration, USB mux and bootstrap remain S20+. A fresh offline repack uses `S20_TOOLS` pointing to the pinned private server5 archive and `./s20 repack server5-suffix` with a lowercase alphanumeric suffix. UFS stays disabled. No HoneyDispatch deployment, S22 station credentials, remote clock writer, public listener or S22 result protocol. PC exports contain the health history in fixed records and JSONL, a status snapshot and the recent Y2Q kernel messages. They cannot prove recovery or final uptime.

The original WPA2 association keeps running. Renew and rebind only the original tuple. Flush on expiry or mismatch. While disconnected request reassociation at most once per 30 s. SSH accepts the bound home /24, observed in runs 27 and 40. HTTP stays PC-only. New Wi-Fi connections use SSH on port 2222. New operator keys have UID 1001, with no panel, heartbeat or enrollment authority. Removal affects new logins. Keys and guest history disappear on reboot.

1. From the delivery directory use the existing authorized NCM setup once. If the session already owns it, reuse that setup. Keep the namespace and PC awake through return. Check `./s20 usb status`, `./s20 wifi id` and `./s20 usb panel read`.
2. Only on `mmcx-unproven`, issue `./s20 usb panel hold` once and repeat the read. Only on live, issue `./s20 usb panel off` once. After `host-complete`, **look at the panel**. If still lit, use `./s20 usb panel still-lit` and leave it unextended. On an uncertain result stop. Never replay off.
3. Only after seeing darkness use `./s20 usb panel confirm-dark`. Check `./s20 usb panel status` for valid ADC and eligibility. While cool, issue `./s20 usb panel admit` before 540 s, then immediately run `./s20 watch` in the foreground. Check `./s20 usb 'klog 400 | grep "Y2Q shadow"'`. Keep the normal observation and recovery owner separate.
4. Use `./s20`, `./s20 wifi`, `./s20 fingerprint`, `./s20 show` privately. Use `./s20 add PUBLIC_FILE`, verify Termux login as `operator`, then `./s20 remove PUBLIC_FILE` and verify denial on a new connection. Use `./s20 usb s20-health hourly` or `./s20 export`. Watch pins the boot, pulses every ten seconds and exports immediately and one minute before each half hour. The record file has at most 361 × 448 bytes. Samples are taken every two seconds. Missing values use −1.
5. Qualify 30 minutes with the paired panel records, verified charge-off, both links, key add/remove, minute history, self-return and healthy restoration. Only then try six hours. Require continuous pulses, complete records, renewal or controlled rebind, expected final deadline, unassisted Download and original Android health. Lack of an actual renewal leaves that part open.

## Offline evidence

Both APs passed the single-member decode and byte comparison, identical pinned rollback, separate config pins, root identity, ELF dependencies and DT comparison. Each uses 51,331,072 of 67,108,864 BOOT bytes. Relative to v1.2 the sole board DT change is the immutable duration. The board Image SHA-256 is `8923b82a41ca674f7f27a9a6282b0620f3a1dbb79492102fe9f10bafb642f6e8`. Each package passed 417 bounded loader VMs under the shared VM lock. All six input DTs × 64 slots and ten other valid handoffs reached kernel unflatten with the exact duration. All 23 intentional faults stopped as expected.

| Test | Measured offline |
|---|---|
| 30-minute guest, 19 cases | Normal, PID 1 crash and freeze returned at 552.1 s. With one missed pulse and one missing telemetry sample the guest reached 1,800.1 s. Cooling from 560 to 600 s also reached 1,800.1 s. Sustained cooling ended at 620.2 s. A 66 °C sample ended the extension at 560.3 s. |
| Hard stops and refusals | TSENS hot 8.4 s, missing 20.0 s. Unverified charger 7.8 s, later change 11.0 s. Hot or lost thermistor at 575.3 s. SOC 25,626 and cell 4.350 V refused admission. |
| Six-hour guest, six cases | Human “lit” and invalid duration returned at 552.1 s. With 21,600 s armed, heartbeat loss returned at 577.1 s and sustained cooling at 620.2 s. Both packages passed SSH, HTTP, home UID isolation, add, export, remove, denied re-entry, lease renewal, refusal and rebind. |
| Host tests | Six-hour predicate replay at 100 ms cadence. Simulated watch made 13 exports with one dropped beat. Repair model reassociated at 30 s intervals, recorded reconnection and flushed expiry. Virtual radio reached the supplicant. |

The first guest series began before the two logging-only review fixes. The final linked model passed the 30-minute steady test and the six cases on the long pack. No six-hour wall-clock guest test, real DHCP renewal, RF roam, Termux login or phone reset was performed here. A physical hang still needs the attendant. There is no new hardware watchdog.

## Useful later

* [MIPI DCS 1.2, 2014-06-16, p. 64](https://zhuoxunweihong.com/wp-content/uploads/2023/08/MIPI-Display-Command-Set-DCS.pdf#page=64) and [Linux DSI helpers, checked 2026-12-24](https://docs.kernel.org/gpu/drm-kms-helpers.html) match the retained Linux 7.2.11 `drm_mipi_dsi.h` bit definitions and `drm_mipi_dsi.c` read helper. The reply is one byte, 0–255. Only the two mode bits are proposed. No phone reply verified.
* [MSM command-mode autorefresh, 2021-01-09](https://lkml.iu.edu/hypermail/linux/kernel/2101.1/01148.html) matches 7.2.11 `dpu_hw_intf.c` and the lit frame movement. The linux-next, lore, LineageOS, postmarketOS and Samsung S20 FE, Note20, S22, Tab S7/S8 port and errata searches yielded no independent IYC2 darkness measurement.
* [RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html) and [RFC 2132 §9.2](https://www.rfc-editor.org/rfc/rfc2132.html#section-9.2), March 1997, define unsigned 32-bit lease seconds including the infinity sentinel. The narrower server5 policy accepts 120–604800 s on this LAN. Checked against the hook and guest model. The S20+ captures lack the lease option. Refusal records the field and limit in private RAM and leaves USB available.

## Traps seen elsewhere

* [S22 panel work](S22PLUS_PANEL_POWER_2026-12-14.md) could release a vote without proving a power saving. [Asahi's November 2022 report](https://asahilinux.org/2022/11/november-2022-report/) describes separate backlight control on other hardware. No matching y2q switch was established.
* [S22 server5](S22PLUS_SERVER5_IMAGE_H0_2026-12-24.md) recorded a VM return at 5,023 ms against a 5,000 ms probe deadline. Keep health collection and exports off the guardian path. S20+ run 40 lost the host profile at 1,020 s. Keep it alive for the entire reservation. Never treat a last successful export as proof of a healthy close.
