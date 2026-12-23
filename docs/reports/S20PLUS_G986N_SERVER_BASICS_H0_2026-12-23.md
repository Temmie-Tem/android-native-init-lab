# Galaxy S20+ server safety and RAM · 23 December 2026

**I — Keep y2q on short, attended RAM boots.** The battery temperature must be fresh even after the host disconnects. The gauge can repeat a value written by Android. The boot firmware can enable charging and its watchdog again. Charging safety on both PC USB and PD remains unproved (temperature and handoff evidence below).

**I — Keep all reservations for now.** The best later target is the **1,024 MiB dynamic camera heap**. With a hypothetical full 12 GiB in Linux banks, the static model leaves **10.52 GiB**, or **11.52 GiB** without that heap, before extra firmware holes and Linux overhead (RAM ledger below).

**U — Actual handoff MHz, RAM banks, MemTotal, charge current, MAX watchdog timeout and final float voltage are unmeasured.** I — A first-return timer is useful for recovery but cannot monitor a cell or guarantee a reset from a hang ([run 2](S20PLUS_LEAN_RUNS_2026-12-23.md), lines 15–35).

## Evidence key

M = measured file bytes, decoded tables, arithmetic or cited observations. S = source-derived behavior. I = inference or proposed work. U = unknown or negative lookup. Tags apply to the whole row or paragraph until changed. Register numbers, bit-field codes, addresses and binary offsets are hexadecimal unless stated. Counts, sizes and SI quantities are decimal. No device, USB, VM, kernel build or S22+ measurement used.

M — SM-G986N / y2q / G986NKSS8IYC2 KTC. Private reproductions in `workspace/private/scratch/server-basics-iyc2-23/`. K = Samsung SM-G986N_KOR_13 Kernel.tar.gz (SHA-256 prefix `4ed0aa2f390d`), B = K/drivers/battery_v2. G, C, P, X = B/{max77705_fuelgauge,max77705_charger,pca9468_charger,sec_battery}.c respectively. CH, PH = B/include/charger/{max77705_charger,pca9468_charger}.h. H = K/include/linux/mfd/max77705-private.h. U — Exact equivalence of published source and binary. M — IK = stock boot.img IKCONFIG at `0x198c680`, inflated as `ik`.

M — L = return4-20261223/candidate/linux-6.18, LC = candidate/kernel-build/.config, Y = candidate/compose.c. D = `board.dts` from candidate/board.dtb (`5237751d0b42`, identical to handoff/bound-board.dtb). DTS line numbers use `dtc -I dtb -O dts` without sorting.

M — BOOT, RECOVERY and DTBO matched the decompressed AP members byte for byte by SHA-256. Stock boot.img DTBs at `0x3240000, 0x32c1088, 0x334210c` match recovery.img at `0x3d5f000, 0x3de0088, 0x3e6110c`. The fourth blob is RTIC metadata (boot.img `0x33c1c46`). O = `o0.dts`, AP dtbo.img entry 0 at `0x80` (r13), entry 1 at `0x7e442` (r14), version stub at `0xfc8a8` (O and o1.dts:3–7). S0 = `s00.dts`, first base + r13 via fdtoverlay. All six combinations agree on the ledger.

M — **Input conflict.** Supplied 0/1.dtbo.dts:8380 say 70 MiB for CDSP secure. AP o0/o1.dts:8380 say **6 MiB**. Charger thermal thresholds and capacity flags also differ (supplied :11295–11300,11450 versus O:11296–11301,11453). Use AP bytes here. U — Origin of the supplied variant and live overlay selection.

M — BL offsets below are within decompressed EFI modules. XBL xbl.elf gzip at `0xc6488` → ClockDxe `+280234`, Ccic `+534104`, Muic `+53d15c`, Chg `+5461b4`. ABL abl.elf LZMA at `0x3078` → LinuxLoader (LL) `+2560e8`. F = XBL uefiplat.cfg at `0xc454c`. U — Executed branches, bus success and final register contents cannot be recovered from these files.

## Minimum monitoring path

