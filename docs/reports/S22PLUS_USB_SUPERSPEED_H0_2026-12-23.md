# S22+ FYG8 USB SuperSpeed peripheral groundwork

23 December 2026 · SM-S906N / g0q / S906NKSS7FYG8 · Linux 7.2.11 · offline H0

**Measured.** Stock has already enumerated as a SuperSpeed peripheral.
The retained [stock control](S22PLUS_FYG8_P319_STOCK_USERSPACE_CHOREOGRAPHY_H0_2026-08-19.md)
has UDC `configured` and `current_speed=super-speed`. I checked the saved
role-state stdout (`66ee0079d94f`). The [current board](S22PLUS_USB_HOST_ETHERNET_PD_H0_2026-12-23.md)
has two separate USB2 limits, one in DT and one in PID 1.

**Proposed first comparison.** One marked plug orientation, direct to a
known SuperSpeed PC port as sink and peripheral, 5 Gb/s maximum, no dock,
phone host mode, DP, charger change or data/power swap. The opt-in
[DT fragment](../../workspace/public/src/mainline/s22plus_superspeed_h0/usb3.dtsi)
and [config](../../workspace/public/src/mainline/s22plus_superspeed_h0/usb3.config)
are outside every current build. No boot package, registration or phone
operation. **Mainline link speed is unknown.** A future trial also needs
a separate gadget build and a receiver able to see the SS companion port.

## Measured on local files

SHA-256 prefixes below. I applied FYG8 `extract/ap-fyg8/dtbo/ovl10.dtb`
(`79eeb405f8ea`) to tree 0 (`9d52ae44ee66`) of `vboot/dtb` with
`fdtoverlay`, following the [recorded selection](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md).
The merged `/soc/ssphy@88e8000` properties equal those of the retained
FYG8 `live.fdt` (`75593f93beef`). The child `dwc3@a600000` under
`ssusb@a600000` has both PHYs, OTG and `super-speed`. Only the PHY
wiring and peripheral comparison are relevant here.

V denotes retained `s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel`
and its sibling `qcom/proprietary/devicetree/qcom/waipio-{usb,regulators}.dtsi`.
I checked 11 shipped `vboot/rd/lib/modules` files against the
[vendor inventory](../module-map/s22plus-fyg8/inventory.tsv), ten also against
both [super inventory](../module-map/s22plus-fyg8-super/inventory.tsv) hashes.
`gcc-waipio.ko` only occurs in the first inventory. Module offsets below are
hexadecimal `.text` offsets. K denotes the copied 7.2.11 performance tree.
Its combo driver (`76c68d618de5`), SM8450 GCC, SoC DTSI and DWC3 core
match retained upstream. Its QCOM glue also has the lab USB coverage helper.

### Rails

| Stock QMP consumer | FYG8 resource and constraints | Opt-in K binding |
|---|---|---|
| `vdd` | PM8350 B `ldob1`, 912–920 mV, PHY request 912 mV and 47,000 µA load | `vdda-phy` → new L1B fixed 912 mV, initial HPM |
| `core` | PM8350 B `ldob6`, 1,200 mV, V defaults 1,200 mV and 30,000 µA | `vdda-pll` → existing `wifi_l6b` at 1,200 mV |

K `drivers/regulator/qcom-rpmh-regulator.c` and `sm8450-{qrd,hdk}.dts`
support the PMIC and parent mappings. **Inferred** L1B input S11B
(`vdd-l1-l4`) is added at the stock initial 952 mV within 848–1,104 mV.
The bank already supplies S11 from VPH. L6B keeps S12B at 1,256 mV.
The stock regulator nodes supply initial values, without proving physical
parent wiring. S11B also appears on stock WLAN/BT, and the current PCIe0
PHY shares L6B. No other rail definition changes. K's combo driver requests
21,800 / 36,000 µA, respectively. As on QRD, L1B starts in HPM without
dynamic load switching. 21,800 is below the PMIC driver's 30,000 µA
HPM threshold. L6B retains its existing load policy. Actual current
and the impact on shared supplies remain unknown.

