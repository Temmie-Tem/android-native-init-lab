# FYG8 base v2 · charge control and failure analysis

18 December 2026 · SM-S906N / g0q / S906NKSS7FYG8 · **H0 only**.
The primary L3 candidate is selected. Charger, battery and protection
changes stay denylisted until the operator applies an exact exception.
This is an offline engineering assessment of the retained stack. No new
cell measurements, device operations or external research.

## Decision

**First candidate is one lowering-only 4.20 V comparison.** The operator
has no smart plug. This is a proposed attended experiment, not a validated
daily setting. It is 90 mV below the aged Android target and 150 mV below
the normal firmware request. It is also the stock warm-zone FV input, but
that policy has other protections. It does not imply an 80% SOC limit.
Keep the current supervised PC-supply baseline until the comparison is
qualified. There is no demonstrated safe unattended charging plan yet.

The [draft L3 exception](../operations/S22PLUS_BASE_V2_CAPABILITY_DRAFT.md)
would lift **only** the prohibition on one volatile, masked CV decrease
in CNFG_04 bits 5:0 to code 0x04, after identifying the exact chip and
stable starting code 0x13 or 0x0d. Leave upper bits untouched. Stop on a
locked field. A required unlock or companion write is outside this
candidate. Validate reads independently, including actual control state
and calibrated battery-side voltage/current. No direct higher-CV revert,
mode toggle, termination or current adjustment. Treat a missed write or
uncertain read as a stop. No reapplication after a reboot.

A local-API plug, if acquired later, is optional defense in depth. Test
actual removal of input, including USB backfeed, watchdog timeouts,
stuck relay, network loss and reserve for safe shutdown. A clock alone
cannot qualify charging. No proposal permits relying on nonexistent
equipment or using a person as an unattended safety mechanism.

## Evidence and ownership

The [earlier persistence study](S22PLUS_CHARGE_LIMIT_PERSISTENCE_H0_2026-12-17.md)
records the two Android snapshots. This pass rechecked the boot code and
charge policy against files on disk. Static writes here mean code requests
a value. They establish neither successful bus transfer nor the value
still present when the server starts.

| Input | Identity and reproducible location |
| --- | --- |
| FYG8 BL extraction | Under `/mnt/android-lab-sd/extract/bl-fyg8/`, `uefi.elf` SHA-256 `e026256bb4e6729b9652f8c8d67617321c0016dbecbac701d264f206385f11bd`, `abl.elf` `b828dffa4ea63eeaeb5d374db96daee9e1f696487f724d18aecbbc61ed993a24`, `xbl_config.elf` `baa9e0098ca8654b91b98f59b86b4d159ba7f27ea7c5b9532f466386657ebca8`. |
| Charger firmware | Gzip section at UEFI file offset `0x18a210`, PE at expanded offset `0x2b26b4`, 65,536 bytes, `cff31e13bde014431b1d84437c79eaaf017c66c8662e5d4d082840e01ad11231`. LinuxLoader from ABL LZMA at `0x1078` matches the [ABL study](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md). Addresses below are PE RVAs. |
| Vendor comparison | Lab disk `work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel/drivers/battery/`, charger source `charger/max77705_charger/max77705_charger.c` `e21d561c59dbe5393ad7f958f553677a4c876f783f8ad0d8c9dbc2c95c9798c9` and `common/sec_battery_thermal.c` `9b8a6be5a42781fbf766b570a662d91f9f4e62793cd467b6f1440f01c38378f5`. Source behavior is conditional on board data, build and active votes. |
| Stock board policy | Parsed the selected [overlay 10](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md) under `extract/ap-fyg8/dtbo/ovl10.dtb`, `79eeb405f8eae4c31329183cee1a39dc9103234ed4676450869a8a023fe7429f`. |
| Mainline | Main checkout private output `s22plus-performance-h0-20261214/`, `kernel/.config` `c10c95e33f7952108205a06da8f877fb60d772ff4a7ce15cfba6966320b71911`. Under `src/`, `drivers/power/supply/max77705_charger.c` `f48557db4025e5e63f7f75dbb9a76f480b839b5e4cf3ea1021c1f4b1aa8e6c8a`, `include/linux/power/max77705_charger.h` `fd259f85a2f6aaf968903277d0b184b89cefde55326ab43a25f1bd786612151a`. |

### Which component decides

