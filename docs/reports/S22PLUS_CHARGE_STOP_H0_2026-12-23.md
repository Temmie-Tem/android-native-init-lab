# FYG8 software charge stop · 23 December 2026

Galaxy S22+ SM-S906N / g0q / S906NKSS7FYG8, H0 against `9e43c68e79`.
**Confirmed in software.** On the simple wired path Samsung uses mode 5
for buck plus charge and mode 4 for buck alone. The transition changes
only bit 0. **Unknown on this handset.** How much power reaches the
system, whether net battery charge stops and whether input alone carries
peak load all require measurement. Buck enabled does not guarantee
battery isolation. This experiment supersedes the CV idea for this
worktree only. The live L3 exception covers a voltage decrease and
does not cover either mode change. No device access or live policy change.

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

## Implementation and reproduction

The [inert builder](../../workspace/public/src/platform/base_v2/build_charge.py)
uses the base v2 early ACM 1,800 s rendering. The normal build and all
live paths are untouched. **Off by default** omits the writer entirely.
Only init differs across the three RAM archives. Both enabled variants
use the same [controller](../../workspace/public/src/platform/base_v2/charge_stop.inc)
after the existing meter, guardian, service and row checks. No new
worker or BV21 wire change. The SOC algorithm has no timer-based phase
change. The H0 carrier bounds its execution to this service window.

* SOC uses uncapped gauge SOCREP in 1/256 percent, stopping at or above
  80 and resuming at or below 75. In between, preserve actual mode,
  including on a fresh start. A new SOC owner uses fresh hardware state,
  so an inherited 4 at or below resume can enable charging. This assumes
  exclusive ownership. It cannot determine why someone else chose 4.
  Mode drift during the run stops the sequence.
* Trial requires initial 5. Baseline at 0, switch off at 30 s, observe
  every 30 s, switch on at 900 s, observe to 1,800 s. It overrides SOC
  thresholds for this comparison. Switch rows describe **pre-write**
  measurements plus immediate full-byte readback. A new trial starting
  in 4 refuses. There is no restart loop, persistent phase, automatic
  restore or retry. A fresh boot in 5 cannot distinguish an earlier
  completed trial from a first start. Any future physical one-shot must
  remain bound to a single boot by its external owner.
* Refuse missing, invalid, repeated or stale samples. BV21 bounds
  acquisition at 3 s. Recheck gauge age below 5 s and row age below
  750 ms before acting. Use the FYG8 wired normal battery interval
  [18,42) °C, CPU peak below 70 °C, ordinary battery detail 3 with
  bit 7 clear, and the existing BV21 detail exclusions. Reject raw
  SOC above 100% even though ordinary telemetry saturates it. Fresh
  reads cannot detect a physically frozen gauge reporting plausible data.
* Reopen the same unique 994000.i2c adapter after meter release, refuse
  an existing charger client and use non-force I2C_SLAVE. Require top
  0x66 ID/revision 0x15/0x02, 0xb2 CHGIN_OK set and WCIN_OK clear,
  0xb3 CHGIN_DTLS=3 (vendor C 144–174), open protection and **exact**
  0x04 or 0x05. These status reads avoid interrupt flags. There is no
  atomic exclusion against another raw bus user or an input change.
* One I2C_RDWR message with bytes 0xb7 and old XOR 1, then one
  selector/read pair. Require exact transfer counts and full equality.
  Failed ACK, missing readback or mismatch stops the owner with no
  further write. GENI is zero-allocated and no retries assignment was
  found. Linux i2c-core-base.c 2289–2297 can retry arbitration loss
  according to the adapter setting. No policy change or wire-level
  proof of a single attempt. A wrong-address or corrupted write can
  disturb power before a mismatch is detected.
* Diagnostic `BV2 charge` kmsg lines include elapsed time, mode, target,
  attempt, readback (−1 if unavailable), status, signed µA, µV, SOC256,
  battery/peak/optional skin m°C, raw input, charger detail and protection.
  Early failures emit a failure note when reachable. ACM delivery can
  drop lines. BV21 retains its existing signed telemetry only. No proof
  of effective stop follows from an ACK, register value or near-zero
  current at full SOC.

