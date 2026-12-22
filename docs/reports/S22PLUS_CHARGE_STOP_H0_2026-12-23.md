# FYG8 software charge stop · 23 December 2026

Galaxy S22+ SM-S906N / g0q / S906NKSS7FYG8, H0 follow-up to `ac6c661ffc`.
**Confirmed in software.** On the simple wired path Samsung uses mode 5
for buck plus charge and mode 4 for buck alone. The transition changes
only bit 0. **Unknown on this handset.** How much power reaches the
system, whether net battery charge stops and whether input alone carries
peak load all require measurement. Buck enabled does not guarantee
battery isolation. This experiment supersedes the CV idea for this
worktree only. The live L3 exception covers a voltage decrease and
does not cover either mode change. No device access or live policy change.

## First attended comparison · proposed, no authority

Use the phone's gauge, temperature sensors and existing thermal stops
on the same wired PC input with steady light service load. Keep the
operator present. Stock Samsung code uses the same two modes. The
experiment changes only the charge bit and leaves the voltage and
current settings alone. External calibrated meters, a separate pack
inspection and an all-feed isolation setup are not prerequisites for
this proposed comparison. This does not amend any live contract.

**Start at 40–75%.** If already in range, no deliberate discharge is
needed. Otherwise use stock Android normally off power until just
below 75%, or charge normally if below 40%. Aim a little below the top
edge to allow for startup and the difference between Android's display
and raw gauge SOC. Avoid forced discharge. If starting full or tapering,
current may already be near zero and the comparison proves nothing.

| Seconds from service start | Expected evidence and action |
| --- | --- |
| 0 and 30 | Both gauge samples in range, wired input valid, mode 5, constant-current detail 1 and positive net battery current. After the second sample request 4 once and check full readback. |
| 60 through 900 | Mode 4, detail 0x38 and service still responding. Expect near-zero or slightly negative net current. After the 900 s measurement request 5 once and check readback. |
| 930, 960, 990 | Look for positive current in at least one of these three fresh rows. The 900 s row predates re-enable. No positive row by 990 s gives INCONCLUSIVE and ends the trial. |
| Remainder through 1,800 | Continue observing after recovery, then return to the original Android image via the attended owner. Verify health and stock charging behavior. |

Every 30 s retain elapsed time, old/requested/confirmed mode, charger
detail, input status, signed battery current, cell voltage, SOC and
battery, CPU and available skin temperatures. **Stop immediately** on
invalid input, unexpected mode or idle detail, failed or uncertain I/O,
lost supervision, stale data, battery outside [18,42) °C, CPU peak
≥70 °C or trial SOC ≥80%. In mode 4 also stop on **three consecutive**
rows below −300 mA or three above +30 mA. The two counts are independent.
Equality, a change of direction or leaving mode 4 resets the respective
count. Three samples span 60 s. A fault on the third sample suppresses
even a scheduled resume. On failure use the existing return owner.
Never retry or force a restore write. Reboot alone cannot verify charging.

The measurement is a positive → near-zero → positive change on the
phone's own gauge. The resume check uses strictly positive current,
including small values inside the possible offset band. Interpret a
marginal signal cautiously. Neither a readback nor a healthy station
verdict proves a meaningful current change. This cannot establish
absolute calibration, input-only power under load, battery isolation,
independent thermal protection or behavior during a hang.

### Why the window and current limits

**Retained FYG8 model.** Overlay 10, cable-info/current_group_12,
maps type 4 (USB in include/dt-bindings/battery/sec-battery.h) to
475 mA input and 550 mA charge settings. These are Android requests.
The actual bootloader choice and net battery current can differ.
Samsung's drivers/battery/common/sec_battery_ttf.c lines 31–66 use
the first battery,cv_data row at or below the estimated charge current,
falling back to the last row. Overlay 10 spans 3,063 mA at 85% to
660 mA at 100%. At 475–550 mA the estimator falls back to 100%.
At 900 mA it selects 831 mA at 96%. **Inferred**, 75% is well
inside the modeled constant-current region. At 550 mA for the 930 s
charge-enabled portion, 142 mAh is about 3.7 points of the 3,877 mAh
time-to-full model capacity. Actual capacity, negotiated current,
load and SOC scaling vary. The two live baseline checks and the 80%
trial stop take precedence over this estimate.