* **XBL, UEFI and ABL.** Both parsed XBL charger nodes have
  `apply-float-voltage=0`. Their 4,350 mV property alone does not program
  the MAX77705. LinuxLoader calls the charger protocol at `0x17f4` through
  `0x3f2e8` before boot-mode selection at `0x188c`. Its protocol slot
  +96 leads to Chg `0x1538 → 0x3978`. The latter samples cable, jig, gauge
  and temperature. Its overtemperature branch at `0x39dc` compares against
  750 in firmware units and requests charge-off. The ordinary branch calls
  the charger initializer via `0x2630`. A one-time boot check cannot derate
  a later hot workload.
* **MAX77705 firmware path.** At `0x3bc8` the normal initializer requests
  top-off configuration `0x99`, clears the prequalification bit on a
  successful read, then on the non-bypass branch compares VCELL to
  3,100 mV. At `0x3c2c–0x3c44` it selects CV code `0x13` (4.35 V) at
  or above that threshold or `0x38` (3.8 V) below it. It can select
  CNFG_12 `0x60/0x68`, enters buck mode 4, requests watchdog disable via
  `0x4220`, then requests charging and automatic current selection.
  `0x40f8–0x41d4` selects different input and cell current requests by
  charger status. Do not extrapolate one cable's current to another.
* **Reboot, Download and power-off charging.** An orderly vendor shutdown
  can first select buck-only and reset input limits (vendor charger
  lines 2765–2794). A bite can skip that callback. A boot passing through
  the normal firmware path can then replace any Linux setting. ABL's
  low-battery and cooldown waits and charger-mode boot can precede any
  Linux correction. The mode-1 Download path can already have traversed
  charger init. The separate Odin application in the ABL volume contains
  gauge/low-power diagnostics. Its final charger state and duration-specific
  actions remain unknown. Chg's *upload* path at `0x5030–0x506c` requests
  500 mA and 4.20 V. Do not attribute it to ordinary Download. Neither
  charger watchdog expiry nor a reboot is a verified safe revert. A hung
  OS may leave the last setting in force. POR, cable reclassification and
  reset behavior need separate measurement.
* **Stock Android.** The [vendor battery stack](S22PLUS_FYG8_BATTERY_DATA_RESEARCH_2026-09-09.md)
  combines a gauge, temperature channels, charger and PD/direct-charge
  policy. `common/sec_battery.c` lines 1933–2042 select age-dependent
  voltage and recharge criteria. The last DT age row begins at 1,000 cycles
  with 4,290 mV float and 4,220 mV recharge. At the observed 1,586 cycles
  and ASOC 86, normal firmware's 4.35 V is **60 mV higher** than that
  aged target. ASOC does not diagnose swelling or quantify remaining life.
  `common/sb_full_soc.c` lines 51 and 469–519 vote charging off at the
  capacity threshold and normally release two points below, subject to
  state and other votes. A special high-SOC case can turn buck off.
  The earlier 80% snapshot showed near-zero current and unchanged FV.
  A single full-cell observation cannot prove the entire hysteresis loop.
* **Temperature.** The selected DT has wired thresholds at 0, 5, 15,
  18, 42 and 50 °C. Vendor thermal logic votes on current, float, top-off,
  charge-off or buck-off depending on state and hysteresis. Examples are
  warm current 1,550 mA and high-temperature FV 4,200 mV. These are stock
  inputs, not proposed safe thresholds. L0's 45 °C emergency stop leaves
  a region starting at 42 °C in which stock can already change policy.
* **Actual L0.** `CONFIG_MFD_MAX77705` and `CONFIG_CHARGER_MANAGER` are
  off. The guest supplies a separate read-only meter. The USB COM_USB
  route is a mux function. The [PD control plane](S22PLUS_FYG8_MAX77705_CONTROL_PLANE_SUCCESSOR_FEASIBILITY_H0_2026-08-11.md)
  also covers role and VBUS decisions and is deliberately absent. No
  continuous JEITA-style cell-temperature derating, age policy or 80%
  charge-off loop was found in this image. CPU thermal support and the
  Gunyah watchdog do not implement them. Autonomous IC or pack protections
  may exist but their thresholds, wiring and independence are unverified.

### What enabling the upstream driver would change

The charger regmap starts at `0xB0` in `include/linux/mfd/max77705-private.h`.
The source and vendor encodings distinguish the following controls.