Use a local copy of the retained ACM output under
`workspace/private/outputs/acm` (inert board-r167, kernel.sha256 and
listed kernel files). Use fresh output names from the worktree root.

```sh
src=$PWD/workspace/public/src
p=$src/platform/base_v2
export PYTHONPATH="$src:$src/scripts/revalidation:$src/scripts/host_tools"
python3 -B "$p/build_charge.py" charge-off
python3 -B "$p/build_charge.py" charge-soc --charge soc --stop 80 --resume 75
python3 -B "$p/build_charge.py" charge-30m --charge trial
gcc -Wall -Wextra -Werror -O2 -Iworkspace/private/outputs/charge-30m \
    "$p/test_charge_stop.c" -o workspace/private/charge-test
workspace/private/charge-test
```

## H0 results

* [C model](../../workspace/public/src/platform/base_v2/test_charge_stop.c)
  passed natively and in one diskless two-vCPU ARM64 QEMU boot using the
  copied L1 init and station command without drives or NICs. Identical
  output for all 256 mode bytes, 256 protection bytes, 255 incorrect
  readbacks, eight failing bus positions including lost ACK, threshold
  edges (including one count either side), custom thresholds, restart,
  input loss, mode drift, stale/missing data and temperature refusal.
  The real P2 decoder fed 61 synthetic rows. Exactly two modeled writes
  occurred, with the next row after the window refused. Simulated time
  and a mock bus. No real-time soak or electrical result. A separate
  native replay through the rendered mx_rdwr transport returned short
  message counts on failures and reproduced the trace.
* For comparison, the [closed 30-minute run](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md)
  had 61 rows, maximum recorded gauge age 281 ms and schedule error
  0–3 ms. These timings exclude the new transactions. Possible blocking
  in I²C or logging and its effect on the 750 ms coordinator budget
  remain unmeasured.
* Python compilation and four invalid build options checked. All three
  static AArch64 init builds passed file, archive round trip and layout
  audit. The off binary lacks the charge log string. The existing layout
  suite passed three tests and skipped five historical private-AP cases
  absent here. Each opt-in loader embedded exactly one expected Image,
  DTB and initramfs and passed 20 Unicorn cases plus 1,051 copy cases.
  The loader linker emitted its RWX segment warning.

Private outputs are relative to `workspace/private/`. The model traces
are `charge/host.log` and `charge/guest/console.log`. The inert archives
are in `outputs/charge-{off,soc,30m}/init.cpio.gz`. The unchanged
ACM preparation and base loader harness built these unsealed ARM64
images with the corresponding archive, kernel and DTB.

| Image | Bytes | SHA-256 |
| --- | ---: | --- |
| `charge/charge-soc/loader/source/uniLoader` | 61,285,152 | `74ffcf91f42ab42f4c32b319be6d9080b8d29b5f054b11683d9f241395d2ed2e` |
| `charge/charge-30m/loader/source/uniLoader` | 61,285,408 | `77380c9d86860751db91bc5b71861b3d59c7d2cc26b256fbaaafb71286fb14f6` |

**Additional packaging incomplete.** The sandbox denied debugger socket
creation/binding. A private stdio adaptation reached the trial EL1 entry
and compared the relocated bytes, then stalled detaching. This was
interrupted. Both follow-up entry checks waited on the shared VM lock
and were canceled before launch. No completed EL1/2/3 qualification,
Android boot.img wrapper, seal or registration. The successful QEMU
charge model is independent of these loader checks.

[Past-failure checklist](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md)
ABI, IO, semantic, route and artifact results above concern rendered
code, the synthetic bus and image layout. Physical transfer, ownership,
timing, diagnostic delivery and recovery remain unconfirmed. No new
signed wire, persistent state, display or host transport.

## Operator decision

Decide whether to pursue a separately reviewed attended comparison and
whether to allow SOC resume from an inherited 4. First establish live
control bytes, sole ownership, independent current and voltage, pack and
connector temperatures, input power and removal of every feed during a
stall. A useful comparison starts with measurable positive cell current,
maintains input and load, and observes its loss and return beyond sensor
error without loss of service. One near-full trace cannot demonstrate
that. Reserve depletion, hot/cold charge inhibition, restart ownership
and safe return remain open for resident operation.