**Measured historical comparison.** Recombined overlapping USB tails
from the two December 19 12-hour BV21 runs (ordinary run 2 and ACM
run 1). At 0x34, charge done, both medians were zero. Of 2,768 such
samples, 2,730 were within ±30 mA. The 21 excursions above +30 mA
were isolated within that state. The most negative reading was
−42.968 mA. In contrast, 0x33 top-off medians were +66.406 and
+59.765 mA. The earlier PC thirty-minute series showed +342.968 mA
falling to +86.718 mA at near-full SOC. No mode-4 trace at 75% was
available. The chosen +30 mA allowance tolerates most observed scatter.
A sustained −300 mA deficit is about seven times the largest observed
negative excursion and comparable in magnitude to active USB charging.
These are experimental stop criteria, not calibrated error or safety
limits. The asymmetric thresholds deliberately tolerate some battery
supplementation.

## Measured from retained files

Paths and offsets use the [L3 source map](S22PLUS_L3_CHARGE_CAP_H0_2026-12-18.md#evidence-and-register-map).
Module offsets are in .text. Firmware offsets are relative to the extracted
Chg PE. Rechecked the following locally.

* DTBO overlay 10 (`79eeb405f8ea`) has MAX77705 at 0x66, gauge resistor
  coefficient 5 and sec-direct-charger routing to MAX77705 main and
  PCA9481 direct. Stock `mfd_max77705.ko` (`26f238730604`) creates
  dummy clients at 0x25, **0x69** and 0x36 at 0x2518–2544.
  Samsung MFD source line 77 gives 0xd2 shifted right once. Send the
  seven-bit charger address 0x69, distinct from the top, MUIC and gauge.
* Samsung private header lines 83–94 and upstream MFD header 85–99
  give **CHG_CNFG_00 = 0xb7** (base 0xb0 plus 7). Both charger headers
  assign MODE[3:0] with CHG at 0, OTG/UNO at 1, BUCK at 2 and BOOST
  at 3. WDTEN is bit 4. No meaning for 7:5 established. Samsung header
  148–164 lists combinations, including other charging modes. Do not
  treat bit 0 as a general enable across that table.
* Samsung charger C 1439–1459 and 1558–1561 map charging off from 5
  to 4 and charging from 4 to 5. Buck-off is a separate request.
  In `max77705_charger.ko` (`7531829f0a3a`), the jump table at
  .rodata+6 dispatches modes 4/5 to 0x3a9c/0x3ac8. Request 3 from
  mode 4 reaches 0x3c28 (5). Request 1 from mode 5 dispatches via
  .rodata+0x24 to 0x3ce4 (4). The masked update at 0x3d64–6c uses
  0xb7 and 0x0f. The request numbers match sec_charging_common.h
  241–245. Stock shutdown also writes 4, then changes input settings
  (C 2765–2795). This implementation never executes that sequence.
* **CHGPROT = 0xbd[3:2]**. Stock 0x2de4–2e50 compares against 3,
  consistent with vendor C 86–117 and upstream charger header 100/171.
  The other values all refuse. No unlock, kick (0xbd[1:0]), probe
  write or retry. Stock normal init enables WDTEN at 0x1a7c–88.
  Samsung treats detail 0x0b as watchdog expiry.
* Upstream `drivers/power/supply/max77705_charger.c` (`f48557db4025`,
  identical in both inspected trees) requests mode 5 in init and clears
  WDTEN, but also changes protection, timer, prequalification, limits,
  overcurrent, top-off, CV and input settings (501–579). Its ordinary
  enable helper instead uses CNFG_09[7] next to the input limit (109,
  121 and header 174–175). That helper does not implement Samsung's
  mode switch. The retained ACM Image (`ac4f605ad97d`) and config
  (`97274b74568f`) stay unchanged, with MFD_MAX77705 and
  CHARGER_MANAGER disabled and I2C_CHARDEV enabled.
* Re-extracted FYG8 Chg (`cff31e13bde0`). At 0x3bec → 0x4774 it
  requests old 0xbd OR 0x0c. The later 0x3c48–68 masks off bit 4
  there. At 0x3cdc–3cfc it writes **full 0x04** to 0xb7, requests
  watchdog disable (0x4220), then requests buck and charge (0x3d10,
  0x4a4c, 0x4950). The latter updates bit 0. Cable handling at
  0x40f8 → 0x41a0–41d4 can request both again for nonzero cable type.
  There are bypass flags, conditional reads and a separate 0x41ec
  path writing 4. **Inferred normal wired handoff** is 0x05, watchdog
  off and protection open. No live final byte, full 0xbd value, lock
  lifetime or success of a particular firmware transfer was established.
* Recombined the overlapping saved BV21 USB tails from
  `s22plus-bv2-12h-attended-h0-20261219-2`, checking duplicate rows
  for equality. Across 1,441 unique rows, SOC was 99–100%, voltage
  4,329,375–4,340,000 µV and signed current −38,281 to +111,718 µA.
  CHG_DETAILS_01 was 0x33 (58) or 0x34 (1,383). Both mean full.
  These rows do not contain 0xb7 or 0xbd. The [earlier Android
  snapshots](S22PLUS_CHARGE_LIMIT_PERSISTENCE_H0_2026-12-17.md)
  likewise cannot isolate the effect of this single bit.

## Expected behavior and limits

The following are **inferences** assuming successful writes, a powered
IC, unchanged controls and no competing path. No silicon reset or
reattach guarantee was found.

| Situation | Last mode 4 | Last mode 5 |
| --- | --- | --- |
| Adequate wired input | Buck can carry load. Expect little net cell current or discharge under deficit. | Charge permitted, subject to regulation, termination, temperature and available input. |
| Input removed | Battery must carry load or the system loses power. Charge off cannot preserve reserve. | Same load transfer. No wired energy for charging. |
| Input returns without reset | If retained, buck can resume supplying load with charge still off. | If retained, charging may resume. Neither negotiation nor actual restart is established. |
| OS hangs | No SOC resume. A weak supply can drain the cell indefinitely. | No SOC stop. Charge can continue to the inherited target. |
| Reset from either state | Firmware can overwrite 4 before Linux, including on a low-power boot. | Firmware can rewrite 5 and the voltage/current settings before policy runs. |

WDTEN is expected clear in both admitted bytes. A charger watchdog
fallback is unproved. An AP watchdog reset is a different event and may
leave the handset in firmware with ordinary CV (4.35 V on the studied
normal path). Boot loops, power-off holds, POR defaults, autonomous
mode changes and simultaneous direct or wireless charging remain
unknown. A detach seen at a sample stops this experiment. A short
detach between samples can be missed. No automatic reattach action.

## Second review against ac6c661ffc

Replayed the four reported cases through the previous controller on
the host. All four direct fixtures completed 61 rows and made both
switches. The real decoder changes the reachability of the first case.

| Finding | Verification and change |
| --- | --- |
| Watchdog detail | The old P3 decoder already rejected 0x3b. Direct injection into the controller at row 31 passed, and a fault between sampling and writing could escape detection. Re-enable now requires exactly 0x38 in the controller and meter. Both transitions re-read 0xb4 under lock and require full equality. The 16 low nibbles were tested separately at decision, snapshot validation and live recheck. |
| Sustained discharge | −1,000 mA previously passed every off row. OFF_DISCHARGE_LIMIT_UA and OFF_POSITIVE_LIMIT_UA now use separate consecutive counts with OFF_LIMIT_ROWS = 3. The SOC and trial variants share this check. |
| Voltage | Confirmed. Even 5,000,000 µV passed the old range check. The 2–5 V range remains decoder sanity only. No voltage protection claim or voltage write was added. |
| Recovery | Detail 0x38 and zero current on rows 32–61 previously passed. After switching back, the trial marks resume=PENDING until a positive sample. Three nonpositive samples produce pass=0, resume=INCONCLUSIVE and a charge-inconclusive diagnostic. The coordinator stops with no further write. |

**Idle interpretation.** Samsung MAX77705 C 177–224 groups low nibble
8 with discharge and explicitly identifies 11 as watchdog expiry.
The retained MAX77843 header 223–232 and MAX77759 header 175–203
identify 8 as off. With a valid wired source and battery detail 3,
0x38 is the sole admitted off indication. The related headers are
comparative evidence. An actual FYG8 mode-4 idle sample is still
unconfirmed. No other noncharging, suspended, reserved or fault code
qualifies for 4 → 5.

## Controller and bus ownership

This is a host self-review. No independent safety review or device
qualification is claimed. The [controller](../../workspace/public/src/platform/base_v2/charge_stop.inc)
uses the same BV21 service coordinator and [meter transaction](../../workspace/public/src/platform/base_v2/charge_bus.inc).
The external BV21 format is unchanged. Only the enabled build uses
the private P3 meter line with four extra status bytes.

| Fault | Finding and disposition |
| --- | --- |
| Wrong register or bits | The original writer already emitted only 0x69, 0xb7, old XOR 1. But a wrong first read could misrepresent the actual old byte. Recheck the sampled full byte, input and lock under the bus lock immediately before writing. Accept only exact 4 or 5. Compare the full readback. No caller supplies a register or output byte. |
| Second write | No explicit application retry found. Linux i2c-core-base.c 2289–2297 retries arbitration loss according to adapter settings. GENI starts at zero. Refuse nonzero retries, consume the sample before transfer, require exact counts and latch failure. Neither loss of ACK nor a failed log permits replay. |
| Another client | The previous sysfs absence check and I2C_SLAVE did not reserve the address. i2c-dev.c 187–242 ignores unbound clients and I2C_RDWR uses message addresses. The meter now registers both 0x66 and 0x69 with i2c_new_dummy_device, which checks busy addresses including unbound clients (i2c-core-base.c 825, 977–1002). Keep both through readback. A busy address or segment refuses before the configuration transfer. |

The opt-in FYG8 meter checks the exact 994000.i2c route and now
requires full top ID/revision 0x15/0x02. The kernel serializes its
snapshot and write-only charge_once callbacks on the module parameter
lock (kernel/params.c 563–598). Only the root gauge reader's parent
can submit the sampled sequence, timestamp, mode, raw SOC and row time.
At effect time require the same adapter and DT node, recheck identity,
0xb2 (CHGIN_OK without WCIN_OK), 0xb3 (CHGIN_DTLS 3), 0xbd, 0xb4 and 0xb7.
Require gauge age below 5 s and row age below 750 ms after the reads.
The single write is a two-byte message followed by a selector/read pair.
The kernel returns success only on full equality. In kmsg, attempt means
a request to the meter and rb is the confirmed byte or −1 if unconfirmed
or not requested. A refused request need not have reached the bus.
The pass field describes one step. In particular, pass=1 with
resume=PENDING does not establish that charging resumed.

**Residual limits.** A physical bit fault during transfer, correlated
bad reads, reset, a frozen but plausible gauge or an input change
between checks cannot be ruled out. No proof against privileged raw
access or a concurrent retry-policy change. The retained image has no
such competing charger writer identified. Failure stops service via the
existing return owner. This cannot guarantee charge off while stalled
or after return. Diagnostic kmsg/ACM can drop records. The signed BV21
rows do not authenticate the new diagnostics. No persistent trial state
exists across boots. A future physical trial needs one external owner.

SOC mode uses raw SOCREP in units of 1/256 percent. Stop at ≥80% and
resume at ≤75% by default. In between, retain the observed mode even
on restart. A fresh owner can resume an inherited 4 at or below the
resume threshold. It cannot infer the original reason for 4. In-run
mode drift stops the controller.

## Build and checks

[Builder](../../workspace/public/src/platform/base_v2/build_charge.py)
defaults to off. Use a local copy of ACM board-r167 and kernel.sha256
with its listed files under workspace/private/outputs/acm. The enabled
variants also use the matching ACM src and generated kernel headers,
scripts and Module.symvers, plus the four pinned long/meter files copied
to workspace/private/outputs/charge-meter. Use fresh output names.

```sh
src=$PWD/workspace/public/src
p=$src/platform/base_v2
export PYTHONPATH="$src:$src/scripts/revalidation:$src/scripts/host_tools"
python3 -B "$p/build_charge.py" charge-off3
python3 -B "$p/build_charge.py" charge-soc3 --charge soc --stop 80 --resume 75
python3 -B "$p/build_charge.py" charge-trial3 --charge trial --station
gcc -Wall -Wextra -Werror -O2 -Iworkspace/private/outputs/charge-trial3 \
    "$p/test_charge_stop.c" -o workspace/private/charge-test
workspace/private/charge-test
```

The trial-only `--station` option uses the existing local BV21
personalization routine. Keep the resulting trial image, archive and
station folder private. The SOC image retains inert identity slots.
No candidate registration, seal, session or device operation was made.

### Measured H0 results

* Python compilation and six invalid build-option cases passed. All
  three init binaries and both meter builds are AArch64. The off
  archive reproduced the previous bytes. Both enabled images use
  the same meter module. Only init, that module and the trial's
  station identity slots differ from off.
* The [C tests](../../workspace/public/src/platform/base_v2/test_charge_stop.c)
  ran natively and in a diskless two-vCPU ARM64 guest with identical
  normalized traces. They cover 256 starting bytes, 256 protection
  bytes, all 16 low nibbles at each of three checks, threshold equality,
  direction changes, consecutive faults, positive current on recovery
  sample 1, 2, 3 or none, stale data, busy clients, retry settings,
  repeated requests and restart. The 61-row nominal model wrote twice
  and rejected row 62. The gauge, time and kernel bus primitives are
  modeled. This was not a real-time soak.
* A native sweep with undefined-behavior sanitization varied sampled
  and actual mode bytes independently at 75% and 80%. Only the two
  matching transitions wrote in 131,072 combinations. Both directions
  stopped without replay on all 510 corrupted readbacks and 18 transfer
  faults. A no-op cannot exclude an unobserved change after sampling.
* Both loaders passed 20 Unicorn cases and 1,051 copy cases **each**.
  Direct QEMU CPU traces and guest RAM comparisons verified EL1/EL2
  entry with DAIF masked and full relocated bytes, plus EL3 rejection
  for each loader. All VM jobs used the shared lock, explicit timeouts
  and no debugger. All exited. Guest evidence is in `charge/guest3`
  and `charge/r3`, with `workspace/private/entry-direct` under each
  build. The loader's RWX linker warning remains.
* Two wraps matched for each 96 MiB BOOT. The v4 parser verified the
  loader and retained outer fields, ramdisk, signature and trailer.
  The retained signature does not authenticate the modified payload.
  The trial AP reproduced twice and contains only `boot.img.lz4`.
  The lean parser decompressed it and matched the BOOT digest.

### Private artifacts

Paths are relative to `workspace/private/charge/`. These replace the
previous H0 candidates for this comparison.

| Artifact | SHA-256 |
| --- | --- |
| `charge-soc3/boot.img` | `c2fed43203b45593604818f384986ba7a34d9dd4dd7d6afd9b9df72368508706` |
| `charge-trial3/station/boot.img` | `2993a3fb96f62e5aad8ab47b741775b6f6e32bcd08d2f6992e53c52a1cd182b3` |
| `charge-trial3/station/AP.tar.md5` | `c5a2157ff6bc63fae7f88542b070dd01e59fa6996f4ed6a60fb69fa52fd139c8` |
| `charge-trial3/station/delivery.json` | `e40d9e66b615ac11b8954e8fe7aa90603ee6a8b81002231d96a7af0f3d121f92` |

**Lean compatibility.** Tested local copies of the inactive s22-lean
working files, including uncommitted changes. The checked SHA-256
prefixes are `f79a56cb4a65` for s22plus_lean.py and `07ea47600974`
for s22plus_lean_station.py. The delivery uses BV21 study
`charge-stop`, duration 1,800 s. The checked return budget minimum
is 3,287 s (1,800 + 1,487). The real station constructor matched AP,
BOOT, ACM identity, private pins, TLS context and retained LAN identity.
The offline test stopped at the call to measure the live LAN. AP,
BOOT, ACM and insufficient-time substitutions were all rejected.
The station material matches the retained donor and the PC client
private key is absent from the guest. No old approval or task was used
as a grant.

The delivery uses absolute paths rooted in this worktree. Moving to
a different checkout requires copying the private files and rebinding
those paths there. No files were written in s22-lean. Live LAN, USB,
handset and recovery behavior remain untested. The
[past-failure checklist](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md)
ABI, IO, artifact and route checks above concern host behavior only.
The remaining operator decision is whether to pursue separate attended
authority for this comparison. The current CV exception cannot authorize it.
