# S22+ USB host Ethernet while sinking PD power

23 December 2026 · SM-S906N / g0q / S906NKSS7FYG8 · Linux 7.2.11 · offline H0

**Inferred feasible at USB 2.0 if the adapter supports a sink-first attach
and USB 2 fallback. Safe VBUS behavior remains unproved.** The required
phone state is **Sink + DFP (data host)** with external VBUS, phone sourcing
inhibited and a working xHCI port. The sealed build cannot host. A gigabit
Ethernet link could negotiate at 1000 Mb/s while its USB path is limited to
480 Mb/s raw, less for payload. Gigabit-class throughput needs a separate
SuperSpeed porting effort. RTL8153 is a hypothesis.

**Unknown and decisive.** Will this powered adapter offer the data swap,
will the MAX77705 accept it in the inherited firmware state, and can the
phone be kept from sourcing even briefly? No retained trace answers these.
If the adapter needs the phone to start as Source/DFP and then swap power,
reject that sequence under the no-drive requirement.

## Measured on retained files

SHA-256 prefixes identify the inputs. Code paths below describe static
behavior. No new handset observations were made.

* Main checkout private outputs, `s22plus-bv2-early-fsa-board/sealed/`.
  Kernel `ac4f605ad97d`, extracted IKCONFIG `97274b74568f` and DTB
  `2c9f4152421d` match the [ACM kernel](../../workspace/public/src/platform/base_v2/build_l1.py)
  and [board pin](../../workspace/public/src/platform/base_v2/build_l0.py).
  Inspected its initramfs and `s22plus-performance-h0-20261214/src/` (K below).
* FYG8 `extract/ap-fyg8/`. Applied `dtbo/ovl10.dtb` (`79eeb405f8ea`) to
  tree 0 from `vboot/dtb` (`9d52ae44ee66`) with fdtoverlay, following the
  [observed indices](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md).
  This reconstructs the board description before runtime fixups.
* Eight ARM64 modules in `vboot/rd/lib/modules/` matched both digest columns
  of the [stock inventory](../module-map/s22plus-fyg8-super/inventory.tsv).
  Compared symbols, relocations and selected instructions with retained
  `work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel/`
  (V). Offsets below are module .text. Vendor source alone cannot establish
  the active branch on a particular attach.

### Mainline today

* `/soc@0/geniqup@9c0000/i2c@994000` is enabled with GENI and i2c-dev
  built in, no MAX child. `TYPEC` and `MFD_MAX77705` are off. The AP leaves
  CC/PD and VBUS policy to inherited state and firmware. The
  [boot power study](S22PLUS_BASE_V2_CHARGE_RISK_H0_2026-12-18.md)
  found pre-Linux charger initialization, with final state dependent on
  the boot path. K
  `drivers/mfd/max77705.c` lists RGB, charger and haptic cells. The tree
  has no MAX77705 Type-C/PD policy driver. Enabling the MFD or TCPM alone
  supplies no MAX mailbox integration.
* PID 1 binds the ACM/NCM gadget. [Early console](../../workspace/public/src/platform/base_v2/acm_early/early.inc)
  and the [route code](../../workspace/public/src/mainline/s22plus_canary_h0/max77705-usb-route.h)
  identify the chip, sample BC/CC and use the MUIC mailbox at 7-bit
  `0x25`. CONTROL1 read opcode `05` itself requires a command and strobe.
  Already `COM_USB=09` skips the write. The OPEN (`3f`) path requires
  an unattached UDC dwell, fresh stable state, VBUS, SDP/CDP and CC sink
  among other checks before one `06` write of `09`. A PD dock need not
  report SDP/CDP. This is a USB2 D+/D− route to the AP. It establishes
  neither DFP nor boost, PD contract or SuperSpeed orientation.
* The [November route trial](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)
  recorded OPEN → USB and gadget configuration on CDP. The
  [December 23 run](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md) again used the
  write and all three FSA4480 diagnostic reads failed. Stock disables
  `fsa4480@42` (overlay fragment 215). Neither result proves its physical
  absence or a need to program it. The current gadget procedure cannot
  serve as a host procedure.