| Field | Meaning and trap |
| --- | --- |
| CNFG_00 mode [3:0], watchdog bit 4 | On the simple wired path 4 keeps buck on with charging off and 5 adds charging. Other modes include OTG and wireless interactions. Upstream also calls CNFG_09 bit 7 CHG_EN. Its enable/cleanup helpers do not reproduce the Samsung mode policy. |
| CNFG_02 [5:0] | Cell constant-current limit, typically 50 mA steps. Separate from input and termination. |
| CNFG_03 [2:0], [5:3] | Top-off current and time. Vendor lines 694–721 imply 200 mA and 30 min for firmware's 0x99. Upstream explicitly selects 150 mA and 30 min. This is termination behavior, not an SOC ceiling. |
| CNFG_04 [5:0] | CV. Vendor lines 248–289 special-case 0x38/0x39 for 3.8/3.9 V. Raw integer order is unsafe. A change to 0x04 could **raise** a depleted-cell setting. |
| CNFG_09 [6:0], CNFG_10, CNFG_12 | Wired input limit, separate wireless path and input regulation/selection. Above the minimum, the wired getter uses (code + 1) × 25 mA, while the upstream setter divides by the step. Validate the actual code and current, never assume an exact round trip. |

Upstream lines 480–596 and 650–680 unlock settings, alter fast-charge
timer, restart and prequalification, enable buck/charging, change OTG,
overcurrent and top-off settings, select CV from battery design data
(or 4.20 V if the field is absent), change input regulation and disable
the charger watchdog. The CV setter's result is not checked there. The CV
getter ignores read errors and lacks the low-voltage special cases.
Only charge and input current are exposed as writable supply properties.
AICL can reduce input current in response to supply conditions. This code
has no equivalent Samsung thermal voting loop. A full probe is too broad
for a one-field comparison.

## Failure envelope

Classes describe credible consequences, not observed incidents or estimated
probabilities. **H** means harmless to the cell under the stated condition,
**D** degraded service or operation, **P** irreversible cell aging or damage,
**T** potential swelling or thermal harm. A more severe class takes priority
over continued availability. Electrical limits require cell-specific evidence.

| Failure or state | Consequence | Detection and response |
| --- | --- | --- |
| No write, target already lower and confirmed stable | H for the skipped action | Record skip. Never raise it to meet a nominal cap. |
| Firmware leaves high float with long near-full dwell, normal telemetry | P over time, T if heating or pack fault develops | Track time near ceiling, VCELL, current and heat. No inference of safety from 100% SOC. |
| Wrong chip, unit, code, sign, reserved encoding or masked write changes adjacent bits | P/T, possible overvoltage or loss of protection | Refuse ambiguous identity/encoding. Isolate on mismatched readback. |
| Write ignored, locked, partial, stale cached echo or competing driver | D/P/T, apparent protection only | Confirm independent values and trend. No retry or broader unlock. |
| Reboot overwrites limit, early hang, charger boot, repeated panic or Download hold | P/T before Linux can intervene | Independent timeout and cutoff across all modes. Stop reset loops. |
| Thermal sensing absent, stuck, slow, disconnected, wrong calibration, hot connector or cold cell | P/T, unsafe charge can continue despite normal CPU readings | Independent sensing, plausibility and freshness bounds, stop outside qualified envelope. |
| Termination, precharge, recharge hysteresis, watchdog or timer inadvertently changed | P/T from inappropriate or repeated charging | Forbid broad initialization. Compare neighboring controls and taper/end behavior. |
| Too little input, cable drop, changed PD contract, load burst or buck accidentally disabled | D, brownout and storage damage, P if deeply discharged | Check input power plus battery current under peak load. Shut down with reserve, inhibit restart. |
| Charge-off remains latched, cutoff sticks open, controller dies with input off | D/P, drain and low-battery boot loops | Independent low-charge shutdown and latched intervention before reserve is spent. |
| Gauge offset, wrong shunt or sign, stale SOC at reset, discontinuity or chatter | D/P/T, wrong charge direction or thresholds | Compare voltage, signed current, temperature and independent readings. Refuse implausible transitions. |
| Hung policy, lost network, timer drift, relay welded on, alternate USB or wireless feed | P/T, cutoff ineffective | Local fail-safe independent of network, confirm actual power loss and isolate all sources. |
| Oscillating cutoff, contact bounce, daily deep cycling or aged high-resistance cell | D/P, possibly T with abnormal heating | Limit cycling, observe load sag and temperature. Stop on instability or physical abnormality. |
| Cell deformation, abnormal heat or suspected internal failure | T, potentially permanent damage even after input removal | End operation, isolate power if safe and obtain qualified battery service. No automatic restart. |

