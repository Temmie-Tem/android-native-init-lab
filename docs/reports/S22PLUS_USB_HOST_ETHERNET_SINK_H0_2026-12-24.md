# Charged USB2 Ethernet without a PC · 24 December 2026

**HOLD for the mainline trial.** Prefer external power first, inherited Sink + DFP and one DWC3 transition. Transient sourcing and return with the port occupied remain unverified.

**Operator evidence.** RTL8153B with charger input and a 100 Mb/s router make USB2 adequate. Another Android phone charged during LAN use. The laptop reported Sink. Neither measured the initial role on FYG8 or IYC2.

## Stock comparison

[Logger](../../workspace/public/src/mainline/stock_usb_pd_h0/stock_pd.c) and [fixture](../../workspace/public/src/mainline/stock_usb_pd_h0/test_stock_pd.py). [Exact start, timed swap, collection and cleanup](../../workspace/public/src/mainline/stock_usb_pd_h0/README.md). Compare powered-first and adapter-first separately per phone. Stock may source during the second arm. Host only, no USB access.

Host tests passed detached sampling, bounded ARM64 event replay, output privacy and 2,411 role decisions each on x86-64 and ARM64. The static ARM64 logger rebuilt byte-for-byte. Actual Android permissions and persistence after disconnect remain untested.

## Reading the trace

Elapsed milliseconds come first. Role and OTG samples are 100 ms apart, other fields about one second. Use k_us for event ordering. Brackets select the active role. Look for repeated agreement across sequential reads. An omitted row, `?`, kmsg loss or a time gap leaves the interval unknown.

| Evidence | Meaning |
|---|---|
| Attached active source, CC_SOURCE, DFP_SOURCE or UFP_SOURCE, even once | Source role observed. Count it even if charging follows. Reject that order for a never-source boot. PR_TO_SOURCE or VBUS_REQUEST=1 is already a stop signal, though a request alone cannot prove output. |
| OTG online or MAX_MODE a/e/f | Cached output request or logged boost + OTG mode. Reject. Modes 8/9/c/d can also boost. Mode b is unknown. Only consider 4/5. No electrical current measurement is implied. |
| Sink + host, partner present, PD mode, PS_RDY, USB role host and r8152 carrier | Candidate state. Use current PDO number with its matching capability row. PPS requests and advertised maxima do not establish delivered current. If absent, contract details remain unknown. |
| Sink + device | No agreed host role. DR_SWAP_RX suggests a partner request. AP_INTENT is logged before transmission. Require an actual role transition. |
| Host but no NIC, NIC without carrier, or charging but no PD | Respectively investigate mux/USB2/enumeration, cable/link, or default Type-C/BC power. Do not force host. |

**No source seen is inconclusive.** Capture PD and signed VBUS current on the phone side from before insertion through charger changes, boot, reset and detach. Align CC source, PR_SWAP and DR_SWAP with measured current. State the instrument resolution and any dead time. A backflow blocker can hide a local boost attempt.

## Ownership and inheritance

**Confirmed in retained files.** Both boards use MAX77705. [FYG8 stock binding](S22PLUS_FYG8_NATURAL_ATTACH_ROLE_PRODUCER_CLOSURE_H0_2026-08-11.md) and [module study](S22PLUS_USB_HOST_ETHERNET_PD_H0_2026-12-23.md) agree with the shipped PDIC, charger and Qualcomm notifier strings checked here. [IYC2](S20PLUS_G986N_USB_MUX_H0_2026-12-23.md) has MAX and role-swap support in all six merged trees. The Qualcomm PD PHY and SMB5 are disabled in all six. Stock IKCONFIG enables CCIC_MAX77705 and excludes QPNP_SMB5 and UCSI. PM8150L supplies the IRQ GPIO. **Contradicted** — PM8150B owning CC on this S20+.