* `/soc@0/usb@a600000` is enabled, single-node Qualcomm DWC3,
  `dr_mode="peripheral"`, `maximum-speed="high-speed"`,
  `qcom,select-utmi-as-pipe-clk`, `usb-role-switch`. Its sole PHY is
  `usb2-phy` → enabled SNPS HS `phy@88e3000` with supplies and tuning,
  `PHY_QCOM_USB_SNPS_FEMTO_V2=y`. The HS graph endpoint has no peer.
  SM8450 QMP USB3/DP `phy@88e8000` is disabled. Its SS endpoint still
  links to DWC3, but it is absent from `phys`, has no board analog supply
  bindings or connector peer, and `PHY_QCOM_QMP_COMBO=m` is unpackaged.
  The `orientation-switch` property alone cannot convey cable polarity.

### What stock does

**Power and data are independent observations.** Merged FYG8 DT has
`/soc/i2c@994000/max77705@66`, PM8350C GPIO 5 for IRQ, firmware product ID 8,
`snkcap_data` and an enabled PDIC child with `support_pd_role_swap`.
The latter qualifies PD mode reporting with runtime PD support in
`max77705_get_pd_support()`. It does not initiate a swap.
V `drivers/mfd/maxim/max77705.c` creates separate I²C clients for USBC/MUIC
(`25`), charger (`69`) and gauge (`36`), all hex. The parent is
`mfd_max77705.ko`. In V `drivers/usb/typec/maxim/` and matching headers:

| Signal | Stock interpretation and action |
|---|---|
| `BC_STATUS 08[7]` | VBUS detected. It gives no current direction. |
| `CC_STATUS0 0a[2:0]` | 0 disconnected, 1 sink, 2 source. `max77705_cc.c:583–724` updates Type-C power role and source notification, handles boost transitions and requests charger input selection on sink. Bits 7:6 report the CC pin. |
| `PD_STATUS1 0d[7]` | 0 UFP, 1 DFP while attached. Bit 4 reports PS_RDY. `max77705_pd.c:1495–1644` handles these separately and explicitly handles DFP while SNK. `pdic_max77705.ko` reads 0d at `7300–7304` and calls the role notifier at `73b0/7428`. |

**Data path.** DFP causes a MUIC attach and USB DFP notification
(`max77705_cc.c:259–282`). OTG uses `com_to_usb_ap` in
`max77705-muic.c:1399`. The [stock notifier chain](S22PLUS_FYG8_NATURAL_ATTACH_ROLE_PRODUCER_CLOSURE_H0_2026-08-11.md)
runs through `usb_typec_manager`, `usb_notifier_qcom` and `usb_notify_layer`.
The Qualcomm host callback calls `dwc_msm_id_event` at `7c8`.
The MSM state machine starts host and selects the child role
(`dwc3-msm.ko`, `dwc3_otg_start_host` at `bc7c`, V
`drivers/usb/dwc3/dwc3-msm-core.c:6510`). Stock has role switches on
both wrapper and child, a UCSI graph link, child OTG/SuperSpeed, HS host
overrides and QMP tuning. The wrapper reads `samsung,cc_dir` (GPIO 91)
for orientation. Graph wiring alone does not identify the active producer.
[Stock passive OTG storage](S22PLUS_FYG8_NATURAL_ATTACH_OTG_DISCRIMINATOR_FEASIBILITY_H0_2026-08-11.md)
demonstrated host with phone-supplied power. This question requires the opposite power direction.

### What the AP might have to send

**Measured command distinctions.** These are stock code references, not
a sequence to run. Values are hex.