| Evidence | What to observe and what can go wrong |
|---|---|
| M · D:4435–4454,5835–6589 · S0:10001–10021 | TSENS0 TM/SROT `c263000/c222000`, 16 sensors, SPIs 506/508. TSENS1 `c265000/c223000`, 9 sensors, SPIs 507/509. CPU0–3 use controller 0 IDs 1–4, clusters 0/1 IDs 5/6, CPU4–7 top 7–10 and bottom 11–14. Controller 1 covers AOSS, WLAN, video, memory, Q6 HVX, camera, compute, NPU and GPU bottom (IDs 0–8). Controller 0 also has AOSS 0 and GPU top 15. |
| M · D:5835–6589 | CPU zones have two passive trips at 90/95 °C (2 °C hysteresis, 250 ms passive polling, CPU cooling maps) and critical 110 (1). Clusters hot 90 and critical 110 (2). GPU top/bottom passive 85, hot 90, critical 110 (1). Remaining TSENS zones hot 90 (2). |
| M · S0:2309–2350,3030–3605,3662–4098 · IK:3095,3111–3116 | Stock user zones have passive 125/115 (1). CPU step zones request isolation at 110 (10), with an earlier 75 (5) map to cpu7-notify for IDs 7–14. These are different policies. I — Retain the earlier warning in planning. Do not treat 110 as a service target. |
| S · K/drivers/thermal/{tsens.h:24,tsens2xxx.c:38–82,155–185,230,297–330} · L/drivers/thermal/qcom/{tsens-v2.c:44–45,127–138,tsens.c:345–348,751–779,1162} | Matching mainline fallback `qcom,tsens-v2`. TM+`a0+4×ID`, valid bit 21, signed bits 11:0 ×100 m°C. Samsung checks first round at TM+e4 bit 3 and has an SCM reinit workaround. Mainline polls valid up to 20 ms. |
| I · same sources · LC:1279,2033 · L/drivers/thermal/qcom/{Kconfig:2–9,tsens.c:689–738,1064–1065,1374} | First sample all 12 CPU and two cluster words in a bounded kernel reader, check ready, validity, faults, range and age, report the maximum locally. Refuse missing sensors. THERMAL and NVMEM are off. The full THERMAL_OF/QCOM_TSENS path depends on NVMEM_QCOM_QFPROM here and programs interrupts/trips. Do not access fuses. Keep that separate from passive sampling. |
| M/S · S0:31405–31459 · K/drivers/mfd/max77705.c:44–48,61–65,1095–1113,1131–1137 · D:12,1413–1429 · LC:1018,1039,1329 | SE0 `980000`, 7-bit MAX top `66`, CC/MUIC `25`, gauge `36`, charger `69`, PCA9468 `57`. Board has GENI and i2c-dev without MAX MFD. Check top ID/rev-low-three at 00/01 against 05/3, 05/4, 15/2. U — Actual pass and readable adapter. |
| S · H:102–108 · G:180–201,474–493,616–649,665–696,2040–2082,2155 · O:11453–11463 | At 36 read separate little-endian words. VCELL 09 ×78.125 µV, CURRENT 0a and average 0b signed ×312.5 µA (5 mΩ equivalent), RepSOC 06 ÷256 %. Android smooths SOC and can replace a negative average with 1 below 3500 mV while charging. Keep raw values. Positive is consistent with charging (X:3665–3672). I — Validate polarity under known load and against an independent meter. |
| M/S · O:11227–11249,11254,11438–11442 · B/include/sec_charging_common.h:734–752 · S0:849–854,6556–6601,37732 · IK:5443,5816 | Battery and WPC both select **PM8150L SID 4 ADC5** at 3100, channel 52 named wpc_thm. Charger 4f, USB 4d, ratiometric 1:1, 200 µs settling. D:4483–4596 has PM8150 SID 0/1 only. U — How closely this shared thermistor tracks cell hot spots. |
| S · K/drivers/iio/adc/{qcom-spmi-adc5.c:904–918,936–942,1137,qcom-vadc-common.c:908–923} · B/sec_adc.c:63–83,179–212,279–288,338–366 · O:11240–11241 | Samsung uses processed µV = code ×1,875,000 / 0x70e4, drops min/max of five, interpolates 23 ADC/deci-°C pairs. Anchors 460726 → 50 °C, 899552 → 25, 1426520 → 0. Reject errors and out-of-table data instead of caching or clamping. |
| S · X:3922–3937,3982–3999,4160–4186 · G:348–391,2353–2379 | Stock adjusts temperature, can substitute a USB-based estimate on WPC failure and writes TEMP 08 in the gauge (integer °C high byte, approximate 1/256 °C fraction low). A failed presence check can also yield 20 °C. I — Treat 08 as diagnostic only. Re-reading it gives no independent freshness proof. |
| S/I · L/arch/arm64/boot/dts/qcom/pm8150l.dtsi:43–44,64–77,113–114 · L/drivers/iio/adc/{qcom-spmi-adc5.c:236–270,447–471,548–557,765,808,qcom-vadc-common.c:66–85,570–584} · LC:1064–1066,1344,1956 | ADC5 controller matches. A future ADC path needs PM8150L identification (SID4/5), the SID4 ADC channels, IIO/QCOM_SPMI_ADC5 and a board-specific µV path using Samsung tables. Upstream maps 937 mV to 25 °C, Samsung to about 23.3 °C. **Fresh conversions write ADC selection/trigger registers.** U — No proven strictly register-read-only fresh battery thermometer. Exclude ADC triggering from literal reads-only work. |