### Clocks, resets and PIPE

The QMP region is `0x088e8000 + 0x3000`. Stock clock names come from the
merged node. K names come from `arch/arm64/boot/dts/qcom/sm8450.dtsi`.
Numbers are decimal IDs in the corresponding GCC bindings unless noted.

| Stock | K | Clock source |
|---|---|---|
| `aux_clk`, `com_aux_clk` | `aux`, `com_aux` | GCC 176 / 178 share AUX SRC 177. Both GCC tables offer 19.2 MHz. V rounds to maximum (`phy-msm-ssusb-qmp.ko` `214/220`). The variant requests 19.2 MHz explicitly. |
| `ref_clk_src`, `ref_clk` | QMP `ref`, DWC3 `xo` | RPMh CXO 0 and GCC 175 `USB3_0_CLKREF_EN` |
| `pipe_clk` | `usb3_pipe` | GCC 179 branch at GCC + `0x49064` |
| `pipe_clk_mux`, `pipe_clk_ext_src` | `GCC_USB3_PRIM_PHY_PIPE_CLK_SRC`, QMP clock cell 0 | GCC 180 mux. V uses GCC 7 as the external parent handle. K registers a fixed 125 MHz PIPE source at the PHY, already wired to GCC's `usb3_phy_wrapper_gcc_usb30_pipe_clk` input. |

* V `drivers/usb/phy/phy-msm-ssusb-qmp.c` selects PHY before enabling
  PIPE and returns to XO after disabling it (`ba8/bfc`). Both GCC drivers
  map `+0x49068[1:0]` to PHY 0 or XO 2. The stock GCC object also has
  those selector values and offsets. K `drivers/clk/qcom/gcc-sm8450.c`
  uses `clk_regmap_mux_closest_ops` here. Enabling the branch alone does
  not force a parent. The variant assigns parent QMP clock 0 on DWC3,
  leaving mock UTMI at 19.2 MHz and master at 200 MHz. This selects
  the parent at probe, without stock's suspend-time switch back.
  K `clk-conf.c` can log a failed `clk_set_parent` and continue.
* Independently, deleting `qcom,select-utmi-as-pipe-clk` avoids K
  `dwc3_qcom_select_utmi_clk` forcing QSCRATCH GENERAL_CFG bits 0 and 3
  via bit 8. It does not actively clear inherited bits. Peripheral glue
  still sets internal SS power-present and HS session-valid indications.
  Those do not establish external VBUS direction.
* K keeps DWC3 `GCC_USB30_PRIM_BCR` 26 and `USB30_PRIM_GDSC`.
  For QMP, `phy` = stock `global_phy_reset` = `GCC_USB3_DP_PHY_PRIM_BCR`
  27, `common` = stock `phy_reset` = `GCC_USB3_PHY_PRIM_BCR` 29.
  Both ordinary combo paths assert 27 then 29 and deassert 29 then 27
  (stock `127c–12a0`, K `drivers/reset/core.c` bulk helpers). Stock
  enables clocks before this reset pair. K enables regulators, resets,
  then enables bulk clocks and PIPE. No additional reset or DP consumer.

### Orientation and intervening parts

* Overlay fragment 134 adds `samsung,cc_dir` on TLMM GPIO 91, flags 0.
  The SS PHY default pinctrl uses `usb_phy` on 91. A GPIO input state is
  defined too. V `drivers/usb/dwc3/dwc3-msm-core.c` requests input,
  samples the raw level on resume, defaults to A without the GPIO and
  prioritizes a manual override, then its stored orientation, then
  redriver/extcon. In `dwc3-msm.ko` see `622c/6244`, `a58c–a59c`
  and `7b9c–7c14`. In the QMP module `1ce4–1d0c` the resulting flags
  select the following software values at combo `+0x10`. No
  `qcom,invert-ps-polarity` was present.

  | GPIO | Stock | K fixed `port@0/endpoint@1` | TYPEC_CTRL |
  |---|---|---|---|
  | low | A, flag bit 2 | normal, `data-lanes = <1 0>` | `0x02` |
  | high | B, flag bit 3 | reverse, `data-lanes = <2 3>` | `0x03` |

