# FYG8 L3 · one MAX77705 charge voltage decrease

18 December 2026 · Galaxy S22+ SM-S906N / g0q / S906NKSS7FYG8 · H0
at `89ce5ce4d3`, contract 166. Offline inspection and arithmetic only.
No device contact, network, new cell data or change to active policy.
See the [revision 171 proposal](#revision-171-proposal) and the
[original review response](#revision-167-review-response) for outstanding
hardware requirements.

## Decision

**Support a narrow denylist exception for one continuously attended comparison.
Hold hardware use.** On the identified wired charger, replacing only the
constant-voltage (CV) field with `0x04` requests 4.20 V. That lowers the
aged Android target by 90 mV or the ordinary FYG8 boot request by
150 mV. Both admitted transitions lower CV. Neither changes current limits
or protection settings. This path has no identified OTP or flash operation
or mechanism for permanent PMIC damage from the intended change alone.
Less time at high cell voltage is a plausible benefit. Actual regulation,
thermal margin and cell condition remain unmeasured.

**A fault can exceed 4.35 V.** One flipped data bit can request 4.36 V.
An OR instead of replacement can request 4.39 V. Even a normal stock
return can request 4.40 V during probe before aging policy takes effect.
Register readback detects many faults after the fact. The first trial needs
a serviceable cell, calibrated independent observation and a demonstrated
way to isolate input fast enough even on a stalled return. These have
not been established. A nominal CV is neither a hard instantaneous limit
nor Samsung's 80% state-of-charge (SOC) protection. No daily, unattended or reset-safe use follows.

The [base v2 design](../operations/S22PLUS_BASE_V2_CAPABILITY.md) and
[charge risk study](S22PLUS_BASE_V2_CHARGE_RISK_H0_2026-12-18.md) chose
the setpoint. The [two Android snapshots](S22PLUS_CHARGE_LIMIT_PERSISTENCE_H0_2026-12-17.md)
reported about 1,586 cycles, ASOC 86% and 4,290/4,220 mV float/recharge.
Those estimates cannot establish impedance, swelling, remaining safe
capacity or a damage probability.

## Evidence and register map

I²C clients below use **seven-bit addresses**. Source abbreviations and line numbers
refer to the following retained files. SHA-256 prefixes distinguish the
copies. Firmware and overlay hashes match the full values in the charge risk
study. No matching MAX77705 silicon datasheet was found in the checked FYG8
inputs or kernel trees. Mainline `Documentation/hwmon/max77705.rst`
names `max77505.pdf` in its link. The constants below come from register
headers, code and exact binaries. They cannot certify absolute ratings,
regulation error, reserved behavior, reset defaults or independent trips.

| Reference | Location and evidence |
| --- | --- |
| Vendor | `/mnt/android-lab-sd/work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel/`. **D** = `include/linux/mfd/max77705-private.h` (`a205dfc0743d`), **M** = `drivers/mfd/maxim/max77705.c` (`523fe8b765f5`). |
| Vendor battery | Under `drivers/battery/`, **C/H** = `charger/max77705_charger/max77705_charger.c` and `.h` (`e21d561c59db`, `69ba28064810`), **F** = `fuelgauge/max77705_fuelgauge/max77705_fuelgauge.c` (`f5529a856323`), **B** = `common/`. |
| Shipped driver | `/mnt/android-lab-sd/extract/ap-fyg8/vboot/rd/lib/modules/max77705_charger.ko`, SHA-256 `7531829f0a3adcab245feedbafbd9a88601b1d797f2337715a1b634bc9d6d588`, matches both columns of the [stock inventory](../module-map/s22plus-fyg8-super/inventory.tsv#L118). Offsets below are module `.text` from `aarch64-linux-gnu-objdump -dr`. Board policy is `ap-fyg8/dtbo/ovl10.dtb` (`79eeb405f8ea`), decoded with `dtc`. |
| Firmware | Re-extracted Chg from `extract/bl-fyg8/uefi.elf` (`e026256bb4e6`), gzip at `0x18a210`, 65,536 bytes at expanded `0x2b26b4`, SHA-256 `cff31e13bde014431b1d84437c79eaaf017c66c8662e5d4d082840e01ad11231`. Chg offsets below refer to this PE. ABL (`b828dffa4ea6`) ordering follows the [earlier boot-path analysis](S22PLUS_BASE_V2_CHARGE_RISK_H0_2026-12-18.md#which-component-decides). |
| Mainline | Under the main checkout's `workspace/private/outputs/`, **U** = `s22plus-performance-h0-20261214/src/`, especially `drivers/power/supply/max77705_charger.c` (`f48557db4025`) and `include/linux/power/max77705_charger.h` (`fd259f85a2f6`). Rechecked `s22plus-bv2-12h-board-1/carrier/Image` (`feb2fb3f88c2`) and its embedded config (`f7e65db3501a`) against [L1](S22PLUS_BASE_V2_L1_H0_2026-12-18.md). GENI I²C and I²C chardev enabled, MAX77705 MFD and charger manager off. |

**Identity.** M 75–96, 1273–1326 and D 49–54 separate top `0x66`,
charger `0x69` (wire write address `0xd2`), gauge `0x36` and MUIC `0x25`.
PMICID1/PMICREV at top `0x00/0x01` must read **`0x15/0x02` in full**.
Samsung calls this MD15 PASS2 and maps it to logical ID 5. Do not compare
the raw revision with 5. U `drivers/mfd/max77705.c` 103–112 instead
requires PASS3 and writes MAINCTRL1. Its field definitions are a useful
cross-check. Its probe cannot qualify this chip.

I re-decoded eight retained FYG8 responses, [USB observation](S22PLUS_MAINLINE_MAX77705_USB_RUN_2026-11-25.md),
route and route timers 1, 2, 4, 5, 6 and 7. Under the main output root,
`s22plus-max77705-*/task-1/operation-0001/io-mainline-evidence/`,
the receipt and stdout hashes matched `result.json`'s `response.sha256`
and `proof.raw_sha256`. The [observer](../../workspace/public/src/mainline/s22plus_canary_h0/max77705_record.py)
and [route](../../workspace/public/src/mainline/s22plus_canary_h0/max77705_route_record.py)
decoders at body offset 352 reproduced each saved MAX77705 object,
including raw ID and revision above. This checks historical chip identity
only. Neither charger address ownership nor live CV or lock follows.

**Field.** D 81–103 gives absolute CNFG_00…12 at `0xb7…0xc3`.
H 211–218 assigns CNFG_04 (`0xbb`) [7:6] to MINVSYS and [5:0] to
CHG_CV_PRM. The nearby `MAX77705_CHG_PRM_MASK = 0x1f` is unused
by the CV setter in C 248–292. The stock update at `0x19a0–0x19a8`
and getter at `0x5248–0x5254` use **`0x3f`**. U MFD private header
85–108 and charger C 24–28 use relative register `0x0b` plus base
`0xb0`. Never send the relative index on the bus. U charger header
86–88, 160–180 confirms both fields. Its C line 557 comments on a
3.6 V MINVSYS default. No per-code system-voltage table was established.
Preserve the exact upper pair even when nonzero.

### All 64 field values

Each entry is the **Samsung getter's nominal mV output** for the hex row
plus column, after masking. This is a complete software decode, including
extrapolations. Only the three bold entries belong to this comparison.

| Base | +0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0x00 | 4000 | 4050 | 4100 | 4150 | **4200** | 4210 | 4220 | 4230 |
| 0x08 | 4240 | 4250 | 4260 | 4270 | 4280 | **4290** | 4300 | 4310 |
| 0x10 | 4320 | 4330 | 4340 | **4350** | 4360 | 4370 | 4380 | 4390 |
| 0x18 | 4400 | 4410 | 4420 | 4430 | 4440 | 4450 | 4460 | 4470 |
| 0x20 | 4480 | 4490 | 4500 | 4500 | 4520 | 4530 | 4540 | 4550 |
| 0x28 | 4560 | 4570 | 4580 | 4590 | 4600 | 4610 | 4620 | 4630 |
| 0x30 | 4640 | 4650 | 4660 | 4670 | 4680 | 4690 | 4700 | 4710 |
| 0x38 | 3800 | 3900 | 4740 | 4750 | 4760 | 4770 | 4780 | 4790 |

* C 248–292, stock `0x18f8–0x19b8`, `0x5248–0x5278` and
  `0x5358–0x5388`, and the Chg setter at `0x3d74–0x3e7c` agree on
  50 mV steps from 4,000 through 4,200 and 10 mV steps above that
  through `0x21`. Vendor argument zero selects `0x13`, distinct from
  **field** zero. Vendor units are mV, U setter input is µV.
* `0x22` is a calculated 4,500. The normal setters skip it and select
  `0x23` for requests ≥4,500. Samsung decodes `0x23` as 4,500. U C
  362–389 computes 4,510 and also computes 4,720/4,730 for `0x38/39`.
  Samsung and Chg explicitly encode **3,800/3,900** at those two codes.
  An integer “greater than 4” test could raise a depleted-cell target.
* Treat `0x22`, `0x24–37` and `0x3a–3f` as unqualified. Their
  arithmetic outputs do not establish hardware support or a clamp.
  42 of 64 Samsung results exceed 4,350. The vendor setter
  explicitly requests up to 4,500. **Neither 4,500 nor 4,790 is a proven
  silicon maximum.** No inference about a safe cell rating follows.

### Protection and fault bounds

CHGPROT is **CNFG_06 (`0xbd`) [3:2]**, mask `0x0c`. Only `11b`
is treated as unlocked. C 86–117 and stock `0x2de4–0x2e50` read,
extract and compare to 3. On other values Samsung attempts an unlock,
waits 20 ms and can repeat up to ten times or reinitialize. C 915–927
and stock `0x1734–0x1754` combine unlock with LX slope (`0x6c`).
U header 96–100, 171–172 and C 501–509 separate those fields.
Chg `0x3bec → 0x4774–0x47ac` requests `old | 0x0c` before initialization.
It later clears bit 4 at `0x3c48–0x3c68`. This makes an already open
field plausible. The sources do not prove lock lifetime or which writes
a locked part ignores. Treat 0, 1, 2 and read errors as refusal. **No
unlock, relock, watchdog kick, lock test by writing or broad init.**

| Fault boundary | Consequence |
| --- | --- |
| Correct destination and replacement | Across 256 old bytes only eight pass the field allowlist before binding the exact old byte. Possible outputs are `04/44/84/c4` hex, all with CV 4,200 and the same MINVSYS as before. No admitted output raises CV. |
| Data bit corruption | Flipping bits 0…5 of `0x04` gives `05,06,00,0c,14,24`. Bit 4 alone requests **4,360**. Bit 5 enters unknown territory. Bits 6 or 7 change MINVSYS even if CV reads correctly. |
| Wrong mask or shift | `0x13 OR 0x04 = 0x17` requests **4,390**. Arbitrary mixtures of old and requested field bits peak at 4,390 from `13` or 4,290 from `0d`. This bounds a mask bug, without assuming the IC latches a torn byte. Shifting `04` left twice requests `10` (4,320), above the aged target. A blind whole-byte `04` can change the system floor and destabilize power. |
| Wrong register | One register-bit flip can give `ba,b9,bf,b3,ab,9b,fb,3b`. `ba` changes top-off, time, auto-ship and tracking fields. A low six-bit value of 4 means a 350 mA threshold and timer code zero there. `b9` gives a 200 mA CC code and changes OTG-limit bits if different. `bf` touches switching frequency. `b3` is status. Do not assume writes to status or undocumented locations are harmless. |
| Other addressing or length bugs | An offset of +1 or an unintended auto-increment into the next register can hit `bc`, battery-to-system overcurrent and UNO limits. Code 4 has no listed OCP mapping in H. `bd` can alter lock, AICL, slope or fault timing. `b7/b8` affect power mode, watchdog, timer, restart and prequalification. `be` includes gauge source and ship mode. `c0–c3` affect input limits, bypass voltage and input selection. A wrong client invalidates the entire bound. At **gauge** `0x36:0xbb` the same index is 16-bit CONFIG2 (D 161, F 1240–1245). A stray byte has unknown effects. |

Field and neighbor evidence comes from H 119–291, C 447–476, 633–651,
694–722 and 750–770. The comparison excludes all such writes.
Wrong-register faults can leave the original high CV in force while
defeating another limit. A correct later CV read cannot rule them out.

## What persists and what can cause permanent harm

**The setting is operationally non-persistent on a successful normal
reinitialization. Reset alone is not a revert.** The stock paths issue
new CV writes. Static evidence cannot show that a particular transfer
succeeded or how long each intermediate state lasted.

| State | Evidence and residual exposure |
| --- | --- |
| Linux running or hung | With the same powered IC, no other writer and no reset, the last setting may remain in force indefinitely. Lowering CV should bring taper forward. It does not actively discharge an already high cell, cap current in the preceding constant-current (CC) phase or turn off the charger. Chg `0x3ce8–0x3cec` requests watchdog disable. A Gunyah bite targets a handset reset. Neither mechanism proves a charger fallback. Cable changes, autonomous behavior and PMIC POR defaults or retention are unverified. |
| AP reset, panic, charger-mode boot or early wait | The vendor orderly shutdown (C 2765–2794) changes mode and input limits without restoring CV. A bite may skip it. Chg `0x3bc8–0x3d00` requests top-off `0x99`, clears prequalification on the successful read path and, unless bypassed, compares VCELL with 3,100 mV. At `0x3c2c–0x3c44` it sends a **full byte** `0x13` at or above that threshold or `0x38` below. It then requests buck and charging. A failed boot, low-power wait, power-off charging or reset loop can outlast Linux supervision. A spent permit never reapplies L3. |
| Download | LinuxLoader's charger call precedes mode choice on the studied path. Allow for 4.35 V already in Download. Odin's final settings and wait behavior remain unknown. Chg `0x5030–0x506c` requests 500 mA and 4.20 V on **upload**, a different path. Never extend a Download hold to collect evidence. |
| Original Android BOOT | C 2296–2312, 2478–2485, 905–975 and stock `0xbd0 → 0x16d8` show DT parse and charger initialization, including the masked CV write. Overlay 10's `battery,chg_float_voltage = 0x1130` is **4,400 mV** (`0x18`). The 4,200 fallback is for a missing property. The probe can temporarily request more than either 4.35 V or the aged vote. The voltage actually reached is unknown. Normal vendor init also enables the charger watchdog (C 1008–1019). |
| Android votes settle | B `sec_battery.c` 632–642, 1929–2041, 7752–7753 sets up minimum FV voting. The final age row starts at 1,000 cycles, float 4,290, recharge 4,220. Missing cycle data or temperature below 5 °C can defer age selection. See also B `sec_battery_sysfs.c` 2601–2613. Through B `sec_direct_charger.c` 527–544, 596–600 the ordinary vote reaches the main charger (C 1583–1593, 1674–1678, stock `0x5be0–0x5bf8`). Other votes or pass-through may change the outcome. Never assume age policy at probe time. |

**Gauge and thermal coupling.** Overlay 10 routes `sec-direct-charger`
to MAX77705 as main and PCA9481 as direct charger. L3 cannot constrain
another charge path. The gauge estimates SOC, voltage and signed net
cell current, separate from the charger loop. Samsung can also update
full criteria and gauge FULLSOCTHR (B `sec_battery.c` 1946–1968,
F 2207–2230). L3 leaves these alone. Earlier taper may leave SOC below
100%, alter apparent capacity or prevent an expected full/learning event.
Aging, shunt error and changed load complicate that interpretation.
The 80% policy votes charging off with a usual two-point release difference
(B `sb_full_soc.c` 51, 469–519). A lower CV implements none of this.

Overlay 10's wired zone transitions are 0, 5, 15, 18, 42 and 50 °C.
B `sec_battery_thermal.c` 1191–1374 can reduce current, change top-off
and float, inhibit charging or turn the buck off. Its 4,200 mV warm
input is paired with other votes including 1,550 mA wired warm current.
BV21 lacks that loop. A 45 °C software stop, CPU sensors and an early
firmware check do not protect a hot connector, a cold cell or an
unobserved pack hot spot. IC die and pack trips, their independence and
their response times have no demonstrated safety credit here.

| Failure class | Damage assessment and disposition |
| --- | --- |
| Refused identity, locked field, out-of-scope starting code or failure before intent | No new charger mutation. End the trial. The original high float can still age the cell during a delay. |
| Ignored write, stale echo, early termination, lower effective capacity or ordinary brownout | Usually recoverable service loss if caught promptly. An apparent success while charging continues at high voltage can accelerate irreversible aging. Prolonged depletion or repeated restart can damage the cell. A reset can lose volatile evidence. |
| High or unknown CV, excessive current, bypass, lost termination or uncontrolled recharge | Possible permanent capacity loss, swelling, venting and thermal injury. A wrong value may remain through a hang. Readback cannot undo delivered energy. Isolate power on uncertainty. |
| Wrong mode, overcurrent protection, input selection, switching or system rail setting | Brownout or latch-off may clear with proper reinitialization. Excess dissipation, reverse power or operation outside component limits can permanently damage the PMIC, power path or connector. There is no verified bound for a wrong slave. |
| Aged high-resistance cell, heat, charging when cold, stalled sensing or failed return | Even correct CV leaves resistive heating during CC and possible cold-charge damage. A swollen or internally damaged pack may remain hazardous after isolation. Stop use and obtain qualified service. No reboot or software recovery repairs physical damage. |

## One-shot implementation specification

Proposed **BV2-CV1**, a separate RAM comparison on the same PC USB
source. The current L0 meter is read-only. This design supplies no
writer, new observer permission, qualification or dispatch.

1. **Before departure**, document physical pack inspection and a qualified
   serviceability decision for this load and supply. Refuse swelling,
   suspected damage, unresolved condition or inadequate measured reserve
   for isolated recovery and shutdown. Verify the supply and exclude other feeds.
   Bind one unchanged load, cable, source mode, exact image, expected control
   bytes, ADC calibration, independent measurement limits and emergency
   isolation. Prove isolation also removes backfeed, with safe access to
   recovery. Refuse if any are missing. Keep the common attended F1
   preflight, healthy predecessor, debug level LOW, hash-verified rollback,
   usable physical Download and reserved automatic original-A owner.
2. **Establish sole ownership.** Require live same-boot permit, panel
   completion, healthy watchdog, guardian, independent diagnostics and
   remaining budget. Use one fixed kernel consumer on
   `/soc@0/geniqup@9c0000/i2c@994000`, `qcom,geni-i2c`, parent
   `994000.i2c`. Finish the separate USB route transaction first. Integrate
   the meter into the same owner. Claim the three clients, exclude raw
   I²C access, other drivers and any competing writer. Dummy clients alone
   cannot exclude `I2C_RDWR` (U `drivers/i2c/i2c-dev.c` 409–467).
   Refuse an alias, occupied client, unexpected adapter, unsupported
   transfer or possible retry. No scan or user-selected address, command
   or value.
3. **Baseline.** Read the exact identity above and the existing gauge and
   temperature channels. Read only fixed charger status `0xb2–0xb5`
   (INT_OK, DETAILS_00…02) and configuration `0xb7–0xc3`, individually
   and uncached. Skip interrupt latches. Require the bound healthy wired
   pattern, valid CHGIN (`b3[6:5]=3`), no WCIN supply, normal battery
   (`b4[6:4]=3`), CC (`b4[3:0]=1`), buck + charge (`b7[3:0]=5`),
   no fault, no direct/bypass path and independent positive current.
   See H 77–116, 148–164, C 145–175, 295–339, 1317–1338.
   Prequalify the full configuration on the same wiring, including
   current, termination, timers, input, watchdog, AICL and OCP.
   Reject unknown bits or control drift. Accept only the
   preselected complete `old` byte whose low six bits are `13` or `0d`
   hex. Reject every other code, including `04`, `38`, `39` and `18`.
4. **Consume once.** Save the raw baseline privately. Durably journal and
   spend the unique, boot-bound attempt before allowing the guest to act.
   A local single-use guard must cover re-entry. Under exclusive bus lock
   recheck identity, supply, current, VCELL, thermal and control predicates,
   deadlines and authority. Read `0xbd` and finally `0xbb` afresh.
   Require `(bd & 0x0c) == 0x0c` and exact old byte equality. Refuse
   on any difference. Do not unlock. No later start after a refusal.
5. **One transaction.** Compute `new = (old & 0xc0) | 0x04`. Independently
   require `((new ^ old) & 0xc0) == 0` and `(new & 0x3f) == 4`.
   Submit one ordinary seven-bit I²C write to `0x69`, exactly two
   bytes `[0xbb, new]`, then STOP.
   No word write, block operation, extra byte or second message. Require
   exactly one completed message. Any short result, NACK, timeout,
   arbitration loss or ambiguous completion consumes the attempt.
6. **Verify immediately.** On completed transfer, still under lock, issue
   an independent `0xbb` selector and repeated-start one-byte read from
   `0x69`. Require two completed messages and **whole byte == new**.
   Re-read `0xbd`, all other configuration bytes and identity. Require
   byte equality to baseline outside CV. Recheck status against admissible
   transitions. For this comparison accept only CC, CV, end-of-charge
   and done (1–4) with healthy battery and input. In particular, `0x0b`
   indicates watchdog expiry (C 213–225). Release the lock, retain
   exclusive ownership and repeat bounded fresh checks throughout.
   Save raw values, times, counts and first failure before interpretation.
   Status may change during taper. Configuration drift is a stop.
7. **Stop and restore.** On failure, mismatch, uncertain effect, loss of
   supervision, reset, operator stop or deadline, end experimental work.
   No retry, compensating higher write, re-arm, mode toggle or extra
   diagnostic transaction after a bus fault. On danger, safety trip,
   mismatch, uncertain write, lost data or supervision, stalled Download
   or failed Android return, immediately isolate every charging feed.
   Isolation and safe shutdown override starting or continuing automatic
   recovery. When safe, proceed immediately with the reserved Download
   and original-A return or the same owner's unspent physical fallback.
   Keep isolated inputs isolated. Never reconnect or re-energize automatically
   or replay an uncertain transfer.

**One call can retry.** M 81, 420–458 retries SMBus operations. Chg
`0x46d8–0x4758` can also loop. Do not reuse either helper. U
`drivers/i2c/i2c-core-base.c` 2253–2300 retries `-EAGAIN` up to the
adapter limit even in `__i2c_transfer`. GENI maps arbitration loss to
that error (`drivers/i2c/busses/i2c-qcom-geni.c` 145, 910–972).
`i2c-dev.c` 483–487 can change the limit. Require zero retries, no
concurrent setter and verified single dispatch through the selected
controller path. Do not change the shared adapter setting to pass.
Use the already-locked transfer primitive inside the lock. Prove the
failure paths with a bus model before proposing deployment.

## Attended comparison and acceptance

**Proposed limits for the first comparison.** Use at most **300 s** from
the first baseline sample, separate from startup and the reserved return.
This borrows the short [BV21 integration](S22PLUS_BASE_V2_INTEGRATION_H0_2026-12-18.md)
window. The time limit bounds exposure and may yield no proof. Require
the entire battery temperature uncertainty interval inside **[18,42) °C**
throughout, based on the wired normal zone, and apply tighter approved
limits. The cell's actual limits still need verification.

* Bind calibrated uncertainty, clock skew, freshness, slew and absolute
  trip limits for **each** signal before admission. Measure independent
  battery-side voltage and signed current, cell and connector temperature,
  plus input voltage/current and supply mode. A USB meter cannot measure
  net cell flow. Verify current polarity, offset, lag and cross-channel
  agreement. Refuse if safe battery-side instrumentation is unavailable.
  No improvised pack access. Do not count a relay or smart plug as present.
* Keep this independent monitor and cutoff active from before departure
  through verified return. Pretest on a safe model with Linux, host link
  or power control stalled. For each rising hazard require
  `trip + uncertainty + worst rise during detection and isolation < qualified limit`.
  Include sample interval, sensor lag and actual cutoff time. Apply the
  converse to cold and reserve limits. A step fault faster than the
  observer requires independently demonstrated protection. Missing
  bounds, an unisolatable USB feed or a return that requires unsafe
  reconnection block the trial.
* Keep the existing [meter producer](../../workspace/public/src/platform/base_v2/battery.py)
  and [BV21 conversions](../../workspace/public/src/platform/base_v2/battery.inc).
  The hash-matched donor in `s22plus-v2-soak12h-board-20261217/inputs/long/meter/`
  uses `pc_service_power.c` 34–124 and `telemetry_core.h` for top
  identity and little-endian gauge words. SOCREP `06` is capped at 100%
  after division by 256. VCELL `09` is 78.125 µV/count and CURRENT
  `0a` is signed 16-bit × 781.25 µA/count for overlay coefficient 5
  (F 180–204, 602–643). Retain ADC7 board temperature in m°C, raw
  `0xb4`, raw gauge words and acquisition times. BV21 retains converted
  gauge values. L3 needs separate raw capture.
* Take fresh 30 s BV21 rows, acquisition ≤3 s, row age <5 s, existing
  35 s safety freshness limit. Compare synchronized raw data at baseline
  0, 30 and 60 s. Require stable load, healthy CC, net current above
  uncertainty and starting voltage close enough to approach CV but
  strictly below 4.20 V including uncertainty and recovery margin.
  No forced discharge or raising a lower target. Attempt once after
  the third row. Check immediately and at each post row (90…270 s),
  with an independently qualified faster safety cadence throughout.
  End by 300 s or earlier on trip or sufficient evidence. Never wait
  for a ring pull to react. Retain same-boot authenticated evidence
  off the phone with a bounded final pull that cannot delay recovery.

**Keep three results separate.**

1. **Register change** requires the one completed transfer, exact immediate
   and sustained readback and unchanged controls above. On any missing
   read or disagreement, record failure or uncertainty. A bus ACK or a
   stale echo cannot pass.
2. **Effective cap** additionally requires a measured CC-to-CV transition
   (`b4[3:0]` from 1 to 2) and taper under unchanged, adequate wired
   input and stable load. Require at least three consecutive fresh post
   rows spanning ≥60 s in regulation, with independent traces agreeing.
   Prebind a voltage tolerance `T` from regulation and metrology evidence.
   Require `abs(Vcell − 4200 mV) + voltage uncertainty ≤ T` and
   `2T < 90 mV` to separate equal-width bands from the nearest admitted
   starting target. Require a drop in net positive cell current exceeding
   combined uncertainty from CC to late CV, without input starvation,
   thermal throttling, voltage overshoot beyond the approved band or
   oscillation. Record EOC/done (3/4) and any recharge if observed.
   Without the required regulation data record **NO_PROOF**, even
   with a stable register or a full indication. Do not
   extend the trial. Termination, full-cycle hysteresis and long-term
   protection remain separate questions.
3. **Protected return** requires the original owner’s seven fresh rooted
   captures, changed boot, required hashes and durable
   `ANDROID_CLOSED_HEALTHY`, plus separately approved read-only evidence
   of restored aging/protection policy, effective CV, safe current,
   voltage and temperatures. Compare with the protected preflight state.
   B `sec_battery_sysfs.c` 749–766 requests constant charge voltage and
   reports a policy recharge threshold. The MAX getter (C 276–292)
   ignores read errors. A displayed pair alone cannot prove restoration.
   C 295–364 can even kick a watchdog or change mode on a health query.
   Qualify the exact observation path for side effects and error reporting
   first. Never access raw I²C behind a bound Android driver. Missing
   protection evidence leaves that result open even after OS recovery.

Overall success requires all three with no fault stop, gap or unexplained
change. An isolated supply, a healthy Android boot and an earlier
voltage trace each answer different questions.

## Reproducible H0 checks and remaining work

This exhaustive arithmetic check models the Samsung getter, the two
field predicates and full-byte comparison. It makes no hardware calls.

```python
def mv(c):
    linear = 4000 + 50*c if c <= 4 else 4160 + 10*c
    return {0x23: 4500, 0x38: 3800, 0x39: 3900}.get(c, linear)

starts = [x for x in range(256) if (x & 0x3f) in (0x13, 0x0d)]
open_bytes = [x for x in range(256) if (x & 0x0c) == 0x0c]
assert len(starts) == 8 and len(open_bytes) == 64
assert sum(mv(c) > 4350 for c in range(64)) == 42
for old in starts:
    new = (old & 0xc0) | 4
    assert ((old ^ new) & 0xc0) == 0
    assert mv(new & 63) == 4200 < mv(old & 63)
    matches = [r for r in range(256) if (r & 63) == 4 and (r & 192) == (old & 192)]
    assert matches == [new]
    mix = [(old & m) | (4 & ~m) for m in range(64)]
    assert max(map(mv, mix)) == (4390 if (old & 63) == 0x13 else 4290)
assert [mv(4 ^ (1 << i)) for i in range(6)] == [4210, 4220, 4000, 4280, 4360, 4520]
```

Checks passed on the host. The 8 × 64 pairs above precede exact-byte
binding, identity, live checks and the permit. No hardware fault coverage
is claimed. The [past-failure checklist](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md)
ABI and semantic checks here cover field selection, identity, units and
the limits of the getter. L3 wire, journal, return and physical behavior
remain unconfirmed. No new executable or image was built.

**Superseded first draft** under this worktree,
`workspace/private/outputs/s22plus-l3-charge-h0-20261218/s22plus-l3-charge-cap.patch`,
SHA-256 `0f5ad3d861354f5d83856797af8942b7d961e67d1644c04f10b99dae1e4954a9`.
It projects revision 167 from 166. The only exception is BV2-CV1.
The patch updates the capability, common incorporation, root pin and target
together. Strict `git apply --check`, a private forward and reverse
application, changed links and both projected SHA-256 bindings passed.
L0, L1, L2 and L4 bodies and the SESSION denylist remain unchanged.
The draft registers no operation and cannot rebind an existing owner.
The first independent review returned **HOLD** on findings 2–4.

## Revision 171 proposal

21 December 2026 · [L3 draft for revision 171](../operations/S22PLUS_L3_CHARGE_CAP_REV171_PROPOSAL.patch)
· SHA-256 `a7b6d2e2ed21d91295584c52bbd24fc259ddab74ac534082897255653946a431`.

Revision 169 went to BV2-30M. In a private copy of main at `6c26602f25`,
the early ACM fix `activation-rev170.patch` (SHA-256
`8d06c807d47ad2894b1d5aaa5af00af96c8b7c4092112066b03dc1c77bf3d067`)
reproduced all four supplied revision 170 files byte for byte.
The L3 proposal supersedes 170 and preserves its FSA4480 conditions.
No live contract changed and no operation is registered.

The projected capability has SHA-256
`f5ce2fac293b32767a457031d1255b4f3052161c86f1afc4ad2f0d63e8d38c4d`.
The projected root pins the details at
`be4b93ee7cd528efab3e529283b1c71d2f223b6b1f39edbad547eafbd6396aad`.
Both patches passed strict forward and reverse application and restored
the exact inputs. The L3 section and target denylist exception match
the reviewed proposal byte for byte. BV2-CV1 inherits neither BV2-30M
nor BV2-12H permissions.
L0, L1, L2, L4 and the SESSION denylist are unchanged.

**Independent local OpenAI review · PASS_GO for the draft only.**
The reviewer verified both pins and found no blocker for permanent
damage, loss of both recovery paths, scope departure, pin mismatch
or internal contradiction. The review covers this projection on the
specified revision 170 base and grants no adoption or device authority.

## Superseded revision 169 proposal

19 December 2026 · Original L3 draft at `68336ed2c0`
· SHA-256 `e7439c69723746badbab7b09c9819f3b9ac11a59ebfe2fdfeaeb3454d692d358`.

Revision 167 went to the BV2-12H successor at `ecf506a3ea`. The ACM
successor reserves revision 168. In a scratch copy of main at `df7bec633f`,
`activation-rev168.patch` reproduced all three supplied projections byte
for byte. The L3 draft then applied cleanly. Both patches passed strict
whitespace checks and reversed to their exact inputs.

The projected revision 169 capability has SHA-256
`8c931e3967f8db6aebbae982f4f498cecac30358e2f5a8b0b8518594abcd772b`.
The root pins the projected details at
`6ad70adf2c010f4ba0c32a3956126b3b1c315b459c725eb81408548157a0eeb9`.

**Independent renumbering review · PASS_GO.** The `oai` review covered
only the revision change and preservation of r2. The L3 section and
target contract match r2 byte for byte. L0, L1, L2 and L4 match the ACM
projection. The proposal remains unapplied and grants no device authority.

## Revision 167 review response

19 December 2026 · The original r2 draft at `3d25e0c6e3` targeted
revision 166 at `a8987a039a`. Its patch SHA-256 was
`0460e688650b451eea1312b22a5c17db3063a0389b787fc0f3324088cf2593dd`.
The original patch and `oai-review-rev167-r1.md` remain in the private
directory above. Only the operator may apply a contract change. This
proposal remains unapplied and creates no authority to run BV2-CV1.

**Independent confirmation — PASS_GO for this draft only.** The reviewer
found blockers 2–4 resolved and no remaining blocker for permanent damage,
loss of both recoveries, scope departure, pin mismatch or internal
contradiction. The reviewer independently verified both pins from the
complete projected files. The private record `oai-review-rev167-r2.md`
in the same directory has SHA-256
`78be03e4f0fabed7181da2ff1c0bffed7eaa2030aa41ae8cbc2fc712b466759a`.

| Finding | Resolution in the revised draft |
| --- | --- |
| 1 · Scope | Retained the single volatile decrease from the bound `0x13` or `0x0d` field to `0x04`, preserving MINVSYS. No unlock, compensating write, repeat or SESSION transfer. |
| 2 · Containment | L3 admission requires qualified absolute limits and the strict trip inequality above, including uncertainty and the full sampling-to-isolation delay. Demonstrate containment for `0x14`, `0x24`, OR, MINVSYS and misaddressed writes, with independent protection against faster faults. Any unknown bound or unproved containment blocks departure. |
| 3 · Cell | Require a documented physical inspection, qualified disposition and measured reserve. Swelling, suspected damage, uncertainty or insufficient reserve rules out the trial regardless of cycles or ASOC. |
| 4 · Recovery | Common F1 and L3 give isolation and safe shutdown priority even during automatic return. Prove all-feed cutoff including backfeed and isolated same-owner recovery on the fixed data connection through stalls or failed return. No automatic reconnection, re-energization, replay or deadline extension. |
| 5 · Wire | Independently check the replacement byte. Require one completed two-byte write ending in STOP and two completed messages for uncached readback. Exclude competing access, retries, retry-policy changes and diagnostics after a bus fault. |
| 6 · Qualification | Require offline bus-model and V2 VM fault injection before registration. As the reviewer noted, distinguish read selectors from configuration writes and count the attempted write even if its ACK is lost. |
| 7 · Acceptance | Bind independent cell measurements, three CC baselines, sustained CC-to-CV evidence, uncertainty-adjusted taper and voltage tolerance. Report register, regulation and protected return separately. Missing regulation or taper yields `NO_PROOF`. |
| 8 · Reset | Retain containment during return. Firmware may request 4.35 V and Android probe 4.40 V. Neither request authorizes an experimental restore write. |
| 9 · Pins | Recomputed both SHA-256 bindings from complete projected files and checked the links and patch against the unchanged revision 166 inputs. |

The projected details pin the base v2 capability at
`43041979deedf54a027f124a40a21a2d0439f0cab9ab54460a77c251d1db57c7`.
The projected root pins the details at
`518bca83f5bee8cec7e9b2d885ff5b6ce1f05841736e4acf88f48d8b5d40a7a3`.
Strict `git apply --check --whitespace=error-all` passed. The L0, L1, L2
and L4 bodies and SESSION denylist are unchanged.

**Hardware still unqualified.** The operator needs a qualified pack
assessment, calibrated independent battery-side voltage and signed-current
measurement, cell and connector temperature sensors, and input voltage,
current and mode monitoring. A USB meter alone cannot establish net cell
current. The cutoff must demonstrably isolate every feed including
backfeed within the measured safety budget, with independent protection
for faster faults. Isolated Download, original-A recovery and health
checks on the same connection remain unproved. No instrument, protection
rating or response time is assumed.

**Remaining implementation work.** Establish exact control bytes
and lock state through a separately authorized bounded observer. Build
and review the one-shot owner, raw evidence and return verification.
In V2, model wrong chip/revision, all starting and protection values,
competing claims, byte corruption, lost ACK, hidden retries, stale data,
unexpected current, thermal trips, reset at each intent boundary and a
stalled return. Require zero writes on refusal, at most one on every
other path and no replay after restart. Requalify the exact image,
archive, safety checks, observer and recovery before separate registration
and fresh attended approval. The [current classifier](../../workspace/public/src/scripts/revalidation/s22plus_autonomous_cycle_v1.py#L200)
still marks PMIC power for independent review. No existing soak, session,
grant, VM success or draft patch admits this effect.