### Decoding power without taking control

**I — Use one exclusive, time-bounded reader on the verified SE0 path** (D:12,1413–1429, H:40–41,70–87,158–169). Addressed reads only, no scans, IRQ latches, mailbox commands, unlocks, watchdog kicks or setpoints. Timestamp raw words and transport errors. Bracket gauge samples with mode, source and status. At 25 read BC 08, CC 0a/0b, PD 0c/0d. Leave 02–05 untouched. Require a stable unambiguous sink. U — These bytes alone do not identify a negotiated PPS contract. I — Stop on conflict or stale data. U — PCA reads may themselves service its watchdog (P:274–280,3819–3823). I — Avoid polling a possibly active converter. An unverified direct path rules out a long run.

| Evidence | Register meaning and driver comparison |
|---|---|
| S · H:70–87 · CH:91–109,125–166,263–290 · C:178–224,1081–1110 | At 69 sample b2[6:5] CHGIN/WCIN OK, b3[6:5,4:3] input details, b4[3:0] phase, b7 mode/WDT, be[1] gauge-source selection, c0 enable/limit and c3[6:5] WCIN/CHGIN selection. b4 codes 0–2 charging, 3–4 full, 5–7 not charging, 8/a/b discharging in Samsung, **b also WDT expiry**. Others unknown. I — Cross-check actual signed current. |
| S · CH:171–185,195,221–222,276–277 · C:268–312,454–499 | b9[5:0] programmed charge current max(100,50×code) mA. c0[6:0] wired limit max(100,25×(code+1)) mA. bb[5:0] CV codes 0–4 give 4000+50×code mV, 05–22 hex give 4200+10×(code−4), 23/38/39 hex mean 4500/3800/3900. U — Unlisted codes. |
| S · L/drivers/{mfd/max77705.c:19–21,103–112,power/supply/max77705_charger.c:76–88,168–205,344–353,470–555,620–649} · L/include/linux/{power/max77705_charger.h:172–173,power_supply.h:36–47} | MAX family match only. MFD requires PASS3 and writes MAINCTRL1. Charger probe unlocks, configures limits, clears WDT and enables charge. Its enable field is **c0[7]**, separate from b7 mode. Disabled STATUS can falsely report charging (CHARGE_TYPE_NONE and STATUS_CHARGING both equal 1). CV readback mishandles Samsung special codes (23 → 4510 mV). |
| S/U · L/drivers/power/supply/{Kconfig:617–621,max17042_battery.c:297–302,402–415,925–926,1076–1077,1220–1264} · L/include/linux/power/max17042_battery.h:15 | No exact MAX77705 gauge, PCA9468 or S2MPB02 driver found in the supplied 6.18 MFD/power/regulator trees. MAX17042 shares voltage math. Default 10,000 µΩ would halve current if enabled. 5,000 matches the arithmetic only. I — Avoid generic gauge probe. |
| M/S · S0:31422–31436 · PH:19–22,62–70,110–122,152–157,183–186 · P:662,729–777,3840–3849 | PCA9468 ID 00 expected 18, IRQ GPIO134, enable GPIO173. 05 bits 4/3/2 active/shutdown/standby, bits 1/0 charge/watchdog timers. 20[6:0] charge and 21[5:0] input use 100 mA steps (stock adds input headroom), 22[5] forced standby, 27 float 3725+5×code mV. DT requests 2.55 A input, 6 A charge, 0.5 A top-off, sense code 0 (5 mΩ). U — Applied values and GPIO state. |
| S · PH:78–108,170–171,259–272 · P:618–725,3935–3938,4552–4558 | Packed 10-bit ADC fields 08–10 hex, in order IIN 4.89 mA/count plus (uncorrected mA−900) × signed 31[7:4] / 100, IOUT 9.78 mA, VIN 16 mV, VOUT and VBAT 5 mV, die (935−raw)×0.435 °C before bounds, NTC 2.346 mV. CURRENT_NOW returns a setting. None establishes cell current or temperature independently. |
| S · P:4537–4544, B/sec_direct_charger.c:381–384, X:4037–4046, B/sec_adc.c:542–591, O:11237,11248–11249 | For APDO the direct charger TEMP property supplies NTC µV to a separate lookup table. That table estimates direct charger temperature. |
| M/S · O:10405–10592,11126–11142 · K/drivers/{mfd/s2mpb02-core.c:39–44,regulator/s2mpb02-regulator.c:275–350} · K/include/linux/mfd/samsung/s2mpb02-regulator.h:107–117 | S2MPB02 at 59 on GPIO I²C 98/99 is a regulator/LED MFD. Selector base + step in mV is 600 + 12.5×n (LDO1–5), 600 + 25×n (6–18), 400 + 6.25×n (bucks), 2600 + 12.5×n (buck-boost). Wireless MFC is separately at 3b on GPIO71/72. I — Leave both alone. |