* MAX77705 USBC `0x25`, `CC_STATUS0` register `0x0a`, bits 7:6 give
  0 undetermined, 1 CC1, 2 CC2, 3 audio accessory. Bits 2:0 report
  connection state separately (1 sink). V `max77705_cc.c:407–455` and
  `pdic_max77705.ko` `17f4–180c` read and shift by six. The existing
  [route sampler](../../workspace/public/src/mainline/s22plus_canary_h0/max77705-usb-route.h)
  already captures this byte. [Earlier `0xa1`](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)
  means CC2 and sink on that attach. **Unknown** which CC pin corresponds
  to GPIO low on this unit, or whether firmware left the pin readable as
  expected. No paired measurement supports using CC2 as a lane selector.
  The PID 1 observation also comes after kernel PHY initialization.
* V `redriver.c` returns NULL without a phandle. `dwc3-msm.ko` looks up
  `ssusb_redriver` (`600c`) and calls the generic pull-up hooks.
  Neither merged nor live DT has that property or an `onnn,redriver`
  match for the shipped NB7VPQ904M module. No PS5169 binding or matching
  dedicated hooks found. The eUSB2 repeater module is for another path.
  `fsa4480@42` on `i2c@994000` is disabled by fragment 215 despite a DP
  AUX reference. [Three diagnostic reads failed](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md).
  **Inference.** Try QMP's internal switch alone first. Physical absence
  of other components is unproved. MUIC CONTROL1 selects D+/D−.
* The variant assumes A for one marked orientation and leaves GPIO 91
  untouched. It removes `orientation-switch`, replaces the empty output
  endpoint with numbered USB endpoint 1 and keeps the SS controller link.
  K `phy-qcom-qmp-combo.c:4737–4900` reads the port and endpoint `reg`
  cells, selects `USB3_ONLY` and holds DP in reset. A switch property
  would skip this parsing even with `TYPEC=n`. No dynamic reversal.

### PHY initialization differences

Overlay 10 fragment 158 **replaces** tree 0's 152 pairs with 148.
The overlay, merged tree and retained live sequence match byte for byte.
No separate override sequence. The stock loop (`1108–112c`) consumes
offset/value pairs. K `drivers/phy/qualcomm/phy-qcom-qmp-combo.c`
maps SM8450 to `sm8350_usb3dpphy_cfg`, offsets v3,
`sm8150_usb3_serdes_tbl` and SM8350 TX/RX/PCS/PCS_USB tables. I decoded
the compiled ARM64 arrays and compared them to K's headers and source,
applying lane masks before adding block bases. This gives 40 SerDes,
2 × 10 TX, 2 × 37 RX, 14 PCS and 4 PCS_USB writes. Both lists have
unique offsets. Of 146 shared offsets, **140 agree and six differ**.

All differences below are hex offsets from `0x088e8000`. A dash means
no table write. It says nothing about the reset or inherited value.

| Offset A / B or common | Register | FYG8 | K |
|---|---|---|---|
| `1288 / 1688` | TX LANE_MODE_2 | `82` | — |
| `128c / 168c` | TX LANE_MODE_3 | — | `3f` |
| `1570 / 1970` | RX MODE_01_LOW | `5b` | `64` |
| `1574 / 1974` | RX MODE_01_HIGH | `1b` | `24` |
| `1cc4` | PCS LOCK_DETECT_CONFIG1 | `c4` | `d0` |
| `1cc8` | PCS LOCK_DETECT_CONFIG2 | `89` | `07` |
| `1d90 / 1d94` | PCS RCVR_DTCT_DLY_P1U2 L/H | — | `e7 / 03` |
| `1f40 / 1f44` | PCS_USB RCVR_DTCT_DLY_U3 L/H | — | `40 / 00` |