* **Vendor source.** FYG8 `drivers/usb/typec/maxim` and G986N KOR 13 `drivers/ccic` respectively, `max77705_cc.c` 583–724 / 678–864 and `max77705_pd.c` 1181–1195,1495–1644 / 1016–1026,1297–1416. MAX reports CC, PD messages, readiness and data role. Both support DFP while sinking. A powered dock can start the phone as Sink/UFP and swap data roles only. Starting Source/DFP then swapping power gives the same final state but fails this test. The received data swap path records or notifies without an AP accept command. **Plausible** firmware handles the wire exchange. Autonomous initiation, acceptance after reset and persistent policy remain unproved.
* **AP work.** `max77705_usbc.c` 368–416 / 401–449 separates data swap, power swap and manual reversal. Stock configures capabilities and automatic VBUS policy, requests PDOs, routes D+/D− and starts host. IYC2 `usb_notifier_qcom.c` 120–131,403,498–510 and `dwc3-msm.c` 3471,4502,5095 confirm the chain. With the notifier enabled, host does not imply pre-boost. A reserved source request can still drive OTG. OTG files can share one cache. Cell current is net. MUIC vbus_value is a coarse bin, also zero on error.
* **Handoff.** Both MUIC shutdown paths request OPEN (max77705-muic.c 2723 / 2650). USBC shutdown can reset MAX (FYG8 4033–4087, IYC2 4092–4120). [FYG8 boot firmware](S22PLUS_BASE_V2_CHARGE_RISK_H0_2026-12-18.md) and [IYC2 firmware](S20PLUS_G986N_SERVER_BASICS_H0_2026-12-23.md) can reconfigure charging. A warm restart, Download exit and cold charger insertion are different tests. Even with uninterrupted external power, inherit only what fresh reads show.

## One proposed S22+ image, attended only

1. Rechecked [USB2 variant](S22PLUS_USB_ETHERNET_BUILD_H0_2026-12-23.md) Image `fb516ebe372a`, config `813373b90c4d`, DT `2a225492a4a4`. DRD, xHCI and r8152 are built in. Keep its [two host refusals](../../workspace/public/src/mainline/s22plus_usbeth_h0/peripheral-only.patch) intact. Make a new variant with one gated kernel path, no gadget, mux commands, user setter, debugfs or OTG fallback.
2. Bring up [run 19](S22PLUS_LEAN_RUNS_2026-12-23.md) Wi-Fi with RX ID zero reserved, PC-bound SSH and local thermal, watchdog and return deadlines. Move observation and permission off USB. Model missing WLAN, stale power, blocked host worker and unexpected reboot first.
3. **Boot attached.** Transfer needs the PC. Use one image twice. First boot stays passive. Only after confirmed transfer and authenticated WLAN, exchange cables under uninterrupted custody and external power protection. Request one approved ordinary restart with the powered adapter attached. Require a new boot identity and a fresh one-use WLAN permit. This tests warm inheritance. Missing permit means timed Download, never automatic restart or reuse.
4. **Before, during and after**, use one serialized meter. Require [role.c](../../workspace/public/src/mainline/s22plus_usbeth_h0/role.c) chip identity and duplicate matching reads within 50 ms. Require one CC pin, Sink without faults or VCONN, DFP + PS_RDY, sink-ready message, BC VBUS, wired CHGIN selected/OK/detail 3, WCIN absent and CNFG_00 low nibble 4/5. On FYG8 check PCA9481 DEVICE_3_STS bits 7–6 for shutdown/standby and SC_CNTL_3 for no reverse mode (vendor header 118–125,234–237,362–371). IYC2 needs its own PCA9468 decoder. No IRQ latches or writes.
5. **Refuse** stale, missing or conflicting evidence. These readings establish configured boost-off only at sample times. The decision lacks a live independent source-inhibit and direction witness. Require both through reset. Even CONTROL1 read uses mailbox writes. Leave the mux untouched. Confirm internal QSCRATCH validity and xHCI PORT_POWER changes cannot drive external VBUS.
6. Only then request DEVICE → HOST once. Verify xHCI, USB2 enumeration, r8152 and carrier. Linux 7.2.11 `r8152.c` 9928,9964 selects rtl8153b-2.fw for RTL_VER_09. Stage the matching private patch. Isolate Ethernet with a reserved address, no forwarding or discovery, ARP and one bound gateway echo only. Report driver, link, counter delta and matched reply over WLAN. On failure or loss of coverage stop without retry. No NIC leaves routing unresolved.
7. **Handback.** Rehearse 300 s per boot within 900 s total. PID 1 requests Download locally even on refusal. There is no restore through this adapter. On confirmed Download with no transfer active, remove the adapter at the phone and reconnect the original cable to the same PC port. Leave it there. No keys if already in Download. The original owner must see a fresh bound endpoint, restore original BOOT once and verify new Android boot and health.
8. If absent, stop and preserve that owner. With a safe powered-off phone, family fallback is both volumes while connecting PC USB, release at Warning, short Volume Up to Continue. Never long-press to unlock. Rehearse FYG8 timing and re-enumeration first. The [contract](../operations/S22PLUS_LEAN_CONTRACT.md) requires continuous connection. The [runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py) binds port and deadline. Download has no handset serial. Review custody, swap, restart and observer changes before use. No policy or runner changed.

## Detached server priorities