## If Linux never manages charging

**S — Android shutdown requests.** C:3167–3186 writes b7=04 (buck only, WDT off), c0=0f (400 mA field, bit 7 clear), c1=10, c3=60. B/sec_direct_charger.c:793–807 requests direct off and a remembered fixed PDO. P:947–978,5077–5087 requests standby and attempts a revision-dependent soft reset (P:782–894). U — Completion, reset defaults and subsequent Download state.

**M — There is another writer before Linux.** LL+1a7c calls +12ec0, which calls CHG slot +88 decimal (+12f28). Chg+15f4–1634, d0d8–d130, 14bc–14c4, 24f8–2514, 2b18–2c50, 2074–20a4 and d190–d1e8 connect this to cable, WPC temperature and charger init (Chg+2858,9f2b,9f97). The lower-temperature branch can call +2cf0. Above 85 °C it requests buck without charging (+2b7c–2bb4, string +a060). I — This boot check cannot protect a running server.

**M/S — Chg+2d14–2df4** clears b8 bit 7, can write bb=13 hex (**4350 mV** by C:296–309), writes b7=04, requests WDT enable (+3280–3328), then buck and charge (+2e04–2e4c,3930–3a40) and cable policy. Reconfiguration can write b7=04 again (+1404–140c,2244–2274,324c–327c, LL+133d0,1846c). LL has charging-loop kicks (+135b0,19908,19a08). U — Which write survives, including any controller reset. I — An inherited 4350 mV would exceed the 1000-cycle Android target by 80 mV.

| Supply | Conditional forecast, with no Linux policy |
|---|---|
| PC USB | M — Muic+2424–2464,251c–2538,5588,59f0 maps VBUS plus BC low bits 1/2 to types 1/2 on the ordinary branch. Chg+26fc–2854,2f88–2fa8,3158–3248,3850–38ec,a228 selects nominal 500/500 or 1500/1500 mA input/charge and can enable buck and charge. One low-voltage branch substitutes 450 mA at ≤3099 mV (+3004–3038). I — SDP/CDP may charge autonomously while enabled or the cell may supply the load. Enumeration alone gives no current guarantee. |
| PD supply | M — Ccic+5477–5555 exposes PDO, Rp and sink information. Chg+2bc0–2c80 caps the returned current at 1800 mA. The >500 mA branch can select type 13 decimal (+27a0–27b4,9c20), using that input and up to 2100 mA requested charge (+3194–31a8,3238–3248,a288). I — Expect a possible MAX path even on PD. U — Actual negotiation, voltage, PPS persistence, fallback and direct converter state. No PCA9468 name found in the XBL firmware volume. |
| Either | S — Stock init disables fast-charge timer, automatic restart threshold (b8[5:4]=3) and prequalification, enables OCP recycle and normally b7[4] WDT. Health checks kick bd[1:0]=1 (C:215–251,325–326,1007–1021,1081–1103, CH:171–186,249–251). I — An inherited enabled charger can run its internal phases without Linux. Stock can respond to b4=08/0b while charging without UNO by cycling the mode and restoring CV (C:376–389). U — WDT period, exact expiry action, automatic recharge after reset, termination, thermal fallback and net current. No timeout or guaranteed safe-off found in these MAX sources. |

**S — Direct charging is a second state machine.** O:11202–11211, B/sec_direct_charger.c:154–235 require APDO, acceptable status, SOC below 95%, temperature strictly inside 18–42 °C and other gates. Direct mode turns off the switching buck. K/drivers/ccic/max77705_pd.c:162–193,249–269,355–357 programs PPS through the controller (20 mV/50 mA units).

**S — PCA watchdog.** PH:155–157,202–210,285–289 and P:229–280,483–504,1038–1039,3442–3444,3815–3831 select 28[7] enable, [6:5] 1/2/4/8 s, normally 8 s at start and disabled on stop. The 7.5 s Samsung callback reads VIN/IIN for WDT. An optional path selects 4 s and requests APDO (P:266–282,4418–4425). The explicit PPS resend there is in the other build branch. U — Effect of a missed service, of unrelated reads, and PD-controller autonomous maintenance. Do not assume unplug-equivalent shutdown.

