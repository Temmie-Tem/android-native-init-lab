# S20+ Debian3 panel shutdown · 23 December 2026

**H0 package built. HOLD for an hour on hardware.** Use the [Debian3 delta](../../workspace/public/src/mainline/s20plus_y2q_h0/debian3/) and its own keys. SM-G986N / y2q / IYC2 only. First attended trial **return_seconds = 660**. Without explicit admission, the service deadline remains 552 seconds. Relight on restart remains unproved.

**GCC.** The logo stayed lit in run 19. The 19:45 capture stopped before DISPCC with zero triggers. AHB/XO/HF/SF/QMIP were 1/80000000/4221/80004220/80000002 hex. Debian2 was reproduced byte-for-byte. Its gcc-sm8250.c 1294–1335 exempts XO, HF and SF. Linux 7.2.11 clk.c 1457,1488 skips both sweeps. No enabled user of these five GCC IDs appeared in any of the six returned trees of either image. The panel dmesg read was denied. In the separate run 20 clock trace, only HF appeared live among these three just before cleanup. That kernel disabled HF at gate 14. Memory slowed later, with no single cause proved. The [IYC2 DisplayDxe](S20PLUS_G986N_SCREEN_CONSOLE_H0_2026-12-23.md) 56-byte records name GCC AHB, HF and DISPCC XO. No GCC XO or SF name occurs in ASCII or UTF-16LE. **Likely** XO and SF were off at handoff. Debian2’s generic unused sweep skipped them. The last writer is unknown. Compare cached `gcc_probe_ahb_xo_hf_sf_qmip` from before the first probe write to the SSH sample.

**Gate.** AHB carries configuration. Keep HF live for the inherited MDP and DSI0. SF serves non-real-time traffic including rotation. SF and QMIP are diagnostic. Kona DTS 2490–98,2723–40, kona-sde 17–28,528–33 and Linux sm8250.dtsi 4873–92,5038–55 support this split. DISPCC uses bi_tcxo from RPMh and DSI PHY parents. Its critical local XO at +605c has no declared GCC XO parent. Kona independently marks GCC XO critical. As a precaution `hold` takes MMCX NOM once, then CCF references for inherited HF and GCC XO (IDs 24,26). At GCC +b034 require bit 0 set and 31 clear. At +b044 allow that state or 80000000. CCF sets bit 0 only. Linux clk-branch.c 62–108 polls up to 200 × 1 µs. Require CCF success and reread bits 31:0 masked to 80000001 with result 1 on both. No rate change or SF enable. The shared rail may rise. Never wake a lost fetch master. With MMCX held, recheck GCC before DISPCC. Verify MDSS GDSC, reset, eight local branches, route, host and PLL before sending. The Debian2 register tables below apply apart from that GCC row. The drain and six packets are unchanged.

