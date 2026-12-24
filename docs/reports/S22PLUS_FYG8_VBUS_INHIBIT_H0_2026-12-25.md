# S22+ FYG8 · Can Linux prevent VBUS sourcing? · 25 December 2026

**HOLD. Keep the powered adapter off mainline. No AP or import.** The new [GENI guard](../../workspace/public/src/mainline/s22plus_usbeth_h0/sink/g0q_guard.h) blocks Linux payload writes on the power bus. It cannot prevent an inherited or autonomous source, or cover time before Linux. A modeled pulse between two clean reads demonstrates the gap. No evidence here shows such a pulse occurred on the phone. No charging setting changed.

The operator now identifies the NIC as **AX88179A family**. This supersedes the [24 December Realtek assumption](S22PLUS_USB_HOST_ETHERNET_SINK_H0_2026-12-24.md) for this task. The NIC model cannot identify the dock's PD controller. Neither the other phone's charging icon nor the laptop's final Sink role establishes the S22+ transition. No capture of this pairing was found.

## State table

Hex status values below are data, not bus locations. Power direction requires a signed measurement at the phone connector. The mainline guard leaves HOST disabled in every row.

| Phone state | Evidence and decision |
|---|---|
| PC, Sink/UFP | **Confirmed** in six stock P319 reports with Sink and Device selected. Eight mainline captures have 61 retained VBUS-present Sink events and three disconnected events. These are PC controls. |
| Powered adapter first, Sink/UFP | **Plausible.** External Source offers Rp, phone presents Rd. A charger on the input need not power the upstream port. No attach is also possible. No host request. |
| Powered adapter, Sink/DFP | **Desired, unmeasured.** A successful DR_Swap can change data roles without changing VBUS direction. Require external power, DFP, wired input and uninterrupted source inhibition. USB host and Ethernet remain unproved. |
| Source/DFP then Sink/DFP | **Reject** even if the final state looks perfect. A successful PR_Swap can produce this sequence. A [passive stock accessory](S22PLUS_FYG8_NATURAL_ATTACH_OTG_DISCRIMINATOR_FEASIBILITY_H0_2026-08-11.md) worked with the phone supplying power. |
| Sink indication with local boost, or Source/UFP | **Contradicts** using the CC or data role alone. Reject. Local VBUS can satisfy a voltage detector. Neither input status nor cell current excludes simultaneous output. |
| Charger removed, reset, interrupted negotiation or detached | **Unknown.** A new attach, hard reset or power-role change can invalidate prior samples. No cached permission. Test the whole interval including Download. |

## What actually controls the port