**M/S — Android age policy** (O:11332–11345,11402,11480–11481, IK:5893, B/include/sec_charging_common.h:606–610,685,886–892, X:2537–2585,2685–2702,2878–2962,3664–3674, B/sec_battery_sysfs.c:2624–2635). Highest eligible cycle step, skipped below 5 °C. The age setter lowers a higher reported CV outside swelling mode. Full checks require 0 < current < 655 mA and positive average below 655/218 mA in stages 1/2. Under normal full/idle conditions Android can restart at or below the selected VCELL threshold. This code disappears on mainline.

| Minimum cycles | 0 | 300 | 400 | 700 | 1000 |
|---|---:|---:|---:|---:|---:|
| Float mV | 4380 | 4360 | 4340 | 4320 | 4270 |
| Recharge mV | 4310 | 4290 | 4270 | 4250 | 4200 |
| Full gate mV / % | 4330 / 93 | 4310 / 92 | 4290 / 91 | 4270 / 90 | 4220 / 89 |

**M/S — Separate limits.** Wired normal high/recover 50/48 °C, low/recover 0/2, USB high limit/recover 70/68. Swelling high block/recovery 42/40, dropped CV 4150 mV (O:11271–11276,11353–11354,11374, IK:5822,5906, X:3039–3050,3190–3205). U — Cycle count, active step, thermal overrides and actual CV. I — Compare bb and temperature against stock before longer service. Never restore a nominal setpoint from the table.

**S — For simple wired operation, 5 ↔ 4 differs by one bit.** b7[0] distinguishes buck+charge and buck-only there. Modes 6/7, boost, UNO and OTG break a universal interpretation. c0[7] and bd protection are separate (CH:125–170,277, C:81–103,1109–1110,1558–1610,1716–1755). Other writers include charger mode transitions, reset/reinit, removal and shutdown (C:107–115,382–388,1289–1294,1624–1718,3078,3177), MAX MFD firmware update (K/drivers/mfd/max77705.c:695,782–816,954–962) and Chg above. Stock tracks cached mode under a mutex (C:987–988,1579–1583). I — An external bit change can be overwritten.

**I — No safe global toggle demonstrated.** Exclude other writers, unresolved AUTOIBUS (C:668–685), wireless, reverse and direct charging. Mode alone cannot prove stopped current, isolation or persistence. U — Whether any firmware keeps writing after exit.

## CPU handoff and idle

**U — No fixed entry frequency found for any CPU.** M — ClockDxe+af04–af74,c04c–c0d8 contains an indexed EPSS writer, with a Silver level save/low/restore path at +b26c–b318. XBL+69229 is a Core 0 MHz format string. Neither records the last vote. IK:585,606 selects a performance default after stock cpufreq registration. LC:498 has CPU_FREQ off. Secondary CPU start state is also unknown.

**M — Topology and bounds.** S0:52–270,2296–2307 and D:95–305,401–747,5812–5823 agree on domains 0/1/2 for CPUs 0–3/4–6/7 at `18591000/18592000/18593000`. D lists 17/18/20 OPPs spanning 300–1804.8 / 710.4–2419.2 / 844.8–2841.6 MHz. These are table candidates. U — Enabled rows and simultaneous-core limits.

**S/I — Capture before any CPUFreq writer**, then again after SMP and under light load. L/drivers/cpufreq/qcom-cpufreq-hw.c (Q):22–28,119–142,158–175,239–297,411–423,543–549,646–653. For each domain read enable +00 bit 0, per-core +b0 bit 0, request index +320 (also +4 per core if enabled), LUT +100 and voltage +200 with stride 4, max 40 rows. Reject invalid/duplicate-end or boost-only selections. LUT[31:30] nonzero → [7:0] × XO, zero → alternate/2. Compare +20[7:0] × XO as throttle feedback, not a cycle measurement.

**S — Clock source.** D:73–79,5651–5658 and L/arch/arm64/boot/dts/qcom/sm8250.dtsi:6253–6263 use RPMH_CXO_CLK and GPLL0. L/drivers/clk/qcom/clk-rpmh.c:243–245,347–348,574–576,1010 divides the 38.4 MHz board source by two. Use 19.2 MHz nominal and verify both clocks. Stock skips the enable test (S0:2296–2307, K/drivers/cpufreq/qcom-cpufreq-hw.c:647–651). Preserve Q's refusal.