**Memory.** [Run 17](S20PLUS_LEAN_RUNS_2026-12-23.md#run-17-memory-slows-down-when-linux-switches-off-unused-clocks) fell from 7469 to 226 MB/s across cleanup. Run 18 stayed at 7552 to 7565. CPU7 at 64 MiB rose from 244.33 to 12515.15 MiB/s. Both ladder logs queued genpd. Debian3 adds only `clk_ignore_unused` to the loader arguments and retains Debian2's four already-on TBU protections. No `pd_ignore_unused`. The flag neither starts stopped clocks nor holds MMCX. The separate hold is still needed. Debian3 throughput, extra power, heat and USB behavior remain unmeasured.

**Isolation.** CPU0 runs the guardian and TSENS. CPU1 runs the panel worker. A two-second caller timeout closes the channel for this boot. No guardian lock or join depends on that worker. Once dispatched, even with Wi-Fi idle, verified PON uses direct restart without device shutdown. ARM64 smp.c 1190–1269 waits about 1 s plus an optional 10 ms NMI retry. The timeout cannot cancel an in-flight provider call. Shared CCF locks, a bus-wide stall, SPMI failure or unresponsive reset firmware can still require physical recovery.

**Package.** The private directory holds new keys, link.env and checksums. AP `a1dab4eff91016052c7e0fc0d7f8f726ae04b1ebdaf4fcb861402341859c65be`, BOOT `b8121cf19e08e232b43081d977bbba1e26fa2fe3cb09d5c5a560e7ff9a3d2041`, pair.json `66cd887cde1011d4ab00215171df9460e66459ac6c2bca12393a85742b387f7d`. One regular member, 64 MiB decoded, both ramdisks, unchanged Magisk rollback.

```bash
D=$PWD/workspace/private/analysis/s20-debian3
(cd "$D" && sha256sum -c SHA256SUMS)
"$D/connect.sh" up
"$D/connect.sh" ssh status
"$D/connect.sh" ssh panel read
"$D/connect.sh" ssh panel hold     # only after mmcx-unproven
"$D/connect.sh" ssh panel read
"$D/connect.sh" ssh panel off      # only after live
"$D/connect.sh" ssh status
"$D/connect.sh" ssh memlat 7 64
```

Run each line separately. Stop on unexpected replies. Never replay hold or off. After `host-complete` and visible darkness only, use `"$D/connect.sh" ssh panel confirm-dark`. This starts thermistor sampling. It leaves the 552 s limit in force. For a separately qualified **return_seconds = 3660** session only, check `"$D/connect.sh" ssh panel status` for `eligible=1`. Then run `"$D/connect.sh" ssh panel admit` before 540 s and `while "$D/connect.sh" ssh heartbeat; do sleep 10; done`. Expiry is 30 s. The cap is 3552 s. Close sessions before `"$D/connect.sh" down`.

## Debian4 and base v1.1

**GO for a short attended trial of base v1.1.** The debian4 pieces are now part of base v1 (`s20plus_y2q_h0/base_v1`, [first run](S20PLUS_LEAN_RUNS_2026-12-23.md)), which ran as run 27. Base v1.1 is base v1 plus one [small patch](../../workspace/public/src/mainline/s20plus_y2q_h0/debian4/base-v1.1.patch). There is no separate debian4 image. Base v1.1 has not run on the phone.

**Why the battery sample never became valid. Measured in run 27.** The software refused the power chip at SPMI address 4. It expected identity 51/1f (PM8150L), but the phone answers 51/26, which Linux calls PM8150C. No conversion ever started. The old check is in [bus.h](../../workspace/public/src/mainline/s20plus_y2q_h0/long/bus.h) (`acquire_adc`) and came into Debian3 through `debian2/build.py`. It gave up for good without a message, so run 23 showed only `adc_valid=0`.

**The chip is still the right one.**

- Both IYC2 overlays read the battery from `pm8150l_vadc` channel 52, at address 4, ADC at 3100. The charger and USB sensors use channels 4f and 4d of the same ADC. The device tree keeps the older name PM8150L. Address 4 cannot be dropped.
- Samsung's ADC and GPIO drivers bind by device tree node. The ADC driver looks at the chip identity only for PMI632 and a USB input workaround (`qcom-spmi-adc5.c` 408, 486 and 1255). So stock drives this same 51/26 part with this layout.
- Linux 7.2.11 `sc8180x-pmics.dtsi` lists a PM8150C at address 4 with the same ADC5 at 3100, the same ground channel and GPIOs at c000.

**Fix.** Exactly 51/26 is accepted. The old expected value 51/1f is now refused like any other.

**Conversion code, already in base v1.** It waits for "done" like stock, up to 100 ms. The old code also required a "pending" bit that this 250 Hz kernel can see only in the first read. Whether that would have failed on the phone is unknown. Each sweep converts ground first, then the thermistor, which proves new data. A bad sweep withdraws validity at once and is retried. A judged reading above 40 °C ends the run. Without a sample younger than 2 seconds no longer stay is possible.

**Status.** `extension=` names the first condition that blocks a longer stay. `adc=` names the last step, with raw values after it. `gpio5_40_46` shows how the firmware left the thermistor pin. `panel sense` starts only the thermistor. `klog [lines]` prints at most 2,000 lines and 128 KiB of the kernel log. All guest users can read it.

**Clocks.** `clk_ignore_unused` is gone. The kernel keeps `gcc_disp_hf_axi_clk` by its own flag. The panel path needs nothing else from the removed option:

| Item | Without the option |
|---|---|
| GCC display AHB | Set on at probe, not subject to cleanup |
| GCC display XO | Off at handoff. `panel hold` turns it on. Its flag stays |
| GCC display SF | Off at handoff, not needed. Its flag stays |
| Four MMNoC TBU domains | Kept if on, as in Debian2 and Debian3 |
| MMCX | A power domain. `panel hold` keeps the vote |
| Display clock controller | No Linux driver, so no cleanup. Its sources are XO, its own PLLs and the DSI PHY, not a GCC PLL (dispcc-kona.c 93–200) |

Run 21 turned the other 28 clocks off on this phone and memory stayed fast. They belong to USB, UFS, QUP, PCIe, GPU, NPU, random generator and boot ROM. Run 27 booted and worked in this state with the panel left on. The panel sequence has not run in it yet.

**Display clock release: left out.** The driver proves an idle DSI host, stopped autorefresh and a stable line counter. It does not read whether the display memory interface (VBIF) has finished every request. Missing are the reviewed VBIF halt and acknowledge registers for this chip, a check that the source pipes stopped fetching, and one phone run that measures memory before and after. A wrong guess repeats the slow memory of run 22.

**Checks.** The static package audit passed. It covers the AP, rollback, loader inputs, device tree, config and RAM filesystem. Three guests passed. `sense` accepted 51/26, gave valid samples and returned at 552.07 s. `adc-sid` answered 51/1f, was refused and returned at 552.07 s. `normal` passed. The keys, link and build identity are new.

Earlier, the debian4 image with the same conversion code passed 70 guests with no failure. They include cold, open, stuck, stale and faulty sensors, a hot one at 12.7 s and 575.4 s, a lost one at 575.4 s, no admission at 552 s and the full hour at 3,552.05 s. That image is gone. The 394 loader cases and the longer guests were not repeated for base v1.1.

| File in `workspace/private/analysis/s20plus-y2q-base-v1.1-20261223/` | SHA-256 |
|---|---|
| `packaged/AP.tar.md5` | `053b86cdabad319ea5a916215b4182b5a4eda42860c7f1d63e023d5d11c7ffeb` |
| `packaged/boot.img` | `275441672e55365a068f44e0bc9442729af37e5a91447616b4e49cce7f995e3b` |
| `packaged/pair.json` | `4ee4852c1a7db79d4f3a53803d6071bf1d121cf7462a4c1e67f9e326f4b240c5` |

**Run.** Use **return_seconds = 660** for a short trial, 3660 from the start for an hour.

```bash
D=$PWD/workspace/private/analysis/s20plus-y2q-base-v1.1-20261223
(cd "$D" && sha256sum -c SHA256SUMS)
"$D/connect.sh" up
"$D/connect.sh" ssh status
"$D/connect.sh" ssh panel sense
"$D/connect.sh" ssh panel status          # want adc=ok, adc_valid=1
"$D/connect.sh" ssh panel read            # expect mmcx-unproven
"$D/connect.sh" ssh panel hold            # once
"$D/connect.sh" ssh panel read            # want live
"$D/connect.sh" ssh panel off             # once
"$D/connect.sh" ssh panel confirm-dark    # only if a person sees it dark
"$D/connect.sh" ssh panel status          # want extension=allowed-if-admitted
"$D/connect.sh" ssh panel admit           # before 540 s, only for the hour
while "$D/connect.sh" ssh heartbeat; do sleep 10; done
```

Start the heartbeat loop right after `admit`. A gap of 30 seconds, an invalid temperature, cooling or a charger fault ends the longer stay at once. If the firmware left the thermistor pin loaded, a false hot reading at `panel sense` can end the run early.

**Missing for HoneyDispatch on base v1.1, compared with the [S22+ server image](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md):**

1. **Firewall.** No nftables in the kernel. The built-in input filter admits only ports 2222 and 8081. There is no output rule and no rule per user. Port 18080 is closed.
2. **Programs.** No Python 3, no sqlite module, no Honey app, proxy, admin helper or export command.
3. **Services.** No Honey units, separate network and user for the app, size-limited log volumes or memory limits. The kernel has memory cgroups but no CPU sets.
4. **Clock.** No UTC step from the PC. Records would carry wrong dates.
5. **PC side.** No start, test and export script for this image, and no health check that covers the app.
6. **Time and recovery.** The hour depends on the panel, thermistor and heartbeat. There is no hardware watchdog, so a hung kernel needs a person at the phone.

## Debian2 · historical H0 results and instructions

| Command | H0 decision | Limit |
|---|---|---|
| `panel read`, `panel status` | PASS_GO | Read is passive. Status only shows the last snapshot. Ignore CC fields beyond `cc_read` and all downstream fields after a gate fails. |
| `panel hold` | PASS_GO in model, HOLD on hardware | Optional, once, only after MMCX refusal with live GCC. This requests a shared SoC power vote. Its hardware use was not approved here. |
| `panel off` | PASS_GO in model, HOLD on hardware until the supply path qualifies | Requires a live read and immediate recheck. Any admitted attempt is spent. |
| `panel idle`, `panel on` | HOLD | Idle always refuses. No on command. Neither Download nor Android relight is certain on this AP. |
| `panel confirm-dark`, `heartbeat` | PASS_GO in model, HOLD for extended physical use | A human must see darkness on this boot. Confirmation starts fresh thermistor sampling. Never infer darkness from DMA completion. |

No phone access, runner invocation, grant change or transfer. H0 creates no authority. Use **`return_seconds = 660`** for the initial attended ten-minute study. Do not send continuing pulses there. The configured guest requests Download at 552 seconds. An extension session needs **`return_seconds = 3660`** from the outset, including 108 seconds of host allowance. The guest cap is 3552 seconds of uptime. A host wait cannot change the guest deadline.

### Decision and risks

1. **Lowest risk.** [Run 8](S20PLUS_LEAN_RUNS_2026-12-23.md) found HF and SF AXI both 80004220 and QMIP 80000002. A lit command panel can keep its frame. Reuse only the clock and power preservation part of [screen.patch](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/screen.patch). Linux skips unused cleanup for HF, SF and display XO. Only already-on MMNoC TBUs stay on. No simplefb, redraw or global ignore-unused. Existing SMMU behavior remains a risk.
2. **Conditional vote.** Debian1 has no bound DISPCC owner. The kernel cannot infer MMCX from GCC or a deferred probe. The separate hold uses the exact unbound SM8250 DISPCC node, domain index 0, provider SM8250 RPMhPD, cell 6. Attach a virtual consumer, request NOM 256 and resume once. Require runtime enabled, active, usage positive and actual consumer performance state 256 before every downstream sample. No panel supply or PLL programming. Before sync the provider can clamp to its highest corner. This can raise the shared rail. See Linux `drivers/pmdomain/core.c` 532–561,1309–12 and `qcom/rpmhpd.c` 964–1007,1047–76. A blanket no-vote limit ends the sequence at the first refusal.
3. **Higher risk, omitted.** If any required clock is off, do not seed a PLL, enable a branch or bind DRM. Dividers cannot establish valid bias, parent, DPHY, reset state or live lanes. Linux 7.2.11 `dispcc-sm8250.c` 571–594,1361–74 configures both PLLs and gating. `msm_mdss.c` 373 and `dsi_phy_7nm.c` 494–539 can reset hardware. A resource claim and a polling deadline cannot rescue a hung bus access.
4. **Highest risk, omitted.** IYC2 DTBO 0/1 fragment 171 specifies reset GPIO 82 and TE 66. No independent display enable was found. The S2DOS05 ELVSS value 2000 configures short detection when leaving the off state. See `ss_dsi_panel_common.c` 4192–4231,4285–4301. Stock first finishes the DSI table, then applies any valid enable low, optional reset delay and conditional reset, pinctrl and reverse VCI, VDDR, VDD3 release. No off sleeps specified. The 10 ms VCI wait is on-only. AOT can suppress reset and regulator release. See `dsi_panel.c` 559–624,5650–74,5730 and `dsi_pwr.c` 77–106,176–202. No safe isolated GPIO or rail shortcut was established.

The [S22+ vote study](S22PLUS_PANEL_POWER_2026-12-14.md) dropped an owned ICC request then a PM reference after shutdown. It did not prove lower power. Here the retained branches still need a floor. No independently owned ICC vote exists. Keep the reference even on partial failure. The guest continues on its original timer after ordinary command failures. A failure after TE disconnect may leave refresh stopped or the panel only partly programmed. No reset, speculative relock, retry or other fallback follows a partial send.

### Exact register basis

Hex offsets below add to these SoC register bases. All reads are 32-bit. Read-only rows have no new value, write delay or writeback. Unchanged fields are preserved. Sources refer to the Samsung Kernel.tar.gz identified in [stock acquisition](S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md), unless marked Linux. K is vendor/qcom/kona.dtsi. Y is kona-sde.dtsi. H is techpack/display/msm/dsi/dsi_ctrl_reg.h. C is dsi_ctrl_hw_cmn.c.

| Bank and offsets | Required observation | Basis |
|---|---|---|
| GCC 100000 + b00c,b044,b034,b038,b020 | AHB, XO, HF and SF require bit 0 set and 31 clear. QMIP recorded only. Read via bound GCC regmap. | K2443–49, gcc-kona.c 1880–1936,2642–54. Linux sm8250.dtsi 4688–91. |
| GCC + 7d050,7d058,7d054,7d06c | Existing provider keeps its four votes only where powered at init. No command writes. | K2580–2614. Linux gcc-sm8250.c 3280–3314 and gdsc.c 478–515. |
| DISPCC af00000 + 3000,2000 | MMCX first. MDSS power bit 31 set, override, HW control and collapse bits 2:0 clear. Core reset bit 0 clear. | K2489–98,2723–40. dispcc-kona.c 1501. Linux gdsc.c 21–30,88–91. |
| DISPCC + 605c,2080,200c,2024,2028,202c,2004,2038 | XO, AHB, MDP, VSYNC, BYTE0, BYTE0_INTF, PCLK0, ESC0 each enabled and not halted. | dispcc-kona.c 1419,862,1240,1383,880,898,1293,1204. Y585–91. |
| CTL ae02000 + 200 × n, n 0–5, + f4,64 | Exactly one INTF_ACTIVE = 2. Others zero. Routed scheduler bit 0 idle after drain. | Y4–7,43–48. sde_hw_ctl.c 27,37,978 and sde_encoder_phys_cmd.c 825–26. |
| INTF1 ae6b800 + 26c,ac,2b0 | No video bit 0. Sample frame and write line twice 50 ms apart. AR on requires frame progress. Drained line low 16 = 0 or 3200. | Y77–80. sde_hw_intf.c 40,65,82,630–33. sde_encoder_phys_cmd.c 768–803. |
| DSI0 ae94000 + 0,4,8,c,5c | Version 2.4.0 or 2.4.1. CTRL & 1f7 = 1f5. STATUS 0, or 5 only with AR enabled. Require 0 after drain. FIFO error mask cccc4489 clear, idle mask 11111000 set. Height high 16 = 3200. | Y571–78. H9–12,32. C114–26,442,1057–77,1590–96. Linux dsi_cfg.h 27–28. |
| DSI0 + 84,a8,100,11c,2d8,330 | Trigger 4 or 80000004, lanes 1f00 set and idle low 1f set, scheduled DMA bit 28 clear, clocks include 23f. CPHY and split bit 0 clear. | H42,51,74,147,149. C68–78,114. dsi_ctrl_hw_1_4.c 46–81,190–202 and _2_2.c 15,42–50. |
| DSI0 + 68,b4,c0,120 | Reject ACK mask 1938000, lane errors 11111, timeout 111 or PLL unlock 10000. | H35,54,57,75. C1035–1108. |
| PHY ae94400 + 3c, PLL ae94900 + 1b0 | Require control 1 and lock bit 0 set. | kona-sde-pll.dtsi 2–13. dsi_phy_hw_v4_0.c 31,121 and dsi_pll_7nm.c 134,1331–42. |

The Linux config NoC has a CN0 keepalive including display_cfg (`interconnect/qcom/sm8250.c` 1483–1503). This is source evidence. Bus and domain transitions on this image remain unmeasured. The disabled MDSS node, no DRM, no DISPCC driver, no modules or devmem and exclusive bank claims exclude ordinary Linux writers. They cannot rule out firmware intervention.

| Writes in order | Old check and new value | Delay and readback | Stock source |
|---|---|---|---|
| INTF1 + 288,2b4 | If AR = 80000002 require external TE. Clear TE bit 20 only, then AR bit 31 only. Skip both for idle AR 0 or 2. | Exact readback after each. Poll every 2–2.1 ms up to 200 ms. Require stable route, idle, frame and line over another 50 ms. | sde_hw_intf.c 517–23,601–07 and sde_encoder_phys_cmd.c 1873–1908. |
| DSI0 + 15c,1ec | TPG and clear idle zero. TPG 0, local command FIFO clear 1 then 0. | 1 µs pulse. Read both zero. Repeat after each completion. No host or panel reset. | H89,126. C761–68. |
| DSI0 + 110 | Reject errors or unknown bits. Preserve enables, W1C only DONE bit 0, arm bit 1. | Require DONE low and unchanged other latches before trigger. ACK bit 0 only after idle DONE and read low. | H71. C884–957,970–98. |
| DSI0 + 15c,17c | From zero select 30006. Push only the three stock groups below. | Read back TPG. FIFO is a push port. Verify indirectly by completion. | H89,96. C704–30. |
| DSI0 + 3c,4c,90 | DMA 14000000 or 10000000 and length within 24 bits. Set HS embedded 10000000 and length 12,20,8 bytes in turn. | Both read back, barrier, strobe 1 once. Poll every 10 µs up to 5 ms. Error wins. Require idle and fresh DONE. | H24,28,45. C731–56. The poll budget is local. |
| DSI0 + 3c,4c,110 | After all three groups and stable recheck, restore original mode, length and interrupt enables only. | Exact readback. TE and AR stay stopped. | Same fields. Local success-only cleanup. |

Both IYC2 panel overlays have 12 timings each. The compiled tables are at DTBO 0/1 lines 13268–13680 in the retained dtc output. All agree with `dsi_panel_S6E3HAB_AMB677TY01_wqhd_octa_cmd.dtsi` 3064–73. HS groups are vendor open + Display Off, vendor close + open + Sleep In, then vendor close. There is **no** wait after Display Off. Wait 160 ms after the last close. The shorter display-only table at 978 is insufficient. LAST and delay parsing follow `dsi_panel.c` 719–55,789–91,2461–65. Padding follows `dsi_ctrl.c` 1093–1134,1522. FIFO bypasses external command memory.

### Stay and evidence

Use repeated `status` samples before and after at the same load and connector. Compare sample age, battery `ua` and `input_uA`. MAX77705 gauge 36 register d0 is read-only. Multiply by 125 µA, reject the ambiguous sign bit. See [the earlier reader](../../workspace/public/src/mainline/s20plus_y2q_h0/diagnostics/readers.c) 342–52 and Linux max77705-hwmon.c 24–30,51–67. A current step supports a change but cannot prove sleep. No read turnaround was validated for DCS 0A. Look while SSH still works.

[Debian1](S20PLUS_G986N_DEBIAN1_H0_2026-12-23.md) retains its independent guardian, one-shot charge disable, slot latch and priority of thermal and charger faults. The [long policy](S20PLUS_G986N_LONG_STAY_H0_2026-12-23.md#charger-review) supplies the ADC5 sequence only. No charge enable. After confirmation, an independent worker verifies SID0 and SID4 identities at 104–105. SID4 ADC5 base 3100 checks +08 idle, reads +42–46, writes masked bytes, reads all five back and writes +47 = 80 once. Require busy then EOC within 20 polls of 100–180 µs, channel 52 and +50–51 result.

Exact masks and field sources are in [long/writes.h](../../workspace/public/src/mainline/s20plus_y2q_h0/long/writes.h) 8–43 and [long/charge.h](../../workspace/public/src/mainline/s20plus_y2q_h0/long/charge.h) 44–105. Require five valid samples, 10–40 °C, spread ≤50 mV, sweep under ⅓ second and age under 2 seconds. A hot result requests early return. The shared WPC thermistor needs independent physical comparison. The cached MAX TEMP is never a substitute.

Only UID 1000 can submit the exact pulse. Require confirmed darkness, buck-only acceptable snapshot and valid gauge under 2 seconds old, all 14 TSENS fresh under 700 ms and below 58 °C, no cooling or alarm. Pulse every 10 seconds. Expiry is 30 seconds. At 552 only the admitted service slot can extend. Losing eligibility during extension requests immediate return. The guardian never calls display, I²C or ADC code to decide. A wedged CPU, SPMI or lost reset remains a physical recovery risk.

### Delivery and use

[Debian2 delta](../../workspace/public/src/mainline/s20plus_y2q_h0/debian2/) on `8220283fbb` uses the retained [Debian1](S20PLUS_G986N_DEBIAN1_H0_2026-12-23.md) board and model overlays. Private `workspace/private/analysis/s20-debian2/` contains the only new pair, client, link.env, keys, stock excerpts, guest logs and retained sources. Keep them private. The inherited stage profile string is `debian1-h0`. Identify Debian2 by its own pair, nonce and AP.

| Item | Bytes | SHA-256 |
|---|---:|---|
| packaged/AP.tar.md5 | 34109481 | `f6784b6f13348a21c4f671526909ecc4e555156a83a5865f204a261ab4960091` |
| packaged/boot.img | 67108864 | `d09ed7949fecb0d7c728dddbb154ce56997f458a716321abde83c5b647ce3407` |
| packaged/pair.json | 1635 | `0490cba90d25e62f4f3ce1b6209c6f1a9b1c8de5327278dd581e70f1dcab4775` |
| Board Image | 8499208 | `07bda597c210daf4289b4e5fefcd1e197ba65b87606567100e9f392f6b8d0c8c` |
| Model Image | 9566216 | `570117950cc51be4fa72f513f8c85c7ac96c01b9c3ce971f4364b61c7ee7a289` |
| DTB | 113457 | `cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4` |
| Static init | 598000 | `b22c10357ec19b6eb43a5bd2902deaeb78c68d91be1381cf18a00c852024920a` |
| Zstd newc | 14153407 | `8a689d69c3ce2e26245129f72922cb7c6213b50bc1b00e07a54196f0f4e90105` |
| Handoff | 24932360 | `aba21b5b48b63d8c9c57c56c1b6a3dfe576b8875593f1d5fca55c40637236263` |

Both APs contain only a regular boot.img.lz4. The original Magisk AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`, compressed member and decoded 64 MiB BOOT `d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc` match Debian1. Board runtime extent is 8,978,432 bytes. Both ramdisk copies fit. Page-aligned end 40,677,376 precedes AVB at 40,681,472. The retained signature does not authenticate this build.

For a separately authorized attended boot, use each line individually. Stop on any failed read except the specific conditional hold below. Never replay hold or off after an uncertain reply. A cached status request and ordinary service checks are safe alternatives.

```bash
D=$PWD/workspace/private/analysis/s20-debian2
sha256sum "$D"/packaged/{AP.tar.md5,boot.img,pair.json}
"$D/connect.sh" up
"$D/connect.sh" ssh status
"$D/connect.sh" ssh panel read
# Only after mmcx-unproven and only if the shared vote is in scope
"$D/connect.sh" ssh panel hold
"$D/connect.sh" ssh panel read
# Only after live
"$D/connect.sh" ssh panel off
"$D/connect.sh" ssh panel status
"$D/connect.sh" ssh status
"$D/connect.sh" web
"$D/connect.sh" wlan-ssh status
# Separate extension session only, after host-complete AND seeing the screen dark
"$D/connect.sh" ssh panel confirm-dark
"$D/connect.sh" ssh status
# Only after eligible=1 and with the long host wait
while "$D/connect.sh" ssh heartbeat; do sleep 10; done
# Stop the loop and close client sessions before cleanup
"$D/connect.sh" down
```

### Host verification

**PASS_GO H0.** After the review fixes, 24 panel guests and all 25 Debian1 regressions passed. The UID 1000 lab account exercised order refusals, read, off, confirmation, pulse and status over pinned VM SSH. HTTP still worked. Separate virtual WLAN admission and synthetic passive scan passed. Real association and USB timing remain unmeasured on Debian2.

The [independent decoder](../../workspace/public/src/mainline/s20plus_y2q_h0/debian2/audit.py) compared every logged FIFO word, including LAST and padding, with the 24 timing tables from DTBO `b1135536cc5016352fa38a5406d42c67197c8134d5215cba8e5bba65f9d9dded`. The virtual backend models MMCX and display registers. It does not exercise physical regulator, clock, bus or DSI timing.

Private `checks.json` and `panel-checks.json` bind the final results. The 811 input and output DTs were byte-verified in `trees.tar.gz`. Builds ran sequentially at -j6. Observed usage reached about 4.4 GiB before cleanup. About 382 MiB remains. No build VM remained.

| ARM64 test | Observation |
|---|---|
| Loader | All 384 tree/slot pairs and ten controls reached unflatten. All 23 negatives rejected, including unequal ramdisk. |
| Live, already idle, conditional hold | Three clean completions. Hardware path remains unmeasured. |
| Clocks off, GDSC, XO, byte, dual route, failed vote or state restore, DSI busy, stale DONE | No trigger. The bus model rejects crossing a failed clock or power check. |
| Stuck AR readback, endless transfer, clock loss during drain | No trigger. Missing DONE stopped after one trigger. Error with DONE stopped after two. No resend. |
| No visual confirmation, stale ADC, ordinary service | Returned at 552.073 s. Pulse loss returned at 574.745 s. Invalid gauge at 575.057 s. Hot battery at 575.369 s. Sustained pulses reached 3552.057 s in virtual time. |

Independent review found that genpd resume can ignore performance restore failure, the separate DISPCC XO was missing, and separate gauge fields could race. The confirming review passed active-state verification, the added clock check and one release/acquire timestamp. Model fault names now avoid old USB busy and stale TSENS injections. No live power or relight claim follows.

Rebuild from this worktree root with the same retained inputs. Use a fresh private directory. The new identities change hashes. All VMs use the inherited timeouts and no host NIC.

```bash
set -eu
umask 077
S=workspace/public/src/mainline/s20plus_y2q_h0
D=$PWD/workspace/private/analysis/s20-debian2
P=$(mktemp -d "$D.XXXXXXXX")
mkdir "$P/tmp" "$P/stock"
cp "$D/stock/dtbo" "$P/stock/"
export TMPDIR="$P/tmp" PYTHONDONTWRITEBYTECODE=1
B=$PWD/../android-native-init-lab-usbhost/workspace/private/analysis/s20-debian1
J=$PWD/../android-native-init-lab-s20port/workspace/private/analysis/s20plus-y2q-7-rc0-id-20261223
E=$PWD/../android-native-init-lab-usbeth/workspace/private/analysis/s20plus-y2q-7-station2-20261223
A=$PWD/../android-native-init-lab-resident/workspace/private/scratch/ram30-armed
M=$PWD/../android-native-init-lab/workspace/private
for stage in root model board package loaders; do
  python3 -B "$S/debian2/build.py" "$stage" "$P" "$B" "$J" "$E" "$A" "$M" >"$P/$stage.log" 2>&1
done
for t in live idle ssh busy clocks gdsc xo byte dual ar drain loss timeout error stale no-vote hold-failed pstate steady expire gauge adc-hot adc-old blind; do
  python3 -B "$S/debian2/test.py" "$P" "$E" "$A" "$M" "$t" >"$P/$t.log" 2>&1
done
for t in normal crash freeze init-hang no-udc no-enumeration stuck wet throttle mismatch p-entry-off hot missing never p-readback p-changed no-pon write-fail lost-write hot-lost absent unit wifi-fail lan radio; do
  python3 -B "$S/debian1/fixture.py" "$P" "$E" "$A" "$M" "$t" >"$P/test-$t.log" 2>&1
done
python3 -B "$S/debian1/check.py" "$P" "$E" "$A"
python3 -B "$S/debian2/audit.py" "$P"
```

## Useful later
* **Debian3, confirmed against IYC2 and Linux 7.2.11.** [GCC 5bf0584a](https://android.googlesource.com/kernel/msm.git/%2B/5bf0584aba453baf52fc8ee1013d4b5717771290/drivers/clk/qcom/gcc-kona.c) and [DISPCC 33b671f6](https://android.googlesource.com/kernel/msm/%2B/33b671f607d2e7fe630428dca64ca33cf6864c73/drivers/clk/qcom/dispcc-kona.c) separately protect XO. See stock gcc-kona.c 1922–36 and dispcc-kona.c 1419–31. [Upstream NoC de03b17e](https://code.googlesource.com/linux/torvalds/linux/%2B/de03b17ec046d81c4713bc54306579b9024fc513/drivers/interconnect/qcom/sm8250.c) matches local sm8250.c 634–56. [linux-next 85699c5d](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/85699c5d15457c83c2c7ec7c6a43259dec0819c1/drivers/clk/clk.c) has both cleanup exemptions. None measures firmware votes.

Search covered upstream, linux-next, lore and mirrors. Direct lore results were unavailable. The dated LKML mirrors below provided patch text. Dates for undated project pages are access dates, 2026-12-23. No external code or binaries were imported.

* **Confirmed in local sources.** [Upstream SM8250 6f771ce6](https://code.googlesource.com/linux/torvalds/linux/%2B/6f771ce6c3bb2c4dc9d348b578871c7adb8b285b/arch/arm64/boot/dts/qcom/sm8250.dtsi) separates MMCX, MDSS and DSI clocks. [Qualcomm ea5b69a0](https://android.googlesource.com/kernel/msm-extra/display-drivers/%2B/ea5b69a0327130b9553a3ad6ede3efb2734be756/msm/dsi/dsi_ctrl_hw_cmn.c) has the TPG-local clear also present in IYC2 C761–68. [Autorefresh, 2021-01-09](https://lkml.iu.edu/hypermail/linux/kernel/2101.1/01148.html) matches the firmware setting in [the screen study](S20PLUS_G986N_SCREEN_CONSOLE_H0_2026-12-23.md). Its live value remains unknown.
* **Confirmed in Linux 7.2.11.** [linux-next 2506121f](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/2506121f625586726f593dc5e726248cdcf5e7fe/drivers/gpu/drm/msm/dsi/phy/dsi_phy_7nm.c) also checks PLL lock on prepare. [Pixel parent change 235c36a8](https://cos.googlesource.com/third_party/kernel/%2B/235c36a86cb76f18abaad4fc0042a506c005c315) matches our PCLK flags. [S20 x1q af7bf2a2](https://git.zx2c4.com/wireguard-linux/commit/arch/arm64/boot/dts/qcom/Makefile?id=af7bf2a2bf8fe01b6e2f68af19517a4eec48bdbb) shares Samsung board support. Keep the y2q panel table.
* **Plausible comparisons, unchecked on this phone.** [postmarketOS 2023-03-27](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/3981) reports built-in display modules for occasional loss. Compare [LineageOS S20 FE](https://blob.lineageos.org/preview/wiki/519000/devices/r8q/variant2/), [r8q UEFI](https://github.com/sitsirK/r8q-arch) and [Tab S7 SM8250](https://github.com/Iamtianyuyang/steamos-tabs7) for bring-up. None validates a y2q supply change.
* **Other hardware, unchecked here.** [S22 r0q](https://github.com/cammo1997/SM-S901E-Linux-Part-Working) translates vendor display tables. [Tab S8+](https://github.com/aaronsb/sm-x800-linux) implements native DSC for S6TUUM1. [Asahi](https://asahilinux.org/docs/hw/soc/display-controllers/) distinguishes internal and external controllers. These are references for a full driver.

## Traps seen elsewhere
* **Debian3.** [ARM64 stop IPIs, August 2024](https://lkml.iu.edu/2408.2/07310.html) match our timed waits. [S22+ early stalls](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md) and [the interrupted return](S22PLUS_PANEL_POWER_2026-12-14.md#interrupted-control-return) leave reset and observation separate. S22+ server2 already forces both ignore flags according to its December 23 clock assessment. Its bandwidth gap cannot corroborate this cause. The [S22 r0q port](https://github.com/cammo1997/SM-S901E-Linux-Part-Working) reports a garbled framebuffer with built-in DISPCC (accessed 2026-12-23, untested here).

* **Contradicted by IYC2.** [S22+ Dec 7](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-07.md) skipped a busy autorefresh path. [Dec 8](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-08.md) drained it, but its four packets, 2340 lines and delays do not apply here. [Dec 14](S22PLUS_SESSION_OLED_2026-12-14.md) finally paired a dark screen with a still-live session. The [vote trial](S22PLUS_PANEL_POWER_2026-12-14.md#interrupted-control-return) later lost the first return observation despite service success.
* **Confirmed in local code, hardware applicability unknown.** [GDSC timing fix 2022-03-14](https://lkml.rescloud.iu.edu/hypermail/linux/kernel/2203.1/07774.html) addresses rapid transitions. Local Linux uses waits 2/2/15. [PLL lock failure 2026-06-19](https://lkml.iu.edu/2606.2/06639.html), [PHY sequencing proposal 2026-09-23](https://lkml.iu.edu/2609.2/22086.html) and [cleanup proposal 2026-12-14](https://lkml.iu.edu/2612.1/16390.html) argue against cycling parents. Local vco_prepare still exits on failure without that cleanup. No specific y2q silicon erratum was established.
* **Contradicted identity.** The [Note20 Ultra page](https://github.com/Glaysia/c2q-arch) describes r8q in the body. Excluded. A [2022-12-21 SM8250 DSC report](https://lkml.rescloud.iu.edu/hypermail/linux/kernel/2212.2/04919.html) describes corruption on other hardware. It is a lead only, unverified on y2q.