| Operation | Meaning |
|---|---|
| USBC `37 / 01` | PD data-role swap request via Type-C `dr_set`. A toggle, with no direct charger write. Stock clears its queue and waits for a role event. Confirm the resulting roles independently. |
| USBC `37 / 02` or `37 / 04` | Power-role swap or manual port reversal. Either can involve source power. Exclude both. The three variants are visible at `9734`, `9634`, `9330` respectively in `pdic_max77705.ko`, also `max77705_usbc.c:368–551`. |
| USBC `0c` CCCTRL1 | Stock audio setup includes CC detection and both transition bits (`max77705_usbc.c:264–278,3789`). This is distinct from MUIC CONTROL1 and provides no demonstrated sink-only lock. |
| USBC `57`, `2e`, `32` | AUTOIBUS input-current policy, programming sink capabilities, requesting a selected source PDO. Stock PD init includes the first two (`5738`, `5b2c`). The first fixed sink PDO after the count decodes as `3601912c`, including USB communication and data/power swap capability bits. Advertised capabilities do not establish a negotiated contract. |
| USBC `54 / 00` | Stock disables automatic VBUS control during probe (`d544–d59c` after CC/PD init). The enable helper uses `02`. This is power policy even though addressed to USBC. A software flag or accepted opcode cannot certify boost off. |

**Inference.** On normal powered-first attach the phone initially sinks
as UFP. A partner-initiated DR_SWAP could leave it sinking as DFP.
The received-swap handler (`max77705_pd.c:1181–1194`) reports the event
without an explicit AP accept command. Firmware likely handles the wire
exchange. No unconditional AP data swap on attach was found. Stock also
programs policy, so autonomous acceptance or initiation after boot remains
**unknown**. If already sink/DFP, send no swap. If stable sink/UFP with
suitable PD support, an AP-initiated DR_SWAP is a possible separate
experiment. Rejection, no PD or uncertainty ends that path. A local
DWC3 role change cannot substitute for partner agreement.

### VBUS is the limiting risk

V `max77705_pd.c:594–692` can request `otg` ONLINE. The notifier can also
release reserved boost on a source event. `sec-battery.ko` forwards to
DT's `max77705-otg`. In `max77705_charger.ko`, `max77705_set_otg`
(`478c`) and the mode state machine (`39a8`) use charger **69**,
CNFG_02 OTG current limit and CNFG_00 (`b7`, low nibble, masked update
at `3d64–3d6c`). Modes A/E/F include boost + OTG, including combinations
with buck/charging. Charging indication alone cannot exclude sourcing.
The upstream K `drivers/power/supply/max77705_charger.c:489–588`
initializer unlocks and changes mode, limits and protections. Leave it
out. No charger writes, automatic VBUS changes, PDO programming or
charge-cap experiment belong in the data-path change.

K `drivers/usb/dwc3/core.c` can call legacy `otg_set_vbus(true)` if a
legacy USB2 PHY is present. The sealed DT has generic `phys`, no
`usb-phy` or port VBUS regulator. Qualcomm QSCRATCH VBUS-valid override
and SNPS PHY validity bits control internal signaling. No direct MAX boost
path was found there. Nevertheless DWC3 `host.c` clears root-port power
on entry and `drivers/usb/host/xhci-hub.c` can assert PORT_POWER later.
Board coupling, firmware defaults, inherited boost and transient behavior
through detach, PD loss, reset and recovery remain unknown.

**Do not rely on polling or a final sink snapshot to prevent backfeed.**
Before any powered mainline trial establish independent source inhibition
across those transitions, including before Linux, and verify with directional
instrumentation. Require a suitable hardware interlock if the board cannot
guarantee this. Reverse blocking alone does not prove the phone never
enabled its source. Without that assurance, remain offline.

## Smallest staged plan

1. **Operator observation on stock, if already safely connected.** Keep
   the adapter powered and leave the connection unchanged. Note model,
   original connection order, charging and Ethernet indications. With
   existing local read access only, collect the following together. Skip
   inaccessible fields. No toggles, debug enables, active bus probes,
   replug, PD removal or forced role changes.
   * Read `/sys/class/typec/port*/{power_role,data_role,power_operation_mode}`
     (brackets mark the active role), partner presence and available
     `/sys/class/usb_role/*/role`. Look for simultaneous sink, host and PD.
     Compare `/sys/class/power_supply/{otg,max77705-otg}/online` where
     exposed, battery status/current trend and the input supply. OTG online
     is cached driver state. A pre-existing directional meter is stronger
     evidence of power flow. Battery current is net of phone load.
   * From existing local logs, note the order of CC sink/source, PS_RDY,
     received DR/PR swap, outbound swap opcode and mode, DFP, boost and
     xHCI events. A pre-existing passive PD trace can identify who requested
     the swap. Missing log lines prove nothing. Stock cannot isolate what
     firmware would do without the AP.
   * Under `/sys/bus/usb/devices/` note hub and NIC VID:PID, revision,
     interface class/subclass/protocol, bound interface driver and USB
     `speed` (480 vs 5000). Link the NIC through its interface's `net/`
     directory to `/sys/class/net/<if>/{carrier,speed,duplex}`. A hub alone
     is insufficient. Record only these fields, no identifiers unique to
     the unit or network. UI alone cannot establish the swap or chipset.