## Option comparison and stop behavior

| Option | Relative to leaving firmware in control | Verification and failure response |
| --- | --- | --- |
| Baseline, continuous input at high SOC | Fewest software changes. Unknown real CV and termination, no demonstrated thermal derating, indefinite high-SOC dwell. | The earlier PC-powered idle soak measured 26.0–33.4 °C and 99–100% SOC for 12 h. It did not qualify wall power, sustained load or an aged-cell voltage plateau. |
| A. Lower CV only | Reduces voltage exposure if effective. Does not stop at a percentage or cover reboots. | Compare decoded pre/post CV, neighboring settings, real taper and stable VCELL with positive input. A cell already above target need not discharge immediately. Isolate on unexplained charging above the bound, drift or reset. |
| B. Lower input or charge current only | May reduce heating. Neither lowers final CV. Input limiting can make the battery supplement the load. | Read both limits and observe independent input power, net battery current and peak-load reserve. Stop on depletion, power sag or mismatch. |
| C. 60–80% software hysteresis | Can reduce high-SOC dwell if buck-only actually powers the server. Adds mode transitions, dependence on SOC accuracy and a controller that can freeze in either state. | Model both stuck states and boot transitions. Verify charge-off by net current and stable supply, restart by real charge flow. On uncertainty isolate and shut down. Never blindly force charging back on. |
| D. External smart plug or timer | Avoids register changes. A timer alone cycles the cell without feedback. A locally supervised cutoff can cover pre-kernel hangs. | Observe relay output and cell current with the USB diagnostic cable present. Test stuck-on, network loss, reset defaults and failure to shut down. Preserve independent diagnostics and a separately usable Download supply. |
| E. Monitored cutoff plus A | Possible later addition to A if local isolation becomes available. CV remains denied. Both controls must survive separate failure tests. | Prove each separately, then test loss of Linux control and external supervision. Defer B/C unless measured heat or SOC goals justify them. |

The baseline figures come from the December 18 SK02 run-2 report in the
main checkout at `790ecc7912`. The [integration report](S22PLUS_BASE_V2_DESIGN_H0_2026-12-18.md)
identifies the exact retained guest, power module and observation limits.

**SK02 verification gap.** The retained SK02 meter's `telemetry_core.h` reads
SOCREP, VCELL and CURRENT. Its VCELL scale is 78.125 µV/LSB. Signed current
uses the g0q resistor coefficient 5. The [guest](../../workspace/public/src/platform/soak12h/board_live.inc)
parses the voltage then drops it, and the [ring](../../workspace/public/src/platform/soak12h/meter.h)
has no voltage field. SOC is capped and charge status inferred. A 30 s
ring row can reuse a minute-old gauge sample. The old trace cannot prove
CV, termination or cessation of charging. The new [BV21 guest](../../workspace/public/src/platform/base_v2/battery.inc)
retains one fresh voltage, current, battery temperature, SOC and raw charger
detail per row. The VM uses fixtures. Live qualification still needs
independent instruments, control readback, input-source mode and connector
temperature. The 30-second trend is insufficient for immediate fault response. Agree on calibrated limits and uncertainty
before testing. Compare against independently calibrated battery-side
instrumentation where safely available. A USB power meter alone measures
system input, not battery current.

**Automatic revert and emergency stop.** Require a serviceable cell and
calibrated acceptance band before the single comparison. Stop at the
earlier of the approved trip and 42 °C wired warm onset. Refuse cold or
unknown conditions. On completion, heat, stale signal, inconsistent
readback, overvoltage, unexpected current, loss of control or reset, end
the workload and trigger the reserved automatic return to protected Android.
Verify current, temperature, voltage and resumed protection separately.
Firmware may briefly restore 4.35 V and an early hang can prolong that
exposure. A failed return requires immediate attended power isolation and
safe shutdown. If input cannot be isolated while retaining recovery, do
not start. This procedure cannot by itself establish unattended safety.

**Still missing.** Cell inspection and usable capacity/impedance, calibrated
measurement and cutoff latency, effective charger readback through each
boot mode and negotiated supply, actual input and battery currents at idle
and peak load, thermal response over ambient extremes, hardware protector
behavior, reset/POR persistence and independent cutoff/low-reserve behavior.
No inference of safe 24/7 operation or a numerical failure rate is justified.