Stock writes TXA/RXA then TXB/RXB. K writes both TX then both RX.
The A/B `RX_MODE_00_HIGH3` split (`3d/3c`) agrees. Outside the table
stock pulses COM reset and normally selects USB+DP. Both paths release
PCS reset at `1c00`, start at `1c44` and wait for `1c14[6]` to clear.
K additionally delays 10–20 µs before release and polls up to 10 ms.
Autonomous-mode control and IRQ clear agree at `1f08/1f14`, but stock
uses clamp `1c8c` and K uses PCS_MISC `1a0c`. K initially forbids QMP
runtime PM. Keep upstream tuning for the first comparison and leave
suspend, alternate tuning and active flipping for separate evidence.

## Build and checks

Private outputs under `workspace/private/superspeed-h0/`. I copied the
`s22plus-performance-h0-20261214/src` tree and used the ARM64 GCC 15.2
environment from the [ACM harness](../../workspace/public/src/platform/base_v2/acm/build.sh)
with copied host includes and library links. Inputs `kernel` (`ac4f605ad97d`)
and `dtb` (`2c9f4152421d`) came from `s22plus-bv2-early-fsa-board/sealed`.
Rechecked both unchanged. No boot image or module staging.

| Local output | SHA-256 | Bytes |
|---|---|---:|
| `build/arch/arm64/boot/Image` | `b407aa295c6dda1f118a1b85ccf122cbedf7e2c02249df06f718201253353b67` | 44,374,528 |
| `final/superspeed.dtb` | `ab05993258a35e06950fda5b78e7c35a7f0bb899146892e1b30cff8086faf0b1` | 142,151 |
| `build/.config` | `c60665231a6e65d89ac5e201b01cc0427471820fd71c6be14db64c588d663e7c` | 259,170 |

To reproduce in a fresh private directory, put the copied inputs,
`src`, `host-include`, `system-libs` and the two fragments there.
The host inputs are the canary `build-deps/root/usr/include` and
watchdog `system-libs` directories named in the ACM harness.
The DTS include keeps the decompiled tree out of the C preprocessor.
A plugin overlay alone cannot remove the UTMI property.

```sh
set -eu
umask 077
export PATH=/usr/bin:/bin LC_ALL=C
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000" SOURCE_DATE_EPOCH=0
export HOSTCFLAGS="-O2 -I$PWD/host-include -I$PWD/host-include/x86_64-linux-gnu"
export HOSTLDFLAGS="-L$PWD/system-libs"
mkdir build build/.tmp
export TMPDIR="$PWD/build/.tmp"
sed 's|=/tmp/ikconfig|=$TMPDIR/ikconfig|' src/scripts/extract-ikconfig > build/extract-ikconfig
sh build/extract-ikconfig kernel > base.config
(cd build && ../src/scripts/kconfig/merge_config.sh -m ../base.config ../usb3.config)
make -C src O="$PWD/build" -j6 olddefconfig
make -C src O="$PWD/build" -j6 Image
dtc -I dtb -O dts -o board.dts dtb
printf '/include/ "board.dts"\n#include "usb3.dtsi"\n' > ss.dts
aarch64-linux-gnu-gcc -E -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
    -I src/include ss.dts -o ss.i
dtc -@ -I dts -O dtb -o ss.dtb ss.i
```

* **ARTIFACT confirmed offline.** ELF and Image are ARM64. Extracted
  IKCONFIG matches the build, with just `PHY_QCOM_QMP_COMBO=m → y` from
  `97274b74568f`. The Makefile also links the separate QMP USBC driver,
  with no matching SM8450 compatible. Linked symbols cover combo USB
  init, SNPS HS, SM8450 GCC, DWC3 gadget, ACM and NCM. DWC3 host/DRD,
  Type-C and MAX77705 MFD remain off. The inherited `usb-role-switch`
  property does not enable DRD. The raw Image grew 65,536 bytes.
