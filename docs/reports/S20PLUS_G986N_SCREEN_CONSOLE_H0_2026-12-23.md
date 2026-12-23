# S20+ kernel log on the boot screen, host work, 23 December 2026

**PASS_GO on the host. Never sent to a phone.** An opt-in build of the
[USB mux image](S20PLUS_G986N_USB_MUX_H0_2026-12-23.md) draws the kernel log
and the PID 1 state as text into the memory the bootloader used for the logo.
Whether the panel shows it is unknown until one attended run.

Target SM-G986N / y2q / G986NKSS8IYC2 only. This page grants no device action.

| Artifact | Value |
| --- | --- |
| AP, 3,758,121 bytes, only `boot.img.lz4` | `039c36d9b00c0993bdecffcaf63268f432209f9c4dde5ccf05fb98d9525894ef` |
| BOOT, 64 MiB | `a9d353823d44941d00df21d926470e4dda3a5a31a01abf2f13594e5e3b0eaf41` |
| Build ID on screen, first 8 digits | `021fd7f3` |
| Kernel Image | 4,659,208 bytes, was 4,513,800 |
| Kernel runtime size | `0x4e0000`, was `0x4c0000`. The unchanged loader layout checks passed |
| PID 1 archive | 300,637 bytes, same padded size |

The AP is in the private directory
`workspace/private/analysis/s20plus-y2q-screen-console-20261223/packaged/`.

## The framebuffer in our device tree was wrong

The disabled node says 1080x2400 with a 4,320-byte line. That came from the
shared upstream file. Text drawn that way would have been unreadable.

**Measured in the IYC2 firmware:**

- `uefiplat.cfg` in XBL reserves `0x9c000000`, size `0x2400000`, as "Display
  Reserved". The stock DT lists `0x9c000000`, size `0x2300000`, as the splash
  region.
- `DisplayDxe` in XBL takes that base, clears width x height x 4 bytes and sets
  a line of width x 4 bytes. Its settings for this panel (S6E3HAB AMB677TY01)
  are 1440x3200, command mode, DSC. (SHA-256 `facaa8938acd61d1f9d06434504268c139cf02d8378f78d673c38a550f1174c0`,
  mode set at `0x22a8` to `0x23a8`, panel settings at `0x3e9f8`, exit at `0x13fdc`.)
- The IYC2 DTBO names the same panel as the default, default mode 1440x3200.

So the line is 5,760 bytes. Channel order was not decoded. Grey on black looks
the same either way.

The board DT already reserves the whole region with `no-map`, and the handoff
code keeps it, so Linux never allocates from it.

## What could stop the picture

| Part | Finding |
| --- | --- |
| Bootloader refresh | **Measured setting:** autorefresh on, one frame per two panel sync pulses. When boot services end, the driver either leaves the display running or cuts panel power and clocks. **Inferred:** the logo stayed lit for about 6 minutes, so it took the first path and refresh is probably still on. Not read from the phone. The S22+ [did hand over with it on](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-07.md). |
| Clocks | **Problem in the existing image**, seen in the register model below. The kernel turns off unused GCC clocks, including the one display memory reads use. |
| Power domains | **Same problem.** It also drops the vote for the four display-side SMMU power switches in GCC. |
| Display clock controller | No driver in this kernel, so its clocks and power switch are untouched. |
| MMCX rail, interconnect | Not lowered. Both wait for a device that never gets a driver. From source, not measured. |
| Regulators | The RPMh driver reports rails it never enabled as off, so the 30 s cleanup skips them. From source. |
| SMMU | The Qualcomm driver keeps streams it finds and sets them to bypass. If the bootloader translated display addresses, this would break the picture. Not known. |

## The change

`build.py EXP --returns --screen`, in
[usb-mux](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/):

- simplefb, VT and fbcon with the 16x32 font. VT also pulls in
  the input core. No keyboard, mouse, DRM or panel driver.
- The text area is 90x40 characters in rows 320 to 1599. The rest of the logo
  stays, black background only behind the text.
- [screen.patch](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/screen.patch)
  leaves three display clocks and four power switches as the bootloader
  left them. It never turns one on. Nothing else writes display hardware.
- [screen.h](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/screen.h)
  adds a third thread of PID 1. It copies stage lines and the mux state to the
  kernel log. The main and return threads write to a pipe that loses text when
  full, so a slow screen cannot hold them there. One path remains: if a CPU hung
  for good while drawing, the kernel's own restart message would wait for it.
- A new state is drawn only after one steady second, which keeps drawing out of
  the 50 ms mux write window. The state repeats every 30 s.

`mux.h`, `return.h`, `slot.patch`, the slot codes and the recorder are unchanged.
The variant has its own config and board pins. Without `--screen`, both older
modes still produce identical sources, and their pins are unchanged.

## Checks

All in QEMU with the existing models. Text was read back from virtual RAM and
matched glyph by glyph. The whole display reservation plus 1 MiB on each side
held a pattern before boot, and every byte outside the text rows still had it.

| Case | Result |
| --- | --- |
| Phone command line, no serial console, the candidate kernel itself | Text shown. Modelled display clocks and power switches stay on, an unrelated unused clock goes off |
| Same, power switches off at boot | Text shown, switches stay off |
| Same register model, existing image without this change | All three display clocks turned off, all four power votes dropped |
| Mux `routed`, `wet`, `no-clock` | Pass. Screen says VERIFIED slot 21, SKIP slot 32, NO_ADAPTER slot 16 |
| `return-routed` | Download at 276.5 s, slot 21 |
| `return-no-udc` | Download at 156.6 s, slot 1 |
| `stuck`, main thread hung in its first bus transfer | Download at 150.4 s, slot 0. The screen kept updating |
| Mux `no-anchor`, `readback-open`, `busy`, no framebuffer in the test tree | Pass |
| Six board handoffs, two invalid inputs | All six reached DT unflattening with the new node and the `no-map` region. Both invalid inputs rejected |

PNG dumps of the final image for `routed` and `return-routed` were looked at.
The text is clear. Run them with
[verify_screen.py](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/verify_screen.py).

## Reading a photo

Example: `Y2Q 021fd7f3 t=35s FINISHED SKIP udc=not attached slot=32 return 342s`.

A photo of this **would prove** that this exact build reached that state, that
the framebuffer address and line length are right, and that the bootloader's
refresh was running. A later photo with a higher `t` shows it is still alive.
The two detail lines carry the SE0 words, connection status and mux values.

It **would not prove** anything about electrical USB beyond those values.

**An unchanged logo proves little.** The kernel may be dead, or running with
refresh off, or the SMMU may block the display. The return time still
decides, as before. Text that stops moving can also mean refresh stopped later.
A hang before the framebuffer driver loads, early in driver setup, shows nothing.

## Not checked

- A CPU hung while drawing, see above.
- Anything on a phone, including drawing speed. Each scroll rewrites up to 7 MB,
  so boot may take longer. Return times count from kernel start and do not move.
- The real display controller, SMMU, clocks and power switches. The GCC test uses
  RAM as registers.
- The remaining mux and return cases of the earlier image.
