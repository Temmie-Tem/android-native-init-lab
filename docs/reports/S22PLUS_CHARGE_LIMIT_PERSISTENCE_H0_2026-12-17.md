# S22+ charge-voltage limit persistence (H0)

Date: 2026-12-17. Host analysis of retained FYG8 images plus two
operator-run read-only Android snapshots. No device authority, no contract
change.

## Question

If the mainline kernel programs a lower MAX77705 charge voltage (CV), does the
limit hold when the OS hangs, after a reset, during power-off charging and
after battery loss?

## Sources

- **UEFI `Chg` DXE (Samsung charger driver).** Taken from the FYG8 `uefi.elf`
  firmware volume (`uefi-firmware-parser -b -e`, file
  `3c7596fa-0058-4496-a648-6d14be4023b2`). Disassembled with Capstone.
- **XBL config DTB.** Embedded in `xbl_config.elf`, node `charger`.
- **ABL LinuxLoader strings.** From the retained ABL unpack.
- **Upstream `drivers/power/supply/max77705_charger.c`.** From the kernel tree
  used by the December 14 builds.
- **Android snapshots.** Root `cat` of `/sys/class/power_supply/*` with
  battery protection off and on.

## Findings

**1. The bootloader rewrites CV on every normal boot.**
`max77705_init_charger` (`Chg` +0x3bc8) reads `fuel_gauge_read_vcell` and writes
`CHG_CNFG_04` (0xBB):

| VCELL | Value written | CV |
| --- | --- | --- |
| ≥ 3100 mV | `0x13` | 4.35 V |
| < 3100 mV | `0x38` | 3.8 V code |

- The encoding was checked against the driver's own setter (`+0x3d74`:
  `(mV−4200)/10+4` above 4.2 V; special codes 0x38/0x39 for 3.8/3.9 V).
- The same init also:
  - sets `CHG_CNFG_00` mode 0x04, then enables charging (`+0x3d10`)
  - writes 0x60/0x68 to `CHG_CNFG_12`
- The only other CV writes are:
  - upload (ramdump) mode: 4.2 V with 500 mA
  - factory mode: a configured value
- The Qualcomm PMIC charger node in XBL config has `apply-float-voltage = 0`
  and does not program the MAX77705.

**2. Nothing re-enables the charger watchdog.**
- The bootloader calls `max77705_set_watchdog_timer(0)` (`CHG_CNFG_00`
  WDTEN=0) in normal init and in upload mode.
- Upstream Linux `max77705_charger` also clears WDTEN.
- So no charger-watchdog expiry reverts CV to defaults while Linux runs.

**3. Power-off charging boots BOOT.**
- ABL decides LPM ("Device will boot into off mode charging mode"). It then
  boots the BOOT kernel with `androidboot.mode=charger` and the `lpcharge=1`
  module parameters.
- A mainline BOOT is therefore entered through the same charger init. The
  mainline kernel reprograms CV only if it runs its own charger setup.
- ABL can also hold in bootloader charging:
  - low-battery wait ("Charging for %dmV")
  - LPM cooldown
  - CV during these holds is whatever the init wrote (4.35 V).

**4. Samsung Android does not use CV for "Maximum" protection.**
- Setting `protect_battery` from 0 to 1 changed `batt_full_capacity` from 100
  to 80.
- Status went from Full to Not charging with current ≈ 0; the system ran from
  USB power.
- CV stayed at the aged value. `fg_full_voltage` was 4290/4220, which matches
  DT `battery,age_data` for ≥ 1000 cycles; this battery shows 1586 cycles,
  ASOC 86.

## Persistence by situation

| Situation | Mainline CV cap (e.g. 4.2 V) | Basis |
| --- | --- | --- |
| OS hung, no reset | **Holds** | Register state is retained; no watchdog reverts it (finding 2) |
| Reset (watchdog bite, panic reboot) → mainline boots again | **Re-applied after a window at 4.35 V** | Bootloader writes 4.35 V (finding 1) until the kernel's charger setup runs |
| Reset → kernel never reaches charger setup (early hang, boot loop) | **Lost: 4.35 V** | Finding 1; higher than Android's aged 4.29 V |
| Panic → upload/ramdump | 4.2 V / 500 mA | Upload path; not reached with debug level LOW |
| Powered off, charger inserted | **Mainline boots** (LPM path enters BOOT); cap re-applied by the kernel | Finding 3 |
| Low battery or LPM cooldown hold in bootloader | 4.35 V (3.8 V code below 3.1 V VCELL) | Findings 1, 3 |
| Battery disconnected or fully depleted (MAX77705 POR) | Device default, then the bootloader's 4.35 V | POR default not established |

## Consequences for the resident server

- A CV cap set by Linux protects against hangs but not against a reboot that
  never reaches the charger setup. **Program CV as early as possible:** built-in
  driver, or the first initramfs step. Do not leave it to a late service.
- A rebooting `panic=` plus the Gunyah watchdog keeps "kernel came back" the
  normal outcome. A persistent boot loop leaves 4.35 V. Rescue/boot-count
  design ([rescue design](S22PLUS_INDEPENDENT_RESCUE_DESIGN_H0_2026-12-16.md))
  should keep the charger setup in its first stage.
- **A CV cap is not a percentage.** 4.2 V on this aged cell is expected near
  85–90% and must be measured. Samsung's 80% behavior is a separate software
  loop (charge off, input-powered).
- All of this needs charger register writes, which the session denylist
  forbids. Resident operation needs an operator contract scope that names:
  - the exact CV value
  - the upstream driver's other init writes (RSTRT/FCHGTIME/PQEN disable,
    top-off, B2SOVRC, VCHGIN/WCIN)
  - the optional charge-enable loop

## Open

- MAX77705 POR default CV.
- Upstream init field values versus the bootloader's (`CNFG_12`, input limits).
  Review them before adoption.
- Measured SOC at 4.2 V on this battery.
- First-boot timing from bootloader handoff to the kernel's CV write.
