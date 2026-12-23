# SM-G986N IYC2 long stay, 2026-12-23
**PASS_GO for the offline ten-minute build. HOLD for a phone run pending the operator's separate charger review. HOLD for an hour.** The board cannot prove the display is dark. Use **return_seconds = 660** for this package. First use must be attended.

| Part | Decision and scope |
|---|---|
| CPU and thermal | PASS_GO H0. Keep base2 ceilings, add graduated cooling and keep the independent 70 °C stop. |
| Memory bandwidth | PASS_GO H0. Linux issues three requests in the VM. The effect on the phone is unknown. |
| Charging | PASS_GO for the bounded controller and register model. HOLD for hardware use. Locked or unexpected configurations refuse. |
| Panel | HOLD. No panel commands or new display register access in this build. |
| Stay | PASS_GO at ten minutes. PASS_GO for simulated extension. HOLD at 60 minutes on hardware. |
| Tools and return | PASS_GO H0. The bench and five applets ran through SSH. The original rollback matched. |
## Deliverable
[Sources](../../workspace/public/src/mainline/s20plus_y2q_h0/long/) build on [base2](S20PLUS_G986N_BASE_IMAGE_H0_2026-12-23.md#phone-result-and-fix) at worktree revision `24c50f4c1a`.
Private directory `workspace/private/analysis/s20plus-y2q-usb-ssh-longstay-20261223/` holds `packaged/AP.tar.md5`, `packaged/pair.json`, the adjacent `keys/`, `link.env`, maps, configs, logs and `summary.json`. Only the outer package is current.

| File | SHA-256 |
|---|---|
| AP | `8a71054a332a9994909b2bb4332ab56399dc8342a85646a6f8157b6eee9e5344` |
| Pair | `a75d6fcb66c0ecd5ce7f7d85a2ff7cc1bdb20c577f4ac8b04b6524813aefe524` |
| Decoded BOOT | `0182b76db5100b3269c3a99734888690d022ee65762127690ae05d5921ee16dd` |
| Original rollback AP | `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2` |
| Board config | `94856a159339de6cb6a10148cf7dfb0c10e13ec5989cc02b92108346ab9e5caf` |
| VM config | `29ab8ba1d137c5d575ec6b1f005a0f016bbc17778a285463cbd47fc28bdc261c` |
| Power writes | `ec6e2badfc25738bba772db0a3ddb2c7877c9df9bc801b39819afdae8ac37c60` |
## What the phone established
**Measured on base2, run 11.** Login took 7.9 s. The first TSENS0 status was `40000000`, with all monitored channels valid and a 39.9 °C peak. The sticky cycle monitor explains the original refusal.
The heap test verified 134,217,728 words and freed 262,144 pages. MemTotal reached 11,668,256 KiB. EPSS accepted 17/12/10 rows. Dependent adds reached the intended clocks.
The operator measured about 0.3 GB/s from prime, 118 MiB/s copy and 3.1 MB/s SSH input. Eight busy cores ran about 20 s before return. A thermal stop fits the timing. The final sensor sample and cause are unobserved.
[Run 8](S20PLUS_LEAN_RUNS_2026-12-23.md#run-8-first-readings-of-the-inherited-hardware-state) measured wired charging, 4.350 V CV, about 570 mA input, 4.335 V cell and about +370 mA at an assumed 5 mΩ. No long-stay hardware test has occurred.
## Boot order and isolation
1. Linux 6.18 retains the base2 handoff, reservations, mux, SSH, idle exclusion and Download path. The existing Qualcomm RPMh providers register during kernel startup. No APSS or secure watchdog change.
2. PID 1 starts the guardian. Its first status read wakes the TSENS0 sampler. It reads controller status, ready and channels 1–14 every roughly 200 ms. USB proceeds independently. No new controller must succeed for SSH.
3. A complete sweep below the stop threshold launches separate EPSS and heap workers and exports cached zones. The unchanged heap test holds the pattern for one second. The workers and USB may overlap.
4. EPSS checks clocks, topology, domain enables, firmware frequency and voltage rows and inherited indices. It registers the conservative policies, adds frequency QoS requests, then launches the bandwidth worker. Each stage logs before work.
5. `Y2Q_BW start` precedes late L3 registration, clock checks, enable and LUT reads, then LLCC, DDR and L3 path acquisition. Requests go to DDR, LLCC and L3 in that order. Look for `ready`, `disabled` or a missing completion.
6. Independently, only verified routing or already-USB after `mux_once` closes the mux path lets PID 1 start power control once. `Y2Q_POWER start after mux` precedes SE0 reads, PMIC identification, conversions, charger and gauge snapshots and any mode change. PID 1 never waits on a bus lock.
## Bandwidth and cooling
**Confirmed in local files.** Samsung SM-G986N_KOR_13 sources and stock trees follow the [server basics provenance](S20PLUS_G986N_SERVER_BASICS_H0_2026-12-23.md). Line numbers below use that kernel's drivers and the extracted board-0 DTS unless marked Linux 6.18.
* Stock `cpufreq/qcom-cpufreq-hw.c` 319–338, 509–569 sets EPSS indices. No separate CPU CX command was found there. DTS 4909–4930, 5177–5213 and 5376–5456 describe firmware L3 voters, latency tables and independent bandwidth monitors.
* Stock `devfreq/governor_memlat.c` 106–124 selects the first covering CPU row. `devfreq_qcom_fw.c` 46–86 aggregates firmware requests. `devfreq_devbw.c` 28–59 scales MiB/s. Linux 6.18 `qcom-cpufreq-hw.c` 76–129 can vote through OPPs. The base2 EPSS driver made no such vote.
* Base2 had gem_noc and mc_virt. It lacked the L3 provider, BWMON driver and LLCC slice driver. Changing cache slice configuration is a separate operation. CPU clocks alone give no assurance of cache or memory service.
* Run 11 logged pending sync for mc_virt (crypto and PMU), gem_noc (PMU) and aggre2_noc (crypto). In Linux 6.18 `drivers/interconnect/core.c` 1048–1084 and 1197–1225, absent get_bw means initial **INT_MAX** average and peak until all providers sync.
* Qualcomm `icc-rpmh.c` 84–142 keeps that floor in each bucket. `sm8250.c` binds SH0 to LLCC and MC0/ACV to EBI. `bcm-voter.c` scales and clamps votes. The set callback discards commit status.
* **Inference.** Base2 has zero explicit CPU bandwidth request and likely a high aggregate DDR/LLCC floor. A minimum DDR vote is unsupported. Actual BCM delivery, DDR MHz and L3 speed remain unknown. An inherited low L3 state is plausible. Do not force global sync or drop unrelated boot constraints.

[Bandwidth worker](../../workspace/public/src/mainline/s20plus_y2q_h0/long/bandwidth.h) samples read-back CPU requests every 100 ms. It takes the maximum per path, requires fresh TSENS and sends changed peaks with zero average through `icc_set_bw`.
It uses CPU0's DDR and L3 paths and the CPU BWMON node's LLCC path. The consumer uses Samsung rows in place of generic OPP bandwidths. IRQ BWMON and LLCC slice programming stay off. This approximates stock latency voting without its hardware activity feedback.

| At CPU ceiling | DDR MiB/s | LLCC MiB/s | L3 MHz |
|---|---:|---:|---:|
| Little 1,804.8 MHz | 3,879 | 9,155 | 1,228.8 |
| Big or prime 1,862.4 MHz | 5,931 | 12,298 | 1,228.8 |

The builder takes shared rows no higher than any of six variants and both DDR tables. EPSS L3 uses a 32-byte bus. Its upstream provider starts without an implicit maximum vote, validates increasing LUT rows and rejects hardware rounding above 1,382.4 MHz, the lower stock maximum. An uncertain readback latches failure. Earlier successful requests can remain.
**Efficiency.** No measured top-three voltage rows establish a better operating point. Keep the base2 non-boost caps. This kernel logs the last three eligible kHz and table mV pairs per policy. Compare verified bytes per joule under matched load before cutting rows.
[Cooling](../../workspace/public/src/mainline/s20plus_y2q_h0/long/thermal.h) applies levels 1–5 at 58/60/62/64/66 °C. The maximum table index is floor((rows−1) × (5−level) / 5). Tighten at most once per second except immediate minimum at 66. Relax one level every two seconds below 54 on complete sweeps.
At 68 °C hold minimum for at least one second from the last such sample. Two successive peaks ≥70 take immediate priority even on a sudden jump. QoS runs outside the sampler. No idle injection. Stock 75 °C notification and 110 °C isolation serve other purposes. Neither establishes safe sustained temperatures for this stack. Keep 70.
`bench` adds three passes over two prefaulted 20 MiB buffers on available CPUs 0/4/7. It reports read, write and useful copy MiB/s with verification outside timing. BusyBox includes sort, sed, tail, head and awk.
## Charger review
[All new power writes](../../workspace/public/src/mainline/s20plus_y2q_h0/long/writes.h) are in one file. C means `battery_v2/max77705_charger.c`, A means `iio/adc/qcom-spmi-adc5.c`. Register numbers and bytes in this table are hexadecimal. ADC offsets are relative to PM8150L SID4 ADC5 at 3100.

| Target | Old | New | Samsung lines | Check |
|---|---|---|---|---|
| MAX 69 B7 | 05 / 15 | 04 / 14 | C1605–09,1716–18 | Full B7, unchanged BD |
| MAX 69 B7 | 04 / 14 | 05 / 15 | C1595–97,1716–18 | Full B7, unchanged BD |
| MAX 69 BD | bits 3–2 both set | No write | C89–101 | Otherwise refuse |
| ADC +42 | d | (d AND 83) OR 18 | A340–354,518 | Compare +42…46 before trigger |
| ADC +43 | a | a AND F8 | A498–500,522 | Same |
| ADC +44 | channel | 52 | A502–03,526 | Same, and recheck after conversion |
| ADC +45 | delay | (delay AND F0) OR 02 | A505–07,530 | Same |
| ADC +46 | enable | enable OR 80 | A509–10,534 | Same |
| ADC +47 | idle | 80 | A512–13,544 | Observe busy, then EOC |

**Protection.** The proposed paired unlock and relock is contradicted by C81–116 and 993–1004. Samsung can unlock, retry and reinitialize. There is no matching relock around this mode transition. Doing that initialization would change protections. Require already-open CHGPROT. No changes to CV, limits, safety, watchdog, direct charging or input selection. Run 8 measured B7=15. BD and watchdog lifetime are unknown.

**Admission.** [Bus code](../../workspace/public/src/mainline/s20plus_y2q_h0/long/bus.h) checks adapter 0 against the SE0 DT node, raw I²C capability and zero adapter retries. It takes the segment with trylock. There is no concurrent mux transaction. It checks MAX ID 15, revision low bits 2, ordinary wired sink, orientation, fault flags, CHGIN, no wireless input, expected path, CV and input limit, protection, detail and mode.
Only charging details 31–34 or buck-only 38 qualify. Require two identical snapshots under one lock before a transition. Send old XOR 1 once, then read back. A missing ACK or bad readback cannot cause a replay. An admission failure leaves inherited settings and services alone. No generic charging interface is exposed.

**Fresh temperature.** Stock `max77705_fuelgauge.c` 355–373 writes and reads cached TEMP. The 29.6 °C from run 8 cannot establish freshness. DTS 849–852, 1038, 1051–52 and 6556–6586 route both adc-temp and adc-wpc-temp to GPIO1_PU2 named wpc_thm. All six trees agree on the battery channel and 23-point table.
Use the existing SID0 controller only after identifying PM8150 and PM8150L. The latter has no competing child in these trees. Use the stock single-shot sequence above with timer calibration, ratiometric input, 1:1 scaling, decimation code 2 and 200 µs settling (A937–42,1066–1105,1120–44). No GPIO or pinmux programming.
Reject busy entry, fault, immediate old EOC, changed channel or timeout after 20 polls. Scale code × 1,875,000 / 0x70e4 to µV. As in `battery_v2/sec_adc.c` 179–215, take five shots, trim extremes and interpolate. 615,065 µV represents 40 °C. Any hot sample wins. Reject spread above 50 mV. Conversion configuration remains selected.
**Unknown.** SPMI access, pin setup, observable busy interval, calibration, sharing with firmware and the thermal coupling of this shared input are untested. First use needs an independent temperature comparison. A plausible frozen value is still possible.

**Control.** [Policy](../../workspace/public/src/mainline/s20plus_y2q_h0/long/charge.h) samples about once per second. Read gauge status, RepSOC, VCELL and signed CURRENT (stock gauge lines 188–204,479–509,623–640). Reject POR, absence, missing or implausible data. RepSOC is in 1/256%, VCELL in 78.125 µV, current in 312.5 µA assuming 5 mΩ.
RepSOC is a gauge estimate. Its Android scaling and actual capacity are unverified. Treat 4.15 V as an independent off threshold under any load. No calibrated voltage at known load establishes 60%, so voltage alone can never authorize restart.
* Stop charging at ≥80% or ≥4.15 V. Resume at ≤60% only below 4.15 V with all checks current. Hold inside the band. Keep buck on. Actual USB power sufficiency is unproved.
* Above 40 °C request off immediately and signal danger. Below 10 °C, missing or late data also request off after admission and end control. Enabling needs fresh guardian, CPU and battery checks. A 350 ms sample budget and a separate 100 ms dispatch window allow protective off after ADC timeout. A wedged transfer can outlive either window.
* With charging off, three consecutive readings above +30 mA signal danger. Three below −300 mA disable control. Lost supervision for three seconds after a possibly-on dispatch, uncertain mode write or lost verification of an owned on state signals danger. A self-check refusal alone leaves USB, SSH and the timer up.
* Normal exit requests the entry byte even above the policy cutoffs, subject to fresh 10–40 °C, 3.10 to below 4.35 V and all other safety checks. Require matching readback. Unsafe exits request off. Invalid data, changed hardware, stuck I/O or lost ACK can prevent restoration. A confirmed restored on state still running one second later gets a protective off attempt. No guarantee across hang, PON or cable change.
* On known danger isolate power and establish safety before recovery. A successful BOOT rollback cannot verify the charger. Independent H0 source review passed after fixes to the exit and supervision paths and ADC timeout handling. The requested separate pre-use review remains outstanding.
### S22+ comparison
| Step | Same MAX77705 behavior and differences |
|---|---|
| Ownership | [FYG8 stop](S22PLUS_CHARGE_STOP_H0_2026-12-23.md) and its [bus code](../../workspace/public/src/platform/base_v2/charge_bus.inc) use exact ID/revision, reserved clients, segment checks and zero retries. Here the route is y2q SE0 after mux, revision masked, with a single built-in worker. No FYG8 clients or station. |
| Sensing | [FYG8 battery](S22PLUS_FYG8_BATTERY_DATA_RESEARCH_2026-09-09.md) also uses gauge plus named IIO channels. [FYG8 ADC7](S22PLUS_BASE_V2_L1_H0_2026-12-18.md) needed explicit completion checks. This board uses ADC5 and its own conversion table. |
| Switching | Both require open BD, preserve buck, change only B7 bit 0, verify the full byte and refuse replay. FYG8 admitted 05/04. Here WDTEN can also stay set through 15/14. Neither handoff proves mode-4 detail or load support on y2q. |
| Policy and exit | FYG8 proposed 30 s rows, a timed trial with positive-current recovery evidence, or 80/75 SOC. Here the margin is 80/60 plus voltage, with faster sampling, a 40 °C ceiling and guarded restoration. The same signed current thresholds cover much shorter intervals. No claim that readback proves resumed current. |
| Persistence | [CV risk](S22PLUS_BASE_V2_CHARGE_RISK_H0_2026-12-18.md), [L3 decrease](S22PLUS_L3_CHARGE_CAP_H0_2026-12-18.md) and [boot persistence](S22PLUS_CHARGE_LIMIT_PERSISTENCE_H0_2026-12-17.md) concern another control. No BB write here. A later stock initialization can change settings again. |
## Panel and time
**HOLD.** The [screen study](S20PLUS_G986N_SCREEN_CONSOLE_H0_2026-12-23.md) identifies S6E3HAB AMB677TY01, 1440×3200, command DSC. Run 8 found both display AXI branches and QMIP display AHB off at GCC. Neither panel emission nor safe DSI access follows from those bits.
The [S22+ study](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-07.md) used a different S6E3FAC and verified live branches. Its [attended sequence](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-08.md) drained INTF1 autorefresh before four DSI0 packets. [Releasing a display vote](S22PLUS_PANEL_POWER_2026-12-14.md) came later.
**Missing readings in one boot.** Establish powered MDSS GDSC and active DISPCC AHB, DSI0 BYTE, BYTE_INTF, PCLK and ESC first. Only on a safe powered path identify active DPU INTF, TEAR_AUTOREFRESH_CONFIG and changing frame/line counts, then DSI host busy, FIFO and lane state. Confirm actual darkness optically or by a qualified panel power-mode read.
A future one-shot SSH command could refuse unless that path is live, drain the observed interface, send only verified y2q display-off and sleep-in commands with stock delays and confirm completion and darkness. No reset, rail cut, clock forcing or automatic boot action here.

| Condition | Guest action |
|---|---|
| Ordinary | Freeze slot at 344 s, request at 354 + 6 × slot. Configured slot 33 gives 552 s, about 593 s including earlier measured overhead. |
| H or B | Confirmed SoC heat or battery danger starts shutdown immediately. PID 1 polls close at most 20 × 20 ms nominally, then attempts PON once. A stuck-close VM reached 552.483 s. |
| N / L / G | Base2 startup grace 20 s. No complete sweep, five seconds without a previously valid sweep or lost guardian status select 38 / 44 / 50 s, repeating every 18 s within the normal deadline. Controller interrupt flags alone never stop. |
| Future extension | `build_stay.py build --minutes 10` is the default. The only alternative is 60. The board requires proof of darkness, currently always false. Even a 60-minute rebuild alone cannot extend. |
| Heartbeat | Lab SSH command `heartbeat` writes exactly `beat\n`. The guest checks UID 1000 and payload. The test kernel accepts with simulated darkness, current safe battery and TSENS, no cooling and no shutdown. Send every 10 s. The pulse expires after 30 s. |
| Limit | At 552 s a configured service needs a valid pulse and no alarm to extend. Loss of eligibility then ends extension. Absolute cap 3,552 s. Longest future **return_seconds = 3660** retains the 108 s margin. This AP needs **660**. |

The guest authenticates the lab UID, so it cannot distinguish an interactive human from a process left running as that user. A pulse gives no authority for unattended work. No grant or runner change.
## Verification and limits
* **Measured H0.** The AP is 11,079,721 bytes. Its only member is regular `boot.img.lz4` decoding to 67,108,864 bytes. Both copies, MD5 trailer, archive inventory, pair, rollback AP, member and decoded original matched. Initrd 3,462,398 bytes fits 4 MiB. Pre-AVB extent 16,830,464 bytes fits before 16,834,560.
* Board and VM runtime extents are 6,488,064 and 6,881,280 bytes. Separate pins and model symbol exclusion passed. All 97 handoffs matched, including 64 slots and six board compositions. 74 reached unflatten, 23 refused. At exactly 4 MiB six boards passed and five malformed cases refused. All six CPU, ICC, PMIC, memory and trip maps checked.
* [Qualification](../../workspace/public/src/mainline/s20plus_y2q_h0/long/qualify.py) checked 67 complete bounded QEMU cases and a separate impaired SSH session. The latter combined a stuck CPU probe and heap mismatch, ending after login checks. SSH, rejected login variants, commands, ACM witness, mux, crash, hang, kill, mock pet stop, failed returns, sensor flags, loss and hot cases passed.
* The model uses the real ICC core and L3 row selector with simulated sinks. Login load changed DDR/LLCC/L3 peaks from 799014/2399141/9600000 to 4067426/9599713/39321600 kB/s and selected L3 index 2. Missing, blocked and failing paths preserved return. Cooling traversed 0→5→0. The VM exercised the CPU0 stream test. No physical throughput estimate follows.
* The charger model swept mode, protection and detail bytes. It tested ADC writes and freshness, locked/busy/wet/wireless states, drift, absent gauge, heat, current faults, lost acknowledgement, readback mismatch, hung worker, late closure, entry off and normal restoration. Normal login saw 15→14→15→14→15. A simulated failed reset triggered the one-second safe-off path.
* Guest PON times were 552.027 s for SSH and 552.026 s for continuous pulses without panel proof. The dark fixture with pulses reached 3,552.026 s. Pulses ending around 550 s yielded 580.994 s. Long sequences use simulated time and clocked parser input. One real VM SSH command also exercised heartbeat. No physical hour or real-time soak.
* Remaining uncertainties include PMIC access, charger state across reset, actual battery current and temperature, physical L3 access and RPMh delivery, sustained heat and panel state. A hardware hang can still need physical recovery. No live device action or commit.
## Useful later
* [SM8250 DTS, da1a6b8](https://code.googlesource.com/linux/torvalds/linux/%2B/da1a6b8bec881b67f0e234ed19e8b7e2fb1e7812/arch/arm64/boot/dts/qcom/sm8250.dtsi) shows EPSS clocks. Checked against Linux 6.18 and the composed trees. Measure actual rates before blaming DDR.
* [PM8150L, e6f5f48](https://android.googlesource.com/kernel/msm/%2B/e6f5f48ea0a4a9be9e44f5ce20850bb7163ea5c8/arch/arm64/boot/dts/qcom/pm8150l.dtsi) and [ADC5, 090c2c5](https://android.googlesource.com/kernel/msm.git/%2B/090c2c5774db4807fadaa2e283922264ae9267d1/drivers/iio/adc/qcom-spmi-adc5.c) corroborate the ADC family and request mechanism. Checked against local Samsung DT and driver. The board-specific channel still needs a physical comparison.
## Traps seen elsewhere
* [S22+ CPU DVFS](S22PLUS_CPU_DVFS_2026-12-14.md) separates burst speed from heat under load. Log cooling level, volts, sustained bytes and current together.
* S22+ idle detail and near-zero current could mask a failed restart. Confirm actual current after re-enable. A dark boot logo, an idle display bus or successful packet completion alone cannot establish panel sleep.
## Reduced first variant
**PASS_GO for long-off H0 only. HOLD for attended use pending confirmation of the guardian fix to 12c47e0837.** The independent review rejected the original long image in c839929ea0 and accepted the B7 bit change. Do not use the earlier package for this comparison.
[Variant sources](../../workspace/public/src/mainline/s20plus_y2q_h0/long-off/) produce `workspace/private/analysis/s20plus-y2q-usb-ssh-longoff-20261223/packaged/`. Use its own adjacent keys and link.env. **return_seconds = 660**. The configured guardian still requests Download at 552 s without waiting for the power worker. Thermal stops and refusal slots still apply.

* [One off attempt](../../workspace/public/src/mainline/s20plus_y2q_h0/long-off/off.h) follows mux completion. Require two identical admissible snapshots under the bus lock. Only 05→04 or 15→14 hex can be sent, preserving buck and WDTEN. Verify full B7 and unchanged BD. A refusal sends nothing. An uncertain transfer may have taken effect. Neither outcome permits another attempt.
* Lost ACK, missing or wrong readback, changed BD at verification, or a later B7 different from the verified off byte logs the reason and raw bytes before signaling guardian code B. The next 200 ms poll starts Download. No further charger write. Refusal and already-off do not signal B.
* ACM keeps the accepted prefix and adds `b7=15/14 bd=6c/6c` (example, inherited/latest hex). Missing bytes show `--`. Immediate return can precede delivery. The kernel log is written first.
* No charging enable, exit restoration, PM8150L access, ADC conversion, heartbeat or extension. After the decision only reads follow. Verified off stays requested through exit. Check Android charging after stock initialization. Neither actual current nor restoration is guaranteed.
* Poll `status` over lab SSH or read `/sys/kernel/y2q_status`. Compare sample time with uptime. Mode bytes are decimal there and hex in the log. Gauge status, SOC in 1/256%, µV, signed µA and **cached** m°C are observations only. Gauge reads start after the decision and are skipped on unverified off. No fresh battery temperature is available.
* Logs capture inherited mode, CPU rows, ICC votes and L3 selector before their respective changes. Status shows cooling level, requested peaks and Linux ICC client, aggregate and floor at each update. DDR and LLCC hardware rates remain unknown. L3 row and kHz come from selector readback and LUT. Caps, cooling steps, vote tables, bench and applets are unchanged.
* QEMU passed 57 full cases plus impaired SSH. The five danger cases requested Download 12.2–194.0 ms after logging. Stuck dispatch returned at 552.003 s. Both login tests read status without write access. The 97 handoffs and 11 size cases covered all 64 slots, six boards, 4 MiB capacity and expected refusals. Rollback equals long. No phone test.

| File | SHA-256 |
|---|---|
| AP | `8cd8dd0615464c9a66aba6ba2e66ce46b7f0132f97c145281f31b0160cf1faa8` |
| Pair | `0c3fdcad08a7152bddffe442b208b23b17c2a64b0664130e82647921653d97d3` |
| BOOT | `2093deda5e8e520c1082b4a2c2e3358592bd9eabd978cb1e2cfc62037f9b7ca9` |
## Run 13 and memfix
**PASS_GO for H0 comparison. HOLD on a hardware diagnosis or performance claim.** The leading suspect is the CPU-to-memory vote path. The demonstrated software defect is that the initial floor masks ordinary requests and the caller loses submission errors. The electrical bottleneck remains open. This is an attended diagnostic build with new RPMh reads.
**Measured on long-off.** Run 13 verified charge off and near-zero current, cooling levels 0–2 under load and L3 selector movement. Prime read 253 MiB/s and copied 118.5 MiB/s. The operator measured 702–819 ns at 16–64 MiB on all clusters despite fast small sets. Both DDR and LLCC showed aggregate and floor 2,147,483,647 kB/s. A 19.2 MHz bus is an inference from throughput alone.

**Source findings.** Paths refer to the retained Linux 6.18 tree and Samsung kernel identified above.
* The [S22+ alias](S22PLUS_MAINLINE_ML035_BCM_ALIAS_H0_2026-11-10.md) does not recur in the SM8250 table. `drivers/interconnect/qcom/sm8250.c` 367, 1119, 1158, 1398–1419, 1476 and 1815–1865 give one SH4 on chm_apps, one SH0 on qns_llcc and ACV plus MC0 on ebi. Samsung board-0 DTS 10345–73 and 10606–35 gives display a different RSC. The two 1,500,000 kB/s boot proxy paths at 4937–41 originate at MDP0/1. Samsung removes apps handoff requests at late init (`msm_bus_arb_rpmh.c` 688–716,784–797).
* Linux `core.c` 1048–1084 submits initial nodes separately. The CPU DDR request aggregates SH4, SH0, ACV, MC0 along the path before the first provider set. Sort by increasing VCD, retain order on ties, commit at each VCD end. AMC submits immediately. Equal WAKE and SLEEP cause no separate commands. `icc-rpmh.c` 120–139 loses the result of `bcm-voter.c` 276–363. Neither rc=0 nor the floor proves delivery.
* With F=INT_MAX, compute X=floor(floor(F×width/(bytes×channels))×1000/unit) and Y with channels=1. Nonzero subunits round up to one. SH4 uses 32×2, SH0 16×4 and MC0 4×4. The products are 64-bit. Each field clamps to 16383, yielding 2fffffff hex if both saturate, 6fffffff on commit. ACV is 20000008 or 60000008. All three buckets inherit F. No wrap to zero.
* IYC2 AOP resource names were [found earlier](S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md). No live command DB or AOP binary is present here. The kernel logs actual unit/width/VCD and computes the old floor words from the running DB. A commit bit on the preview is illustrative. Only the new commands are transmitted.
* `rpmhpd.c` 465–480,851–866 clamps a requested unsynced domain to its top mapped corner. No evidence that EBI was requested. Stock names mx.lvl, cx.lvl and ebi.lvl (DTS 7888,7921,8396). No supported extra ddr.lvl or LMH/MOL write was found. SCM has no ICC path in sm8250.dtsi 671–675. No rail changes here.
* Stock `llcc-kona.c` 54 and Linux `llcc-qcom.c` 1723 agree on CPUSS slice 1, 3 MiB, enabled on driver init. That driver was absent. Four read-only bank snapshots record status and attributes. No slice programming. A missing 3 MiB cache alone would not explain the measured sustained rate.
* The local [7.2.11 Wi-Fi fragment](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/rc0/rc0.config) selects devfreq for OPP. It contains no corresponding memory fix. Its exact kernel and benchmark are absent. [RPMh read support, July 2026](https://lkml.iu.edu/2607.2/08159.html) and the [September 2026 ICC proposal](https://lists.openwall.net/linux-kernel/2026/09/08/731) describe reading inherited votes. Checked against 6.18, which lacks both APIs. Do not infer 7.2.11 behavior from those patches.

**[Memfix stages](../../workspace/public/src/mainline/s20plus_y2q_h0/memfix/steps.h).** Hold the four apps BCM submissions from probe, including early USB memory requests. Other clients still aggregate. Keep firmware's memory votes until the test. Use finite boot peaks from the lowest common stock rows with zero initial average. No forced sync. L3 stays inherited initially.
At uptime 18 s or later the independent bandwidth worker uses CPU7 and the same 16 MiB pages. It measures a dependent chain and sequential reads before and after each change. Check `Y2Q_MEM` and the recorded CPU request. Other boot work, actual CPU speed and load can confound comparisons.
1. Release SH4, then SH0 separately at 12,298 MiB/s. A recovery here implicates the CPU or LLCC fabric.
2. Add MC0 and ACV at 5,931 MiB/s DDR. A recovery here implicates the memory path. Then request L3 at 1,228.8 MHz and resume long-off's dynamic policy.
3. Compare `cmd` data, `irq` command echo and issued/completed status, then `read` resource response. These are different from physical clocks. [Read transport](../../workspace/public/src/mainline/s20plus_y2q_h0/memfix/rsc.inc) uses the active TCS and retains timed-out storage. A fault or cooling can end the worker with inherited or partial votes. A wedged fabric or inaccessible MMIO still requires attendance.
Use `memlat` over SSH for all available CPUs, or `memlat 7 64` for prime through 64 MiB. The static applet tests powers of two from 4 KiB. Compare against Wi-Fi with the same binary and load. The 6.18 long-off charger, guardian, cooling, idle exclusion, keys policy and 552 s configured return are retained. Use **return_seconds = 660**.

**Measured H0.** 59 full cases plus impaired SSH, 97 handoffs including 64 slots and six boards, and 11 size tests passed. VM stages use synthetic resources and a smaller working set. They exercise sequencing, not the physical RSC, PMIC or cache. Read failure, bad echo and blocked probe kept the return at 552.003 s rounded. SSH ran `memlat 0 1`. The audit verified the single compressed BOOT, 3,729,672-byte initrd, 64 MiB decoded image and unchanged rollback.
Private `workspace/private/analysis/s20plus-y2q-usb-ssh-memfix-20261223/packaged/` has its own adjacent keys and link.env. Both config pins match long-off.

| File | SHA-256 |
|---|---|
| AP | `9716c3a096d7523e7c07e1412db057d88a64d94abd2ef100492eb0ebf32bb0f4` |
| Pair | `24840b09e2e11832e376a9121c85b5f3a3a5cebcce55418b6cecb10d890c361e` |
| BOOT | `7d9fdde9f56c420ebf292d77a9f5c422a4888ddc0eb056fd713cad8178626261` |

## Run 15 and memladder
**PASS_GO for H0. First hardware use remains attended.** Start with the plain ladder. It retains long-off's charging stop, cooling, normal bandwidth policy and configured 552 s Download request. Keep **return_seconds = 660**. No memfix voter changes or active RPMh reads remain.
**Measured on memfix.** Commands echoed, status 00010101. Inherited MC0 was 4729/7408, SH0 3192/5000, SH4 1074/2148 and ACV 8. The four stages gave 598–650 ns and 236–286 MB/s. Weak votes as the sole cause are refuted. All four CPUSS banks reported inactive with zero attributes. The same 64 MiB tool on stock CPU7 reached 134 ns and 21.9 GB/s versus about 731 ns and 0.25 GB/s on mainline. An inactive 3 MiB slice is a real difference. Its contribution remains open.
**Read the ladder.** [Y2Q_STEP](../../workspace/public/src/mainline/s20plus_y2q_h0/memladder/ladder.c) uses the ARM counter, 4,096 dependent loads and 7 MiB of useful stream reads across alternating halves of a 16 MiB direct-map pool. Use sequence and start time. Discount overlapping work and CPU migration. Probe rc includes deferrals. The measurements themselves add boot time. The first sample precedes SMP and early initcalls, after Linux has enabled its MMU.
**Stock clocks.** Samsung debugcc-kona.c 69–103,513,656–675,879–900 and clk-debug.c 33–115,248–316 select memnoc through GCC CC hex and L3 via GCC E7, APSS 41, predivide 4. Both require selector, counter and clock writes. None are added. MCCC uses the period at offset 50 hex. Samsung selects the measurement parent first. This image reads only that one word using the identical mapping in all six trees. The log and SSH `status` show ps and floor(10¹²/ps) Hz. Zero or all ones gives unknown. A stale standalone value remains possible.

| Hypothesis | Evidence that would support or weaken it |
|---|---|
| DRAM itself | A long period coincident with the speed loss supports it. Stock measured 1,302 and 643 ps (768 and 1,555 MHz). Comparable, responsive values while slow shift attention upstream. MCCC alone cannot identify memnoc speed. |
| GCC, RPMh, interconnect, SCM, SMMU or EPSS | Look for the first repeatable fast→slow pair across the named probe, including retries. No change through a successful probe weakens that explanation. If slow at pre-SMP, none of these later transitions initiated it. |
| Sync or unused resources | Compare late initcalls, supplier sync, individual sync callbacks, clock cleanup and genpd queue plus worker samples. A drop absent with the corresponding ignore flag implicates cleanup. A queued power-off is not proof it occurred. Worker rc is domain state. |
| SMMU | Run 15 preserved zero boot streams. A drop across arm-smmu motivates a translation study. No drop weakens it. HOLD for a no-SMMU phone variant. DWC3 still has an apps-SMMU DMA mapping in all six composed trees. Leaving it unmanaged could lose USB or misdirect DMA. |
| CPUSS | At or after 18 s a separate worker checks thermal health, four v2 banks, matching shared controls and run 15's inactive state. [Upstream code restricted to SCID 1](../../workspace/public/src/mainline/s20plus_y2q_h0/memladder/llcc.inc) uses the stock 3 MiB geometry (llcc-kona.c 54, llcc-slice.c 235–314). Require status active, ATTR0 0fff0000 and ATTR1 30000018 on each bank. A gain after that transition supports it. Unchanged large-set speed weakens it. No other slice, EDAC or retry. |
| Loader and mapping | [Actual entry](../../workspace/public/src/mainline/s20plus_y2q_h0/mainline-handoff/entry.S) accepts EL1/2 with MMU and data cache off, cleans copied kernel lines to PoC, invalidates instructions and branches at the same EL. It establishes no translations and quiesces no DMA master. Linux proc.S 64,482–485 and pgtable-prot.h 36–53 select normal WBWA and inner shareability. Check Y2Q_MAP for enabled M/C, MAIR ff, SH=3 and both walk attributes 1. A wrong value supports mapping trouble. Normal values do not establish vendor prefetch state. Slow from the start warrants a matched direct boot or control-register comparison. |
| Contention | [Inherited refresh](S20PLUS_G986N_SCREEN_CONSOLE_H0_2026-12-23.md) could persist without DRM. One 32-bit 1440×3200 scan at 30 Hz needs about 0.55 GB/s. That alone poorly explains the gap. Correlate later frame counters or per-master traffic with slowdown. Idle engines while slow weaken contention. No display access added. |

**Verified offline.** 65 complete VM cases plus impaired SSH, 97 loader cases and 11 size cases passed. The RAM register model exercised upstream slice programming, refusal, timeout, mismatched readback and a blocked worker. Both SSH sessions ran `memlat 0 64` with 128 MiB RLIMIT_DATA. The applet matches memfix byte-for-byte. QEMU uses synthetic MCCC and smaller buffers. It cannot measure phone performance.
Private root `workspace/private/analysis/s20plus-y2q-usb-ssh-memladder-20261223/packaged/` contains AP and pair. AP SHA-256 `ae304a4a06409265e44b0dce3e54fbf203e3bf2bb1c92c09b3e9c1b50cad3be0`. Pair `e41fd6c0fcf710dd593a5a08dce6779badc5b1811d9d2a7f63b5daab2dfdb2e5`. BOOT `87d820f65601a482e85319d257c5e59231123df9112dd77159dc8e6205221b11`.
[Loader-only controls](../../workspace/public/src/mainline/s20plus_y2q_h0/memladder/variants.py) insert `clk-`, `pd-` or `both-` immediately before 20261223 for clk_ignore_unused, pd_ignore_unused or both. Each passed six handoffs, command-line and archive checks. They share kernel, board, ramdisk, credentials and witness ID. Distinguish them by each directory's audit.json and pair hashes. No live comparison yet.
