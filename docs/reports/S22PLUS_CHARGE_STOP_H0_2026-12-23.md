# FYG8 software charge stop · 23 December 2026

Galaxy S22+ SM-S906N / g0q / S906NKSS7FYG8, H0 follow-up to `96d02a581e`.
**Confirmed in software.** On the simple wired path Samsung uses mode 5
for buck plus charge and mode 4 for buck alone. The transition changes
only bit 0. **Unknown on this handset.** How much power reaches the
system, whether net battery charge stops and whether input alone carries
peak load all require measurement. Buck enabled does not guarantee
battery isolation. This experiment supersedes the CV idea for this
worktree only. The live L3 exception covers a voltage decrease and
does not cover either mode change. No device access or live policy change.

## Minimum first handset comparison · proposed, no authority

**One question** — does interrupting charge leave the system running
on wired input and does the same charger resume? Keep the original
30-minute service window, the same PC port, cable and steady light load.
Use just one 5 → 4 → 5 cycle. No voltage change, replug, load sweep,
hang, reset experiment or SOC cycling.

**Start well below full.** Choose **40–60%** as an experimental window
with room on both sides. While still on stock Android, disconnect
external power and use the phone normally down to about 50%, then let
it cool. No forced discharge. If already low, use normal stock charging
to reach the middle of the range. Android's display is only a planning
aid. Require the actual mainline gauge in range, mode 5, constant current
(detail 1) and positive net battery current at **both** baseline samples.
A full or tapering cell can show almost zero in either mode and cannot
answer the question.

| Service time | Minimum observation and expected signature |
| --- | --- |
| 0 and 30 s | Wired input valid and stable, no wireless input. Mode 5 must show positive battery current exceeding measurement uncertainty. After the second sample, request 4 once and check exact readback. |
| 60 and 90 s, continuing to 900 s | Mode 4 stays selected. Net battery current should fall to zero within error or slightly negative while input remains powered and service responds. Sustained appreciable discharge means the battery is supplying load. It cannot establish input-only operation. |
| 900 s, then 930 and 960 s through 1,800 s | After the last pre-switch sample at 900 s, request 5 once and check readback. Require clearly positive net charge again on fresh samples under the same input and load. A 5 readback alone proves only the enable request. |

Every 30 s retain elapsed time, old/target/readback, charger and input
status, signed battery µA, cell µV, SOC and battery/CPU/available skin
temperatures. Check input power, cell current and temperatures
independently. A USB meter alone cannot distinguish battery current
from system load. Require a positive → near-zero → positive change
larger than combined offset, noise and lag. No defensible absolute mA
target was established. A failed or missing phase is inconclusive.

**Stop** on invalid input, unexpected mode, bus error, uncertain result,
lost supervision, stale data, battery outside [18,42) °C, CPU peak
≥70 °C or trial SOC ≥80%. The software also stops on *any* positive
gauge current or active charge detail while in 4. This can give false
stops from noise. No positive tolerance has been measured. For a
physical trial, stop on loss of the independent measurements, material
battery discharge, unstable power or any independently established
pack, voltage, current or connector limit. Establish those limits and
all-feed isolation before a trial. The decoder's 2–5 V sanity check is
not a cell limit. No safety credit for 30-second polling.

**Return** normally by the scheduled 4 → 5 transition above, then the
existing attended return to original Android and its health checks.
Verify the protected stock policy and actual positive current on safe
input. On refusal, fault or a stall, never issue a second write or a
blind restore. Prioritize isolation on hazard and the approved owner's
recovery. Mode 4 or 5 may persist until successful reinitialization.
Do not infer charging or restoration from reboot alone.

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

## Controller review and fixes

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
| Charge continues unnoticed | Mode 4 alone previously passed even with positive current and charge detail. The next fresh contradictory sample now fails without another write. The old trial also ignored SOC and could re-enable at or above the threshold. The trial now requires the baseline above and stops at the stop threshold. The SOC variant still requests 4 at the threshold. |