**File checks.** Reapplied FYG8 overlay 10 to stock tree 0. The enabled MAX77705 PDIC has role-swap support. PCA9481 shares that controller. The first of four sink PDOs decodes to fixed 5 V, 3 A, USB communications, dual power and dual data role, FRS field zero. The PDO describes a capability. Actual draw remains unknown. Samsung `max77705_pd.c` 520–551 sends the array. Checked against Linux 7.3.11 `include/linux/usb/pd.h` 317–334 and the [USB-IF FRS table, checked 2026-12-25](https://www.usb.org/sites/default/files/D2T2-1%20-%20USB%20Power%20Delivery.pdf#page=24). No advertised fast swap in that PDO. Firmware defaults at power-up remain unknown.

| Register or control | Legal interpretation and limits used |
|---|---|
| CC_STATUS0[2:0] | 0 unattached, 1 Sink, 2 Source, 3 audio, 4 debug, 5 error, 6 disabled, 7 reserved. Only 1 describes a sink sample. [7:6] pin, [5:4] current indication, [3] VCONN. CCCTRL1[4] SrcSnk and [3] SnkSrc are both set with [0] detection in Samsung USBC line 3789. No verified sink-only lock or readback. |
| BC_STATUS[7], PD_STATUS1 | VBUS detected, separately DFP bit 7 and PS_RDY bit 4. PD_STATUS0 is a last event. All 256 values are telemetry. Never require one fixed message or the entire byte. INT_OK[6:5] reports wired/wireless input. DETAILS_00[6:5] value 3 means wired valid. CNFG_12[5] selects wired input. |
| CHG_CNFG_00[3:0] | Samsung's 16-entry table overrides naive bit tests. 0–3 off, 4 buck, 5–7 buck and charge, 8 boost/UNO, 9 boost, A boost/OTG, B reserved, C/D buck with boost/UNO, E/F buck with boost/OTG. Bit 3 marks boost in defined modes, bit 1 is overloaded. Bit 4 is watchdog. Only 4–7 qualify as buck without boost. No mode writes. |
| PCA9481 DEVICE_3_STS[7:6] | 0 shutdown, 1 standby, 2 active forward, 3 switching/reverse. SC_CNTL_3[7] forces standby. [6:5] selects 2:1, 1:2, forward 1:1 or reverse 1:1 respectively. Only 0/1 status qualifies as inactive. No phone replay for these bytes or the converter ID. Any unknown leaves host blocked. |

**Vendor evidence.** FYG8 `include/linux/usb/typec/maxim/max77705.h` 145–196,366–374,430–455, charger header 119–164, charger C 1425–1561 and PCA9481 header 118–125,234–237,362–371. Rechecked shipped PDIC and charger symbols against the [stock module analysis](S22PLUS_USB_HOST_ETHERNET_PD_H0_2026-12-23.md). A buck state can transition directly to E or F.

**Swap details.** [USB Type-C 2.0, August 2019, p.161](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019.pdf#page=161) and local `pd.h` distinguish wire DR_Swap, PR_Swap and VCONN_Swap (decimal 9/10/11) from MAX received events (hex 07/08/09). VCONN supplies cable electronics. Either capable peer may request a swap. Request, acceptance and final state are separate. No trace identifies this dock's requests or whether firmware accepts them unaided.

Samsung `max77705_pd.c` 1181–1195 reports received requests. At 1299–1315 event 1C deselects CHGIN and 1D requests source power. Lines 594–708 include reserved boost and a conditional direct-charge branch. `max77705_usbc.c` 194–262 can re-enable VBUS after a source hard reset. Disabling auto VBUS queues factory command 54 with data 00 and changes a software flag. Data 02 enables it. It does not verify hardware inhibition. CHGPROT guards configuration access. Neither that field nor OTG current limit is an output kill switch.

**Contradicted on 7.3.11.** The stock chip is PASS2. `drivers/mfd/max77705.c` 103–112 admits PASS3 only. Its cells omit PD policy. `drivers/power/supply/max77705_charger.c` 489–588 unlocks protection and changes mode, timers and limits. Do not enable it. [Upstream 42a947779e7d](https://lkml.iu.edu/2612.2/13949.html) admits PASS2 too. That probe change is absent locally and supplies no source interlock. A future kernel needs this audit again.

## Kernel experiment and evidence

[Patch](../../workspace/public/src/mainline/s22plus_usbeth_h0/sink/geni.patch) for the pinned peripheral-only 7.3.11 tree. Only the verified GENI node may probe in this variant. It is the sole enabled GENI I²C node in the retained board. Both FIFO and GPI sit behind one filter. It reconstructs a single selector plus exact-width read from a closed table, including existing gauge reads. No raw write, mailbox, interrupt-latch read, role setter, charger change or unlock. The normal USB mux command would also be blocked. This variant is for observation only. It cannot clear boost already on.

A root read of `g0q_snapshot` takes two passes under the adapter lock. The chip identity is 21 with revision low bits 2. Invalid transfers, faults and state refusals name the check, measured value and limit. A matching sample still reports **host blocked**. Sampling tests only configured buck and inactive conversion. PD, input and fault bytes are diagnostic. No elapsed-time cutoff is presented as electrical protection. No independent inhibit sensor exists. Missing, stale or partial data can never grant access. Scope ends at this observer. Revisit only with new hardware evidence or a changed board, firmware or controller path.

| Replay | Measured result |
|---|---|
| [Eight original receipts](S22PLUS_L3_CHARGE_CAP_H0_2026-12-18.md) | Rehashed and decoded 64 events. Sink BC/CC0 = 82/A1, detach = 00/00. All classified correctly. |
| Nine fixed P303/P319 stock captures | 66 dump occurrences, including overlap. CNFG_00 = 14 in 51 and 15 in 15. CNFG_12 read 60 or 68. Both input selections were set in each case. INT_OK was DF or 9F. A selection is not live input proof. Two BC/CC0/CC1/PD0/PD1 snapshots = 82/A1/09/19/47. Last event 19 means hard reset sent. The [earlier predicate](../../workspace/public/src/mainline/s22plus_usbeth_h0/role.c) would reject nonzero CC1 or PD0 other than 01. These values alone cannot prove a fault. |
| ARM64 QEMU | 838 checks, 103 named refusals, 28 transfer fault positions, all 16 modes, eight CC codes, changed mode, malformed writes and SMBus paths. Zero prohibited transfers reached the model. Six negative log controls failed as intended. |

Only recorded fields were replayed, with synthetic remaining inputs. The cohorts are separate. The stock register dump loop does not check every read result. No physical direct-converter, timing or powered-dock proof. A model-only agent changed mode 5 → E → 5 between reads with zero Linux transactions. Both samples passed. This is a counterexample to polling as prevention.

[Reproduce](../../workspace/public/src/mainline/s22plus_usbeth_h0/sink/check.sh) with its seven local arguments. The patched controller cross-compiled separately. The retained Image `796148ea7265` ran the patched algorithm and sysfs reader in a test module over a RAM transport. GENI hardware was outside the test. One 768 MiB guest, 45 s deadline, no NIC, no disk. Logs, config, map and hashes under `workspace/private/analysis/s22plus-fyg8-vbus-h0-20261225/`. No full kernel build, device access or import.

## Before any adapter · proposed test only

1. **First resolve the electrical gap.** Establish a documented hard inhibit across reset or a fail-independent protected input fixture. Verify it off-phone against a controlled reverse source. A series blocker can protect the powered peer while masking a phone drive attempt. Measure both sides. Never directly oppose two live supplies.
2. **Smallest phone baseline.** After separate review, one 90 s RAM-only peripheral boot. Keep the same PC connection through a prequalified transparent bidirectional analyzer from before departure to restored Android. No adapter. Use local thermal and return deadlines, readback from an isolated worker, and authenticated Wi-Fi diagnostics independent of the port. Omit the mux writer. Model USB loss, missing WLAN, read stalls and timed return before packaging. No manual unplug. On danger isolate power first.
3. Correlate CC, PD messages, phone-side voltage, signed current and switch state across boot, steady state and Download. Calibrate zero, polarity, resolution, sample bandwidth and gaps first. Source, boost, reverse indication or missing coverage stops the trial. An uneventful PC run only bounds that PC case.
4. To exercise the dock-like transition **without the dock**, use a protected programmable PD peer and independent source-disable evidence. Challenge data swap, power-swap rejection, reset and supply loss. Confirm no drive even before Linux. Do not try a live adapter on the strength of one trace.
5. A reviewed ordinary attended [lean BOOT](../operations/S22PLUS_LEAN_CONTRACT.md) baseline can cover a continuously bound PC with current scope and demonstrated return. PMIC and changed return/guardian paths require independent review before use. Peer substitution, power interruption or cable handoff is outside that connection rule. It needs a separate operator-approved, reviewed recovery arrangement. No guest storage writes. Neither an ordinary BOOT grant nor software readback authorizes connecting the adapter.

## Useful later

* [ASIX specifications, checked 2026-12-25](https://www.asix.com.tw/en/product/USBEthernet/High-Speed_USB_Ethernet/AX88179A) and [net-next v21, 2026-11-14](https://lists.openwall.net/linux-kernel/2026/11/14/828) point to USB2 high speed and default CDC-NCM. Local `cdc_ncm.c` 2128 matches that class. Both NCM and legacy ASIX are modules in the retained config. Confirm descriptors later. No NIC or PD traffic tested.
* [Linux-next Type-C ABI](https://docs.kernel.org/next/admin-guide/abi-testing-files.html) and [Asahi USB-PD](https://asahilinux.org/docs/hw/soc/usb-pd/) checked 2026-12-25. The former separates roles and capabilities as on stock. The latter illustrates vendor-specific mux commands only. [Samsung, LineageOS and Qualcomm port comparison](PHONE_SERVER_PRIOR_ART_2026-12-23.md) supplies no FYG8 inhibition proof.

## Traps seen elsewhere

* [Tab S8+ postmarketOS, checked 2026-12-25](https://github.com/aaronsb/sm-x800-linux) reports role changes and VBUS drive. [Related ADR 003, 2026-09-23](https://github.com/ben443/sm-x700-linux/blob/main/docs/architecture/003-max77705-charger-gauge-pd-ownership.md) reports no attach on one powered dongle. Neither reproduces this board or adapter.
* [P316](S22PLUS_FYG8_P316_MAX77705_SYNC_PROBE_CONTRADICTION_INCIDENT_2026-08-12.md) lost the parent before measurement. [FYG8 mux](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) needed an actual command. [Air60](S22PLUS_AIR60_H0_2026-12-24.md) explains why missing thermal evidence over WLAN cannot mean safe return. Keep each failure distinct.
