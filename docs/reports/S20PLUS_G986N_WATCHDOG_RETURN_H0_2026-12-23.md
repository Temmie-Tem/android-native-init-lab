# S20+ IYC2 hang recovery · 23 December 2026 · H0

**Inferred decision — keep the PID 1 Download timer and the physical keys.** Use the existing APSS node for an
opt-in, attended arm/feed/disarm test. **Do not rely on a bite for PC recovery.** TrustZone has a bite handler,
XBL can divert into a dump path before ABL, and ordinary boot can load the same experiment again.
The missing pieces are a demonstrated reset destination and a one-use decision that survives reset (§§2–4).

**Measured** [run 2](S20PLUS_LEAN_RUNS_2026-12-23.md#run-2-opp-one-gated-mux-write-and-the-timed-return)
lines 15–36 records untouched Download at +189 s, original restore, healthy closure and no RAM record.
**Inferred** the 150 s return worked. **Unknown** which hardware reset occurred. This run supplies no bite evidence.

**Evidence key.** **M** measured bytes or recorded observation, **S** source-derived, **I** inferred or proposed,
**U** unknown or unsuccessful lookup. Labels apply through the next label. All binary offsets below are hex.
Scope is SM-G986N / y2q / G986NKSS8IYC2 only. Files only, no new handset, VM or kernel build.

* **M** `K` = SM-G986N.zip → SM-G986N_KOR_13_Opensource.zip → Kernel.tar.gz (SHA-256 prefix `4ed0aa2f390d9d84`).
  `V` = K/drivers/soc/qcom/watchdog_v2.c, `D` = K/drivers/samsung/debug/sec_debug.c,
  `H` = K/include/linux/samsung/debug/sec_debug.h, `R` = K/drivers/power/reset/msm-poweroff.c,
  `P` = K/drivers/input/misc/qpnp-power-on.c, `Kona` = K/arch/arm64/boot/dts/vendor/qcom/kona.dtsi.
  `IK` = identical embedded configs from boot.img and recovery.img, IKCFG_ST at file offset 198c680, gzip eight bytes later.
* **M** `C` = supplied `s20plus-y2q-usb-mux-return4-20261223/candidate`, `cfg` = C/kernel-build/.config,
  `L` = C/linux-6.18 (Makefile:2–4), `Q`, `W`, `WC` = `L/drivers/watchdog/{qcom-wdt,watchdog_dev,watchdog_core}.c`
  respectively, `SCM` = L/drivers/firmware/qcom/qcom_scm.c, `SoC` = L/arch/arm64/boot/dts/qcom/sm8250.dtsi.
  These five files match the supplied model-src copies. `Y` = [y2q sources](../../workspace/public/src/mainline/s20plus_y2q_h0/).
* **M** IYC2 BL.tar.md5 (SHA-256 prefix `c79ee6599055cb09`), LZ4-decoded file offsets `X` = xbl.elf, `T` = tz.mbn,
  `F` = devcfg.mbn. PE offsets start at MZ. In gzip output from X+c6488, `DX` = QcomWDogDxe +162d7c,
  `B` = QcomBds +51a0ac, `RR` = ResetRuntimeDxe +cba6c, `PM` = PmicDxe +3ba914.
  `A` = LinuxLoader PE +2560e8 in LZMA-alone output from abl.elf+3078. Branches show possible execution only.

## 1. Who runs the application watchdog

**M** Merged each of the three BOOT bases (+3240000, +32c1088, +334210c) with each supplied overlay
(`0.dtbo.dts`, `1.dtbo.dts`:4–6, board IDs 13/14). All six agree with Kona:676–686. Recovery has the
same bases at +3d5f000, +3de0088, +3e6110c. C/board.dtb and C/handoff/bound-board.dtb match byte for byte
(`5237751d0b422ac5` prefix). **M** cfg:1280 has WATCHDOG off, as does the model config at usb-model-kernel/.config:1292.

| Item | IYC2 stock | Return4 and Linux 6.18 |
| --- | --- | --- |
| Block | **M** Enabled `qcom,msm-watchdog`, 0x17c10000 length 0x1000, BOOT +3246b68/+32c7bec/+3348c20. IK:3150,5285–5288 selects v2, IPI and forced panic bite. | **M** Enabled /soc@0/watchdog@17c10000, same range, `qcom,apss-wdt-sm8250` then `qcom,kpss-wdt`, board.dtb +18250–182df. **S** Fallback matches Q:190–194,330–347 and L/Documentation/devicetree/bindings/watchdog/qcom-wdt.yaml:44–45,80–105. |
| Registers | **S** RST/EN/STS/BARK/BITE at +04/08/0c/10/14. v2 reads count from STS[20:1], writes EN=3 with wakeup enabled (V:44–53,405–415,966–971). | **S** Same layout. EN=1, ping writes RST=1, stop writes EN=0. STS bit 0 maps to CARDRESET (Q:23,33–39,74–101,276–277). **U** Persistence and uniqueness of that bit across IYC2 firmware. |
| Interrupts | **M** SPI 0 bark and SPI 1 bite, both level high. **S** v2 obtains both, requests bark rising, no Linux bite handler (V:926–942,1046–1048). | **M** SPI 0 rising only, board +182c4, SoC:6099–6104. **S** First IRQ enables one-second pretimeout. Defer or request failure can block probe, absent IRQ can mean no pretimeout (Q:253–268). |
| Time | **S** No clock phandle here. Default 32,765 Hz, pet 9,360 ms after CPU checks, bark 11 s (360,415 ticks), bite 14 s (458,710). V:136–148,652–689,946–951,1053–1070 and Kona:682–685. | **M** Fixed sleep clock phandle 0x2f, 32,764 Hz (+9f4–a34,+182c0). **S** 20-bit limit, max 32 s, default bark/bite 29/30 s (950,156/982,920 ticks) with IRQ, 30/30 without. SoC:86–90, Q:74–84,190–194,246–285. |

**S** v2 registers at pure_initcall, starts from probe and feeds from a kernel thread (V:952–988,1091–1102,1136–1141).
The overlays' 16 s setting belongs to a disabled charger node (both DTS:499–512). **U** Actual APSS tick rate,
trigger delivery and sleep behavior. **I** Keep the upstream IRQ and clock pending a count-versus-time sample.

### Before Linux

* **M** DX+1424–1470,14f8–15bc checks a debug condition and `ForceEnableHWWdog` (+3fa6).
  The missing-variable fallback byte +3e62 is zero. On the enable branch +1650–1688 uses +60c8 = 25 times 1,000
  and calls the set/enable interfaces. +1474–14a8 requests the ExitBootServices event (+6028) with callback
  +16e4–1708, which calls disable if marked active. +21c8–221c dispatches through table offset 72.
* **M** The fallback lookup DX+22fc–235c,+6150 matches X+ba720. X+acf30–acf4c publishes the pointer to
  X+bab68, whose +72 points at X+bab10. Enable/stop/set dispatch to X+b0b14/b0cc0/b0af0.
  X+b0a50–b0ab0 defaults a zero interval to 24,000 ms. X+b0c28–b0c2c enables and pets, +b0cc8 stops.
  X+b0e00–b0e9c writes EN, BITE and RST. BITE = `floor(ms × 32768 / 1000) − 1`.
  **I** 25 s gives 819,199 ticks on this path. **U** No bark setting found there.
* **M** B+f2d0–f318 makes a separate 300 s boot-services timer call, then looks up DX's GUID
  (B+18348 = DX+6078) and calls slot +16, the disable function (DX+60d0–60e8).
  A+57b74–57b90,+57c48 shows a Fastboot timer disable. **U** No direct APSS arm found in ABL's decoded
  volume by address-literal and MOV/MOVK search. Indirect calls, live variable, event execution and final EN are unresolved.
  **I** Expect EN off at handoff. The 150 s run argues against an unfed 25 s countdown, but cannot prove EN.
* **M** T+661c8–66230 looks up `dbg_cfg`. The property chain +1236d0,+123658,+12085c (index 10a),
  +11f7d8 → +15f128 gives a 28-byte record with first word 0x0c230000, APSS STS 0x17c1000c and
  halfword 33 at +12 hex. T+662ac–662e0 conditionally registers `NSWDogBite` (+124582) on that ID
  (SPI 1), callback +66164–6618c → +65f9c and +647a4. Further policy branches at +64a84–64b48,+652dc–65354.
* **M** Separate `SWDogBark` and secure timer programming at T+65d34–65dcc,+65e54–65f48.
  F+6c60,+7636/+764d,+8b94/+8b9c gives secure bark/bite parameters 6,000/22,000, also T+53348–5345c
  and +65da4–65dbc defaults. **I** Nominal 6/22 s at 32 ticks/ms (+65eac,+65ecc), separate from APSS.
  **S** K/arch/arm64/boot/dts/vendor/bindings/arm/msm/msm_watchdog.txt:4–11
  describes secure bite handling. V:290–310 calls SCM to disable a secure watchdog before local disable.
  **I** Linux programs the nonsecure timer, TZ participates in expiry. **U** Live secure timer state, EL1 access,
  interrupt routing and final TZ action. T+67868–67888 writes base +0, which does not demonstrate EN at +8.

## 2. Which reset can the PC use

**S** Samsung has separate PMIC boot selection and crash reporting. P:439–459 can even return success without a
store. D:117–142,187–190,337–351,445–451,497–509 and H:120–128,218–219 distinguish ordinary reboot,
normal boot reason 0x14, Download 0x15 and debug magic 0x776655ee. For `download`, R:533–593 first writes
generic IMEM 0x77665501. D:349–351 leaves it there and selects PON 0x15. D:766–805 maps restart reason
0x146bf65c and upload cause 0x146bf66c (Kona:1337–1352, both overlays:8405–8408).

1. **M · Samsung Download.** RR+1610–1634,+9098,+9118 registers A's +ef520 protocol. RR+1680–1690,
   +2b1c–2b90 reads PMIC spare index 3 and shifts right one. Clear uses zero and mask 0xfe (+2bf4–2c04,+2d34–2d4c).
   PM+18a0–1930,+2b4f0,+29c4–29fc,+cf2c–cfe8 indexes +26500, entry 3 = 0x88f.
   A+17450–17488 gets the reason then calls clear for revision ≥0x10002. A+17500–17524 table +b9828
   maps 0x15 to +17598 → +17538, returning 1 (+179fc). A+18890–18944,+18968–1898c passes that mode
   to +1c0c–1c38. Table +b1f4c maps 1 to +1c3c. Both branches reach +1ee4 via +1c4c or +2074–208c.
   The policy check precedes `fs%d:Odin` (+1ee4–1f58,+b2358). Earlier, +17598 passes 0x10000 to
   +16780–167d8, which calls PARAM read then write (+14c80,+14dcc–14ea8). **U** Clear, write and launch success per reset.
2. **M · Crash diversion.** X+5df8–5e80 tests and clears TCSR 0x1fd3000 mask 0x30. X+6184–61b8 tests that
   result or the IMEM magic (+8868–8884), with an additional status check before indirect dispatch.
   X+3d50–3d5c installs +4ac0 there. Its success path +4cfc–4d58 jumps to 0x8063e000 (X+30b510),
   which calls +30d3e0 at +30b5b4. X+880c–8864 has read/reset helpers for both IMEM words.
3. **M · Dump policy.** X+88ec–8948 decodes LOW/MID/HIGH. A+7b0fc–7b228,+7c9b0–7cc74 supplies Android
   levels 4f4c/494d/4948 and force 0/5 (H:143–149, D:834–847). X+30d430–30d4ec has an FMM-lock reset branch
   and compares LOW (0x574f4c44) and force 5. LOW without force ordinarily clears a local flag unless the special
   key/EDL checks pass (+30d568–30d594,+30d5e8). For ordinary causes with flag clear, +30d6c8–30d6f8
   takes the continue/reset path via +30d44c,+30b744, table +27d7c–27d94 and reset +20da4–20e0c.
   Other levels or force can reach RDX (+30d598–30d610,+30d6e4,+30ca80). User-forced 4d500002 can bypass the
   LOW exit (+30d544–30d564,+30d6c8, H:104–108). X+3bd41e–3bd4a6 distinguishes bark and both bite labels.
   X+30d894–30d990 offers SD, internal storage or USB. +30db24–30dbe4 handles reset keys,
   +31db38–31dd1c describes internal dump and reboot. **I** A key wait or firmware storage activity is possible.
   **U** Current debug/force, lock, sink, automatic exit and actual branch. **I** Count only verified Samsung Download for restore.

| Trigger | Destination assessment |
| --- | --- |
| Stock bark or panic | **S** IK:2892,5285–5288,5953,5965,5986,6825 and K/drivers/power/reset/Makefile:19 select Samsung debug and forced panic bite. D:834–899 sets magic even at LOW, where enable depends on force. D:690–753 tags panic (default c8000000) or bark (44500000), H:33–35,96–99. V:789–816,755–786 forces a one-tick bite on bark. Panic calls debug reset (D:287–323,346–348), R:152–160,493–531,593,627–642,711–725 requests warm reset with dump enabled and can force bite. **I** Dump diversion is plausible, including at LOW before firmware decides. |
| Mainline panic | **S** cfg:2412–2413 and L/kernel/panic.c:557–581,603–615 give timeout zero and a spin. A nonzero panic timeout requests emergency restart without the PID 1 PON transaction. **I** Without an armed timer expect keys. With a running timer and feeding stopped, expect the bite path. |
| Bare APSS bite | **S** Q:65–84 only notifies on bark and programs timeouts. H:99 defines bite cause 57500000. **U** Whether TZ writes that cause, reset completes or flags survive (§1). **I** With clear flags expect ordinary BOOT if firmware permits. With dump diversion, LOW can reset onward or RDX can wait. No demonstrated automatic 0x15. |
| Warm or ordinary reset | **S** L/drivers/firmware/psci/psci.c:309–330,672 uses RESET2 only for supported warm/soft, else SYSTEM_RESET. Return4 defaults to cold mode (L/kernel/reboot.c:30–35, L/include/linux/reboot.h:19, C/compose.c:258–272). **I** A warm reset alone selects no Samsung destination. Only the checked reason plus restart has supporting run evidence. |

**S** Stock R:44–48,82–86,163–201,720–725 requests full dump by default. Return4 has SCM built in
(cfg:861). SCM:36,127–131,489–507,542–558,2420–2433,2457,2488 requests no dump and asks TZ to disable SDI/watchdog
debug at probe, clearing dump mode on shutdown. SoC:670–675,2633–2635 and board +2ec8,+b60c identify the same
TCSR word. **U** Success on target. **I** A pre-SCM bite can see different firmware policy from a service hang.

## 3. Smallest opt-in image and its limits

**S** Q:221–235,270–302,339–347 maps registers and enables the clock at platform probe. It leaves EN=0 alone
and stops/restarts an inherited live timer before registration. Q:79–100 returns success without hardware readback.
Opening starts or pings it. W:61–73,91–115,248–277,878–910,1093–1106 can feed an inherited timer indefinitely
before first open with defaults. **I** The node fits as shipped for a late test. No driver-only change covers entry.

**I** For a separate 6.18 RAM image retain cfg:460,627–628,801,856–861,1064–1066,1220–1232,1344,2119,2413
(no suspend, modules or block, keep devtmpfs, PSCI, SCM, SPMI, PON, sysfs and panic timeout zero).
Resolve and check the following against L/drivers/watchdog/Kconfig:7–89,884–889. **DT delta is empty**,
including no second IRQ, `mode-download`, new clock, dump flag or timeout override. Use Q's 30 s default.

```text
CONFIG_WATCHDOG=y
CONFIG_QCOM_WDT=y
CONFIG_WATCHDOG_CORE=y
CONFIG_WATCHDOG_SYSFS=y
# CONFIG_WATCHDOG_NOWAYOUT is not set
# CONFIG_WATCHDOG_HANDLE_BOOT_ENABLED is not set
CONFIG_WATCHDOG_OPEN_TIMEOUT=30
# CONFIG_WATCHDOG_HRTIMER_PRETIMEOUT is not set
# CONFIG_WATCHDOG_PRETIMEOUT_GOV is not set
```

* **I** Disable automatic boot feeding. The open timeout cannot arm hardware or extend the unserviced budget.
  Qualify a y2q-only Q variant with EN/threshold readback, bounded STS samples and a refusal on unexpected
  inherited state before reprogramming. Omit its `.restart` callback. **S** Even after disarm, Q:117–158 and
  WC:319–326 otherwise register a ~128 ms bite fallback if higher-priority PSCI returns.
* **I** Start with late open only. Keep the independent PID 1 thread in C/init.c:160–180 and
  [return.h](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/return.h):83–120. Replace long sleeps with absolute 5 s checks, preserving the 140 s slot freeze and
  150 + 6 × slot deadline for slotted builds (return.h:15–30,85–98). Use a fixed 150 s for the comparison.
  Verify one exact OF device and dev_t before opening /dev/watchdog0 once. Check WDIOC_GETSUPPORT,
  WDIOC_GETTIMEOUT, WDIOC_GETPRETIMEOUT, EN and count advance/reset. Only this thread issues
  WDIOC_KEEPALIVE on fresh progress (W:772–842). With governors off, bark just logs (L/include/linux/watchdog.h:208–216).
  Block service on failed admission. A stuck worker should trigger the orderly return while the owner still runs.
  **I** One live feeder can miss a stalled peer CPU (compare V:667–684). Keep return independent of USB.
* **I** Stop feeding and verify WDIOC_SETOPTIONS(WDIOS_DISABLECARD) plus EN=0 **before** the single PON attempt.
  Close only after confirmed stop. **S** A plain close can ping (W:292–317,784–803,955–972). **I** Stop uncertainty
  requires keys with residual bite risk. Shutdown hangs remain uncovered. No reason pre-latch or panic writer.
  **S** `L/drivers/power/reset/{qcom-pon.c:15–47,y2q-pon-download.inc:13–47,reboot-mode.c:51–62}` and
  Y/usb-mux/return.h:99–111 bind init TGID, exact primary, once-only check, stale refusal, bit 0 preservation,
  readback of `(old & 1) | 0x2a` then RESTART2. **I** Lost write, failed verification or returned reset ends the attempt. Never replay.
* **I** Only after proving re-entry, add one early arm after Y/mainline-handoff/entry.S:66–85 validates composition,
  before copy/branch (:85–111). Use Q:74–84 sequencing and the same ticks. At probe adopt only the matching
  timer, set WDOG_HW_RUNNING and transfer to the sole opener without a stop/start gap. First measure entry-to-open
  and require margin below bark. Inaccessible MMIO, probe delay or hangs before the arm can still defeat recovery.

## 4. Prevent repetition and test in order

**I** BOOT stays installed until PC restore. Put the decision before the experiment and any early arm. A normal
re-entry must reach a minimal unarmed return path independent of the failed workload. Record a build/run-bound
`STARTED` before risk. On re-entry route that state straight to the unarmed PID 1 Download path, skipping service.
Commit `RETURN_ATTEMPTED` before PON on either path. Require verified retention and ordered publication for both transitions.
No rearm or second request after that. Require positive first-entry evidence. Missing, torn, stale or ambiguous
state must never start the experiment or authorize a retry. An identical early kernel hang needs an independent
rescue boot path, since the existing store needs working Linux, SPMI and PID 1 (C/init.c:160–175, §3).

**U** No proven retained slot or fresh discriminator. **M** Run 2:34–36 lost the record. RR+2bf4 can clear spare 3.
**S** P:70–81,301,335–342 distinguishes PMIC_WD from PS_HOLD. **I** Neither identifies an APSS bite uniquely.
**S** C/compose.c:258–272 replaces bootargs. **I** Sample any proposed firmware hint before that replacement.
**I** Compare PON/WARM/POFF/OFF/S3 and STS across known entries before trusting any. A future authenticated
one-use host permit could gate workload start, but cannot cover a silent early boot or establish PON replay safety.
Avoid new persistent writes, reused recorder slots and any UFS/DMA trial ([reuse audit](S20PLUS_G986N_S22PLUS_REUSE_H0_2026-12-23.md):271–275).

**I** First model both boots in QEMU using a clocked APSS register fixture and the existing PON fault cases
(C/../model-pon.c:97–114, Y/usb-mux/verify_return.py:17–25,82–91). Check IRQ/no IRQ, inherited on/off,
delayed probe, hung owner versus worker, lost feed, stop failure, PSCI return, reset at every state boundary,
marker loss and third boot. Assert one owner, no repeat workload or uncertain writes. **U** Models cannot prove
TZ routing, real clock, retention, dump writes or the PC endpoint.

**I** First attended comparison after independent review and applicable approval only
([lean contract](../operations/S20PLUS_LEAN_CONTRACT.md):13–18,32–45,49–60,66–91). Keep keys ready.
First keep Q disabled. Sample EN/STS/BARK/BITE after loader checks and again at Linux probe time with a
read-only observer, then timed Download. Require build-bound telemetry. Next, with inherited off and the
one-use guard proved, open at 90 s, feed for 60 s, verify disarm and request Download at 150 s.
Record separately the telemetry, fresh stable same-connector Download before keys,
one original Magisk restore and fresh rooted health. Missing telemetry leaves timer operation unknown.
Defer even a controlled feed lapse until dump/storage risks and re-entry are resolved and separately reviewed.
No deliberate panic or dump. On failure preserve the owner and use attended recovery.