**I — Later scaling.** Keep PM_OPP, GCC, RPMh and interconnect providers (LC:1679,1769,1949,2045,2073). Enable CPU_FREQ, ARM_QCOM_CPUFREQ_HW, schedutil and thermal cooling only after working local stops. Verify OPP/LUT intersection, interconnect votes, three policies, thermal maps and DCVSH throttling before sustained load. No boost or manual clock/rail override (Q:92–130,218–297,335–370,540–596,658–699, L/drivers/thermal/Kconfig:177–193).

**M/S — Idle.** Y:272 forces cpuidle.off=1 despite PSCI idle support (LC:479–491). Default ARM64 idle can still WFI (L/drivers/cpuidle/cpuidle.c:43–46,815–821, L/arch/arm64/kernel/idle.c:23–44). D:355–392 has silver/gold rail collapse `40000004` with local timer stop and cluster `4100c244`. RSC shares that cluster domain (D:770–835,5638–5649).

**I — Separate idle trial.** Verify PSCI OSI versus platform coordination, timer broadcast, per-state residency and wake latency, USB/SE0 continuity and local return before deeper collapse (L/drivers/cpuidle/{cpuidle-psci-domain.c:131–173,cpuidle-psci.c:85–91,219,314–332}). U — Actual online mask, residency, idle current and wake reliability.

## RAM ledger

**M — Bank totals in files.** All six stock /memory reg tuples are base 0, size 0 (s00, s01, s10, s11, s20 and s21.dts:12–15). D:759–762 gives base 80000000, size 0. Both sum to **zero described bytes**, with empty FDT header reservation lists (header offset 0x10 points to a terminating zero pair). The reported “about 11 GB” ([reuse](S20PLUS_G986N_S22PLUS_REUSE_H0_2026-12-23.md):32) is not a bank dump.

**M/S — Late edits matter.** LL+28258–283b4 handles /memory and RAM partitions. LL+295b8 calls +27118–272c8, which passes `b0400000` through a secure-call sequence and can add `uh_heap_region` with returned reg values. Y:56–94,97–178,195–255,289–299 copies banks, unions fixed ranges preserving no-map restrictions and carries dynamic requests and header reservations. U — Final banks, UH extent, modem carveouts outside DT, additional holes and allocation success.

**M — Fixed ledger**, every reg in S0:36912–37149 and D:856–985, names from S0:39395–39418 and D:6736–6754. Entries are hex base / MiB unless marked KiB. Use reg, not the stale unit address. All board entries are no-map. Stock entries marked * are mapped reservations, all others no-map. Dash = absent.

| Region | IYC2 stock | Board |
|---|---:|---:|
| hyp | 80000000 / 6 | 80000000 / 6 |
| xbl_aop | 80603000 / 2420 KiB | 80700000 / 1408 KiB |
| command DB | 80860000 / 128 KiB | 80860000 / 128 KiB |
| SMEM | 80900000 / 2 | 80900000 / 2 |
| removed | 80b00000 / 99 | 80b00000 / 83 |
| PIL SLPI | 89200000 / 21 | 88c00000 / 21 |
| PIL ADSP | 8a700000 / 44 | 8a100000 / 29 |
| PIL SPSS | 8d300000 / 1 | 8be00000 / 1 |
| PIL NPU | 8d400000 / 5 | 86900000 / 5 |
| PIL video | 8d900000 / 5 | 86e00000 / 5 |
| PIL CVP | 8de00000 / 5 | 87300000 / 5 |
| PIL CDSP | 8e300000 / 26 | 87800000 / 20 |
| PIL camera | 8fd00000 / 5 | 86200000 / 5 |
| PIL WLAN | 90200000 / 1 | 86700000 / 1 |
| PIL IPA firmware | 90300000 / 64 KiB | 86800000 / 64 KiB |
| PIL IPA GSI | 90310000 / 40 KiB | 86810000 / 40 KiB |
| PIL GPU | 9031a000 / 8 KiB | 8681a000 / 8 KiB |
| CDSP secure heap | 90400000 / 6 | 8bf00000 / 70 |
| continuous splash | 9c000000 / 35* | 9c000000 / 35 |
| display dump inside splash | 9c000000 / 18* | — |
| DFPS | 9e300000 / 1* | — |
| sec_debug | 9f000000 / 8 | — |
| ss_plog | 9f800000 / 2 | — |
| ramoops | 9fa00000 / 1* | 9fa00000 / 1 |
| HDM | 9fb00000 / 4 KiB | — |
| KASLR storage | a0001000 / 4 KiB | — |
| TIMA | b0100000 / 1 | — |
| RKP | b0200000 / 2* | — |
| sec_debug_rdx_bootdev | 100000000 / 173* | — |