* **ABI and ROUTE confirmed statically.** The unchanged
  [canary audit](../../workspace/public/src/mainline/s22plus_canary_h0/prepare.py)
  passed both the copied base and its property-identical DT round-trip.
  It rejected SS at its required `high-speed` literal, as expected.
  A private copy expecting `super-speed` and the exact HS + QMP USB
  tuple passed RAM, reservation and all three HS rail checks. Additional
  checks resolved both clock directions, resets, fixed lanes, rail chains
  and SS graph against the compiled DT. The full property diff has 18
  changed fields on existing nodes, two new regulator nodes and one
  replaced endpoint. No changes to HS tuning, memory, TLMM or role.
  All 15 mutations were rejected across role, speed, selectors, rails,
  resets, clocks, orientation and status. Repeat DTB build was identical.
  DTC emitted 594 warnings versus 595 on the decompiled control, none
  new. Numeric phandles lose reference syntax on decompilation. No
  `dtbs_check` claim, as dt-schema was unavailable locally.
* **SEMANTIC confirmed only for the offline checks.** Three copied
  [canary tests](../../tests/test_s22plus_mainline_canary_h0.py) passed
  for interval coverage, active no-map reservations and rejection of
  changed headers, reservations and boot CPU. The ARM64 codec ran under
  locked QEMU user mode.
  **WIRE unconfirmed.** No board emulation or live link test.

## Smallest future experiment and fallback

1. **Lift the gadget cap in a copy.** The sealed PID 1 ELF contains
   a single `max_speed` / `high-speed` pointer pair, matching
   [usb()](../../workspace/public/src/mainline/s22plus_wdt_h0/handset/board.inc).
   In a separate RAM gadget build change only that speed value to
   `super-speed` before binding once. K `configfs.c` rejects a later change,
   UDC core takes the lower cap, and `composite.c` sets the descriptor
   revision for the actual speed. Both functions supply SS descriptors.
   Keep the existing HS PHY and descriptors. A USB version field alone
   cannot select or prove SS.
2. **Preserve the stop on early attach.**
   [Early ACM](../../workspace/public/src/platform/base_v2/acm_early/early.inc)
   binds **before** the route check. If CONTROL1 is OPEN and SS attaches
   while the USB2 gate requires an unattached dwell, the current procedure
   stops. Preserve that stop. Do not force a route write, retry, rebind
   or treat early attachment as permission to proceed. A distinct future
   operation needs a reviewed return path independent of a working UDC,
   including failure before PID 1, with original Android rollback and
   health verification. No old write or run permission carries over.
3. **Operator decision.** Whether to pursue one attended, short RAM-only
   peripheral observation on a known SS data cable and PC port, with
   one fixed plug position. Keep WLAN, storage, Ethernet and service out
   of the trial. Establish the stock SS control on the intended setup
   and preserve plug orientation. Bind the PC observation to the exact
   device on [both companion paths](S22PLUS_SUSTAIN_2026-12-14.md).
   A single-port [ACM collector](../../workspace/public/src/platform/base_v2/acm/collect.py)
   can miss the other bus. Within the new trial's return budget, look for
   UDC `configured` + `current_speed=super-speed` and the same gadget at
   PC `speed=5000` with a successful bounded authenticated exchange.
   Correlate the already sampled CC pin with the marked orientation.
   Check probe, PIPE and PCS messages where available. Missing console
   output cannot localize a failure.
4. **Fallback.** A configured 480 Mb/s link is useful USB2 evidence only.
   A QMP probe deferral or init timeout can prevent DWC3 registration
   entirely (`core.c:827–875,1376–1385`). Never depend on automatic HS
   fallback for recovery. On failure or uncertainty end the test through
   its independent return. After closure and verified health, use the
   unchanged USB2 kernel, board and gadget for any separate baseline run.
   A reversed plug or lane-B comparison is a separate observation.

**Unknown without hardware.** Actual rail votes and margin, inherited
mux and clock state, PCS lock, board polarity and any unmodelled redriver,
enumeration in either orientation, power transitions and sustained throughput.
Even a 5 Gb/s gadget result leaves host operation, safe PD sinking, adapter
binding and gigabit Ethernet performance open.