| Order | S22+ | S20+ |
|---|---|---|
| 1. Safe power and dark screen | [Panel r4](S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-08.md) works. [Charge stop](S22PLUS_CHARGE_STOP_H0_2026-12-23.md) needs physical stop, resume and fault proof. | [Runs 29–31](S20PLUS_LEAN_RUNS_2026-12-23.md) proved thermistor and 7.2.11 panel off. Charging off observed. Gauge 100.01% blocked extension. Validate bounds and controlled resume. |
| 2. Hang and crash | Runs 2/4 show panic restart to the same image then Download, and armed finish. [Early arm](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md) timing is virtual. Prove bite destination and early coverage. | [APSS watchdog](S20PLUS_G986N_WATCHDOG_RETURN_H0_2026-12-23.md) design only. Test arm/feed/disarm, panic, real bite and dump diversion. Timer needs a running kernel. |
| 3. Local restart and outage | [Signed rescue](S22PLUS_SIGNED_RESCUE_PROTOTYPE_H0_2026-12-23.md) is a host model. Remove PC lease dependency only with local health and bounded failed-boot fallback. | Prove ordinary restart, bounded failure counter and independent rescue. Neither phone has proved service restart after battery exhaustion and power restoration. Test charger-only mode and boot loops separately. |
| 4. Persistent evidence | Keep dump reservations until [storage](S22PLUS_L2_STORAGE_H0_2026-12-23.md) and crash retention are qualified. | [Stock pstore](S20PLUS_G986N_PSTORE_READINESS_D0_2026-09-05.md) metadata only. Run 32 read one block. Both need warm-reset retention tests and separately authorized power-cut-safe logging. |
| 5. Longer stay | [12 h](S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) used PC contact. Repeat detached with link loss and charger interruptions. | First prove one hour dark with fresh health data. Then extend both under low load, with local recovery independent of DHCP or SSH. |

## Useful later

Undated links checked 24 December 2026. No external source tested this adapter on either phone.

* [USB-IF Type-C 2.0, August 2019, p.161](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019.pdf#page=161) separates DR_SWAP and PR_SWAP. [Linux-next Type-C ABI](https://kernel.org/doc/html/next/admin-guide/abi-testing-files.html) distinguishes roles and capabilities. Both checked against vendor code and local 7.2.11.
* [SM8250 elish patch, 2023-11-26](https://lists.openwall.net/linux-kernel/2023/11/26/37) and [SM8450 HDK GLINK, January 2023](https://lkml.rescloud.iu.edu/2301.3/07152.html) show alternative owners. Checked local DTS. Elish now says dual. [Linux-next b75c565795d0](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/b75c565795d0c1f99037362ecba301e2ab875dce/arch/arm64/boot/dts/qcom) and local S20, S20 FE and S22 siblings do not supply these Plus boards.
* [Tab S8+ postmarketOS](https://github.com/aaronsb/sm-x800-linux), [Asahi PHY, November 2022](https://asahilinux.org/2022/11/november-2022-report/) and [Tab S7, LineageOS and Note20 comparison](PHONE_SERVER_PRIOR_ART_2026-12-23.md) are leads only. No comparable never-source trace found. [Family Download guide, 2026-04-19](https://www.thecustomdroid.com/samsung-galaxy-download-odin-mode-guide/) is unverified on the occupied port.

## Traps seen elsewhere

* [Tab S8 ADR 003, 2026-09-23](https://github.com/ben443/sm-x700-linux/blob/main/docs/architecture/003-max77705-charger-gauge-pd-ownership.md) reports local boost despite sink indication. Plausible against Samsung modes, no local reproduction. [Ramoops v6.4](https://docs.kernel.org/6.4/admin-guide/ramoops.html) needs retained RAM. Only stock metadata checked on IYC2.
* [December 22 DWC3 patch, lore archive mirror](https://lore-kernel.gnuweeb.org/b4-sent/?t=20261222215737) flags old-role override logic. Confirmed in local dwc3-qcom.c 561–585,689–698. DEVICE → HOST clears it, NONE → HOST can set it incorrectly. [RTL8153B high-speed fix, 2020-01-21](https://lists.openwall.net/netdev/2020/01/21/121) matches local r8152.c 4426,6718. Check [link status fix 85b4bc79dde7](https://www.kernel.org/pub/linux/kernel/v7.x/ChangeLog-7.3.4) if speed is initially unknown. No explicit BMSR read found in the local driver.
* S22+ run 20 stalled at 976 packets when RX ID zero returned. The [first soak](S22PLUS_V2_SOAK12H_RUN1_2026-12-17.md) lost one SSH banner while HTTP worked. Neither an SSH miss nor a missing gadget proves a reboot. [Early ACM](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md) overflowed and FSA reads failed. Preserve the earliest power samples in RAM before Wi-Fi starts.