**M — 29 stock fixed entries sum to 469.605469 MiB.** Subtract the nested dump once → **451.605469**. Board 20 → **290.609375**. Static cross-tree union **488.496094** (125,055 4 KiB pages), including 312.496094 no-map. Board adds only [86e00000,89200000) and [9031c000,90400000), **36.890625 MiB**. Same sources as ledger, checked by endpoint union and page sets.

**M/S — Loader addition.** Y:289–292 also unions XBL SEC LOG [9f300000,a0200000) as no-map (F:23, candidate/handoff/layout.h:15–16, mainline/s20plus_y2q_h0/mainline-handoff/{build.py:44–61,103–127,entry.S:80–83}). Of 15 MiB, only [9fb01000,a0001000) and [a0002000,a0200000) are new. **Composed fixed total 495.488281 MiB**, 126,845 pages including 319.488281 MiB no-map.

**M — Cross-check.** return4/reference/positive-out.dtb (`positive-out.dts`:763–766,860–1145) matches those pages and no-map flags exactly. Its 272 MiB bank at 9f000000 is a fixture. I — Do not size the phone from it.

**M — Dynamic ledger**, all 13 stock requests, none in D. S0:36918–36925,37105–37228 and Y:195–255. All except camera request space below 4 GiB. Alignment 4 MiB except camera 32 MiB and mem_dump unspecified.

| Stock nodes (omit _region suffix) | MiB in order | Flags |
|---|---|---|
| camera_mem | 1024 | [180000000,200000000), ion,recyclable, rbin_size 800 |
| adsp, sdsp, cdsp | 12, 8, 4 | reusable shared-dma-pool |
| mem_dump, sp, user_contig | 40, 16, 16 | reusable shared-dma-pool |
| qseecom, qseecom_ta, secure_display | 28, 48, 216 | reusable shared-dma-pool |
| cnss_wlan, linux,cma | 28, 32 | reusable shared-dma-pool, latter default |
| mailbox | 0.125 | no-map shared-dma-pool, voice MHI (S0:35442–35445) |

**M — Total requested 1472.125 MiB**, including 448 reusable. Fixed union + all requests, before releases, is 1923.730469 stock or 1967.613281 composed. U — No live allocation log in these inputs.

### What comes back to Linux

- S — Stock CMA can return all 448 MiB to movable use on successful activation, still callable by clients (IK:875–878,1553, K/kernel/dma/contiguous.c:259–281, K/mm/cma.c:121–191). The 18 MiB display dump is skipped for duplicate accounting (K/drivers/of/of_reserved_mem.c:71–95).
- S — Camera is different. S0:12686–12697 binds ION RBIN. IK:4966–4968, K/drivers/of/of_reserved_mem.c:128–136,304–307 and K/drivers/staging/android/ion/ion_heap.c:316–340 select 800 MiB recyclable at memblock size ≤8 GiB. Above that, stock uses a 1024 MiB carveout. Recycling is distinct from unrestricted free pages.
- S — Stock can free 173 MiB RDX when debug is off, despite the no-ship property. Debug-on can retain data or free a tail (IK:5988, K/drivers/samsung/debug/{sec_debug_user_reset.c:357–460,477–546,sec_debug.c:834–847,889–900}, boot.img+2187392). U — Actual debug state and retained bytes.
- S — On final unmap the Samsung display path can free all 35 MiB splash, or 17 MiB with debug on and the 18 MiB bootloader dump retained. PLL code can release the 1 MiB DFPS buffer (IK:3654, K/techpack/display/{config/konadisp.conf:1–10,msm/sde/sde_kms.c:844–894,969–985,3551–3628,pll/pll_util.c:326–350}, boot.img+23ee18f, S0:29310–29317). U — Which branches ran. I — With all three non-debug releases and CMA success, stock's modeled exclusion falls to 1266.730469 MiB on the >8 GiB path.
- S — Mainline LC:752,889,2278 has CMA off and DMA_DECLARE_COHERENT on. L/kernel/dma/{Makefile:6–7,coherent.c:370–375,410} rejects reusable shared pools with EINVAL. L/drivers/of/of_reserved_mem.c:121–127,475–511,586–595 frees failed matches except ENOENT. The camera has no compatible handler and stays reserved if allocated. The no-map mailbox stays. Y:122–178,195–255 carries no stock RDX or display release mechanism.
- I — Therefore subtract the **intersection** of banks with the fixed union, then successful, still-held dynamic allocations. With every listed span covered, 495.488281 + 1024 + 0.125 = 1519.613281 MiB held. Hypothetical 12288 − 1519.613281 = **10768.387 MiB** (11792.387 without camera_mem) before UH, other exclusions, kernel, page metadata and runtime costs. Never subtract a hole absent from the bank sum twice. U — Exact managed and available pages.