The opt-in FYG8 meter checks the exact 994000.i2c route and now
requires full top ID/revision 0x15/0x02. The kernel serializes its
snapshot and write-only charge_once callbacks on the module parameter
lock (kernel/params.c 563–598). Only the root gauge reader's parent
can submit the sampled sequence, timestamp, mode, raw SOC and row time.
At effect time require the same adapter and DT node, recheck identity,
0xb2 (CHGIN_OK without WCIN_OK), 0xb3 (CHGIN_DTLS 3), 0xbd and 0xb7.
Require gauge age below 5 s and row age below 750 ms after the reads.
The single write is a two-byte message followed by a selector/read pair.
The kernel returns success only on full equality. In kmsg, attempt means
a request to the meter and rb is the confirmed byte or −1 if unconfirmed
or not requested. A refused request need not have reached the bus.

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
python3 -B "$p/build_charge.py" charge-off2
python3 -B "$p/build_charge.py" charge-soc2 --charge soc --stop 80 --resume 75
python3 -B "$p/build_charge.py" charge-trial2 --charge trial
gcc -Wall -Wextra -Werror -O2 -Iworkspace/private/outputs/charge-trial2 \
    "$p/test_charge_stop.c" -o workspace/private/charge-test
workspace/private/charge-test
```

* Python compilation and four invalid build options passed. All three
  ARM64 init builds and both enabled meter modules passed file and
  archive checks. Off reproduced the previous archive byte for byte.
  Only init and pc-power/pc_service_power.ko changed in the enabled
  archives. Both enabled builds used the same module.
* The [host model](../../workspace/public/src/platform/base_v2/test_charge_stop.c)
  exercised the actual meter transaction with mocked kernel primitives.
  Passed all 256 starting bytes, 256 protection bytes, 255 corrupted
  readbacks, eight transfer fault positions, busy top and charger,
  segment contention, retry configuration, drift, expiry, restart,
  fractional threshold edges, full/idle baselines, conflicting current
  and blocked high-SOC resume. Repeated requests were rejected.
  The P3 decoder fed 61 synthetic rows with exactly two writes.
* The revised trial passed 20 Unicorn loader cases and 1,051 copy
  cases. The retained loader still links an RWX segment. For comparison,
  the [closed 30-minute run](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md)
  had a maximum gauge age of 281 ms and schedule errors of 0–3 ms
  without the new transfers. Their hardware latency remains unknown.

The revised model also ran directly under the retained ARM64 kernel
in a diskless two-vCPU QEMU guest. Its 61 rows, refusal of row 62 and
test summary matched the native trace after serial CRLF normalization
(`charge/guest2/console.log`, `charge/host2.log`). This is simulated
time with modeled kernel primitives, not an electrical measurement or
a 30-minute real-time run.

Direct loader runs used `flock -w 1800` on the shared VM lock, CPU
tracing and file-backed guest RAM. Both versions entered at EL1 and
EL2 with DAIF masked, matched the full relocated bytes, and rejected
EL3. For the revised trial see `charge-trial2/workspace/private/entry-direct`
under `workspace/private/charge`. For the earlier controller, the first
EL2 trace had duplicate byte-identical initial CPU records. The
`charge-30m/workspace/private/entry-direct-r2` rerun accepts identical
initial repeats and checks the same terminal PC, exception level and
bytes. These tests finish at loader entry or rejection, before handset
services. Two prior debugger waits initially believed canceled left
EL1-only outputs after the lock opened. Their emulators logged
termination. Neither contributed to these direct results.

Both raw boot-v4 builds used local copies of the retained original-A
envelope and magiskboot. Two independent wraps per variant matched.
Reparsed each 100,663,296-byte image, comparing the loader, embedded
Image, DTB and initramfs, retained header fields, outer ramdisk,
signature and trailer. Retained signature bytes do not authenticate a
modified image. No AP dispatch, provisioning, sealing or registration.

| Private path under workspace/private/charge | SHA-256 |
| --- | --- |
| **charge-trial2/boot.img** · revised H0 trial | `f725729554186c752021342f4953f04e7ddf15beabb06d425ea292948e71749e` |
| charge-30m/boot.img · prior committed controller, superseded | `ddf8176a8342cac5219d78fa71b083877ee9179e6dfe3608b4df77095ea349d4` |

An additional native fault sweep under undefined-behavior sanitization
(`charge/pairs.c` and `pairs.log`) varied all 256 sampled and all 256
actual mode bytes at 75% and 80%. Exactly two of 131,072 combinations
wrote, both matching one allowed bit flip. Both directions rejected
all 510 corrupt readbacks and stopped on all 16 transfer faults without
retry. This checks write decisions. A no-op does not hold the bus until
the next sample, so it cannot exclude a later or unobserved change.

[Past-failure checklist](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md)
ABI, IO, artifact, route and semantic checks above are host results.
Actual sysfs ownership, adapter behavior, cell response, capture and
physical return remain unproved. An operator decision is needed on
whether to pursue separate attended scope for this comparison and
whether an inherited 4 may ever resume in resident SOC mode.