2. **Offline USB2 first.** Keep the HS PHY. In a future isolated variant
   set DWC3 `dr_mode="otg"`, retain `usb-role-switch` and peripheral
   default. K `drivers/usb/dwc3/{Makefile,core.c,drd.c,dwc3-qcom.c}`
   currently excludes host/DRD objects and forces peripheral. Dual role
   registers a switch. A single role owner must correlate sink, VBUS,
   DFP and safe power state before requesting HOST through
   `usb_role_switch_set_role()`. The current mux observer lacks PD_STATUS1.
   The switch also allows userspace control, so prevent competing requests.
   NONE falls back to the default mode. Switching is asynchronous.
   Verify actual xHCI and NIC
   enumeration. Model sink/UFP, source, stale/detached and PD-loss cases
   with no source action. The [existing DT audit](../../workspace/public/src/mainline/s22plus_canary_h0/prepare.py)
   expects peripheral. Preserve it for the current board.

   Minimal **tested config delta** for both possible drivers, built in to
   avoid module staging. Narrow once the adapter is identified.

   ```text
   # CONFIG_USB_DWC3_GADGET is not set
   CONFIG_USB_DWC3_DUAL_ROLE=y
   CONFIG_USB_RTL8152=y
   CONFIG_USB_USBNET=y
   CONFIG_USB_NET_CDC_NCM=y
   ```

   USB, gadget, DWC3/QCOM, role switch, xHCI HCD/platform, NET, NETDEVICES
   and USB_NET_DRIVERS are already built in. K `drivers/net/usb/Kconfig`
   selects MII, PHYLIB, CRC32 and CRYPTO_LIB_SHA256 for r8152. Host
   cdc_ncm needs usbnet and selects CDCETHER. The sealed config has both
   drivers modular and neither in its initramfs. Built-in gadget
   `USB_CONFIGFS_NCM` serves the other end. `r8152.c` matches e.g.
   `0bda:8153` and requests revision-dependent `rtl_nic/rtl8153*.fw`
   patches. FW_LOADER is built in. Those files are absent from the archive.
   Check the exact revision and retained availability. A missing patch
   need not prevent enumeration. CDC NCM requires matching descriptors
   (typically communication interface `02/0d/00`), and a different
   chipset may require a different driver.
3. **Only after power safety and an independent control/return path are
   established**, consider observing inherited roles before any AP role
   request. Hosting displaces the same-port ACM/NCM peer and the adapter
   occupies the recovery connector. Existing service and return assumptions
   do not carry over. Prefer natural sink/DFP, check the mux, then a bounded
   USB2 host test with no boost. Verify actual NIC binding, carrier, local
   traffic and simultaneous inward power. Treat any needed mux change or
   data swap separately. No existing gadget write permission transfers.
4. **Only if throughput requires it**, restore the second PHY per K
   `arch/arm64/boot/dts/qcom/sm8450.dtsi`, enable the combo PHY with
   verified vdda-phy/vdda-pll rails, PIPE clock instead of UTMI substitution,
   SS speed and a real orientation provider. K `phy-qcom-qmp-combo.c`
   maps SM8450 to the SM8350 tables. Resolve connector routing and polarity
   in both orientations before claiming SS. Stock tuning is comparative.

**Checks.** Two isolated Kconfig olddefconfig cases with the copied
7.2.11 conf tool. Baseline reproduced byte-for-byte. The fragment changed
eight symbols including automatic MII, CDCETHER and RTL8153_ECM promotions.
Two DT inspections including one stock overlay merge, eight module hash
matches and one initramfs listing. No image build, VM or device test.