### Reclaim order for a headless server

| Rank | Inferred incremental gain over composed mainline | Evidence needed before release |
|---|---|---|
| 1 | Up to 1024 MiB camera_mem | S0:36918–36925,12686–12697. Prove allocation, no firmware/DMA ownership and no ION or camera consumer. Remove only that dynamic request in a later isolated comparison. |
| 2 | Up to 173 MiB RDX | Stock debug release above. Preserve until exact debug/upload and recovery use is excluded. Never release the log window with it. |
| 3 | Up to 36 MiB splash + DFPS combined | F:21 and SDE/PLL above. Require panel dark, scanout and DMA stopped, no upload framebuffer dependency. Both maps cover splash. |
| 4 | 36.890625 MiB board-only excess, then individually proved PIL spans | Ledger above. Reconcile board aliases with firmware first. Removing stock ADSP (44), camera (5) or video (5) alone frees **zero** under the board coverage. M — No separate fixed MPSS payload in S0:36912–37229. U — Modem savings. |
| Hold | No extra 448 MiB for deleting reusable pools in this configuration | Mainline failure path above. Do not count nominal secure-display, audio or WLAN pools again. Preserve voice mailbox, secure carveouts, log and recovery areas. |

**M — Boot and hypervisor conflicts.** hyp.mbn PT_LOAD at 80000000, xbl.elf at 80613000/8063e000/8074e000 and 9fc00000, aop.mbn at 80800000/80810000/80818000 and abl.elf at 9fa00000 (ELF program headers). F:4–6,12–33 marks the initial 6 MiB unusable, MPSS EFS at 80600000, command DB, SMEM, TZApps [82400000,86e00000), PIL [89200000,96400000), display, dump/log, boot volumes, runtime data and kernel placement. I — Keep these boundaries, including board “camera” inside TZApps. Boot placement alone does not prove lifetime. Keep UH, RKP, TIMA, HDM, KASLR and CDSP secure intact.

**U — Missing evidence.** No handset post-ABL FDT, live bank sum, stock release log, EPSS snapshot or charger trace identified in the research inputs. No MAX watchdog period found in CH:125–151,249–251 or C:215–251. No external datasheets consulted. M — The supplied return4 directory has candidate/linux-6.18 and model-src (Makefile:2–4). Driver conclusions apply to the candidate. M — Host libfdt Python imports failed, so the audit used fdtoverlay, dtc and direct big-endian FDT decoding.

M — Offline checks (private `verify.py`, `finalmap.py`, `calc.py`) covered all six reservation sets, the composed page union, CPU trip sets, age rows, conversion examples and EFI offsets. No sensor or power behavior was measured on the phone.

## Next three small images, in order

**I — Designs only.** Use the same short attended RAM baseline with an independent local deadline, physical fallback and original-BOOT health closure. Keep the panel off for any later run over ten minutes. Keep existing reservations, CPU votes and idle settings. Exclude storage, charger control and any extension of the live run. Apply [lean contract](../operations/S20PLUS_LEAN_CONTRACT.md) lines 33–45,53–60,72–91. A missing safety reading ends the trial. On known danger isolate power and make safe before recovery.

| Order | Single increment | Evidence to advance |
|---|---|---|
| 1 | Early memory, TSENS and EPSS snapshot | Capture final bank and reservation sums, memblock outcomes, managed RAM, per-domain requests and feedback before scaling, CPU mask and repeated valid temperatures. Preserve the return timer through observer failure (Y:272, LC:498,752,1279–1280, [timer](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/return.h):19–21,85–114). |
| 2 | Add the MAX read-only sample on the known PC path | Correlate phase, CV, WDT, source, SOC, current and voltage over time with independent input measurement. Stop if direct, reverse, wireless or ambiguous. Keep PCA untouched. See power decoder above. |
| 3 | Add calibrated battery, USB and charger temperature | Only after separate PMIC review and scope for ADC conversions. Cross-check against independent temperature observations, reject open/short, stale, missing and inconsistent samples. Verify local stop on loss of host or sensor. Under strict zero register writes this image remains blocked (ADC5 evidence above). |

**I — Before a soak**, demonstrate the local thermal stop and power-isolation response, bounded charge behavior across full/recharge and cable changes, panel darkness, and failure-specific recovery. Only then compare scaling and idle separately. An OS return timer cannot cover a wedged kernel (LC:1280, [run 2](S20PLUS_LEAN_RUNS_2026-12-23.md):25–35).
