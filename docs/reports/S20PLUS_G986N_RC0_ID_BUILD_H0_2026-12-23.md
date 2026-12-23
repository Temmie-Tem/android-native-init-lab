# Galaxy S20+ SM-G986N · 7.2.11 RAM, USB and one RC0 ID · 2026-12-23

**HOLD for the phone. The offline image passed the requested fixtures.** IYC2 and the candidate agree on L5A and L9A. Full clock equivalence is unproved. B enables a separate PHY AUX gate absent from the six stock RC0 lists. The kernel also lacks a demonstrated local thermal stop. Keep this a first-boot, attended candidate under the [lean contract](../operations/S20PLUS_LEAN_CONTRACT.md). No device action or authority here.

**Measured on the host.** Final artifacts are in `workspace/private/analysis/s20plus-y2q-7-mux-rc0-20261223/packaged/`. Only this pair is current. Earlier iterations under logs are superseded.

| File | SHA-256 |
|---|---|
| AP.tar.md5 | `f5edb4b6f59b5a0046a38152a80cec38e6c679a3564c87071d0a6213edad60b9` |
| boot.img | `09038e40432c3c7b60a44cd79a0002c8f14e51c9c65e8490670c97d39933ed92` |
| pair.json | `98fe86e9fde28c1f14f1a3caf7aa239778e61774340554425d0f56e0ca728b73` |
| Image | `754b857598fc9d819ad0d532f3ab331213fc5816146bc369af9e440fc818c163` |

**Use `return_seconds = 420` for planning.** This is my proposed host wait after transfer. The longest encoded guest deadline is 348 s. Adding the earlier 39 s overhead leaves 33 s margin. No task, grant or runner changed.

The rollback is byte-identical to the original Magisk AP paired with [run 4](S20PLUS_LEAN_RUNS_2026-12-23.md). Its AP SHA-256 is `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2` and BOOT is `d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`. Run 4’s experimental 6.18 AP is a comparison only.

## What to read

The [observer](../../workspace/public/src/scripts/revalidation/s20plus_lean.py) lines 380–434, 584–589 uses serial pattern `y2q-<nonce>` on the descriptor. The line begins `S20PLUS_Y2Q_MAINLINE_V1 id=<nonce> pid=1 `. It carries timer, connector status, first mux value, route and `Y2Q_RC0`. PID 1 freezes the first complete result or a five-second snapshot of completed steps. It repeats that line nonblocking until 150 s. No earlier banner goes to ACM.

| Observation | Interpretation |
|---|---|
| Matching descriptor, high speed and complete matching line | Evidence of this RAM PID 1 and configured USB. Check the route separately for verified switch versus already USB. Unsigned. |
| Good RC0 | Require `done`, successful suppliers, assertion, WLAN, clocks, PHY, host, root, release, LTSSM, link and CFG0. Require Gen1 ×1, `reads=1 vendor=5348 device=17525 id=0` (14e4:4475), successful reset and cleanup through `end=0`. A nonnegative PM put is allowed. |
| Bad or incomplete | Wrong ID, zero or all ones is negative. No link or wrong speed/width prevents the read. Cleanup failure defeats success even with the right ID. `pending` ends at the last published step. A mux or late skip means no ID attempt. Treat an unexpected trigger I/O error as uncertain. |
| Silent | Enumeration without a line still proves USB progress. A fragment, changed generation or silence gives no trustworthy ID. Timing may suggest a mux stage. No return cannot distinguish early failure, stuck hardware or a blocked shutdown. |

No runner change is needed for capture. Inspect the complete newline-terminated record in private `acm.json`. `LINE` checks only the prefix. Automatic RC0 classification would require a strict field and cleanup decoder. A partial first capture would require a collector change to recover.

## Source and ordering

[Recipe and fixtures](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/mux-rc0/) use private copies of B’s patched 7.2.11 sources and references. A is the PCI-off comparison in the [route](S20PLUS_G986N_WIFI_ROUTE_H0_2026-12-23.md). Both old APs predate the fix. Source base is `7bf8226f1764` plus this uncommitted variant. The unchanged [mux.h](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/mux.h) hashes to `26894c03416b7ae220493eaa1a464a1c5a8656acac652e3794fa789321683a36`.

The variant pins shipping config `3a171948fa11a18b185a3ae0fd163c37506103bc98ab44a0f94ad7c88dadb9f4`, separate VM config `6f944cdd5c37837f94a1f078385ea5c1e3f72e4a71773472b0a0d3689b88d8ca` and board `dd8cdfe856bfc814418b07e596b9570083aa2325b1c8d4f73b81059f26336331`. The board and six composed trees differ from B only by three late-match properties. Existing pins stand.

1. PID 1 creates the return thread before mounts and gadget setup. It runs the mux once. Only verified or already USB with a configured UDC admits the local trigger before 20 s. The kernel consumes it once. There is no inbound command.
2. The three platform devices exist at boot. Only the worker can match their drivers. This defers even fixed-regulator GPIO acquisition, QMP assigned clocks and RC pinctrl/domain attach. It binds the switch initially low, then QMP, then reserves RC0. The link runs outside probe. Supplier deferral is terminal.
3. Assert and verify active-low PERST on GPIO79. Enable GPIO90 and wait 200 ms. Start clocks, PHY and SID setup. Clear the root command and inbound/outbound windows. Hold reset another 100 ms. Check time before release, train once and check active Gen1 ×1. Recheck link and the three-second budget before the sole 32-bit CFG0 read. No published bus, endpoint write, BAR probe, bus master, endpoint DMA, firmware, RF or retry.
4. On returning paths disable the CFG0 window if attempted. Reassert and check reset before PHY off, controller clocks off, WLAN off, CLKREQ sleep, PHY exit and runtime put. Unwind only acquired resources. Preserve the first error and individual cleanup results. A failed reset readback or disable leaves physical state unproved.

Independent review initially held on discarded provider errors and an unbounded SID collision search. The fix records reset and supply release errors without changing PHY accounting. The two pinned SID entries hash to distinct slots, so any occupied slot fails immediately. Confirmation returned **PASS_GO for those fixes**. The final build also tightened admission to 20 s and rejects trace overflow.

## Reading the return time

The [run-4 timer](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/return.h) samples the slot at 140 s and requests Download once at `150 + 6 × slot` monotonic seconds. The slot describes USB. It cannot encode the PCI result.

| Slot | Meaning |
|---|---|
| 0, 1 | Main thread unfinished, or early exit including no UDC |
| 3, 4, 6, 7, 8, 10, 11, 13 | No chip read, unknown chip, no CC code, changed, mailbox failed, not open, uncertain write, unproved readback |
| 14–18, 19 | First failed SE0 registration word 0–4, or adapter unusable |
| 20–23, 24–27 | Verified switch, or already USB. Add 0 unattached, 1 configured, 2 other, 3 unreadable |
| 28–32 | Refused on UDC state, read, BC, CC state or CC fault flags |
| 2, 5, 9, 12, 33 | Remapped or unused. No pending-IRQ veto |

**Inferred.** Slot 21 means 276 guest seconds, about 315 s after transfer if 6.18 timing holds. Estimate a silent slot from `(elapsed − 189) / 6`. Leave ambiguous values unresolved. The [prior calibration](S20PLUS_G986N_USB_MUX_H0_2026-12-23.md) does not establish 7.2.11 timing.

## Rails and clocks

**Source and retained measurements.** These are the direct consumers on the experiment paths. GCC prefixes are implicit. No added rate or voltage request relative to B. No charger, display, storage or other regulator change. Clock gates have no independent voltage setting.

| Consumer | Requests and evidence |
|---|---|
| QMP PHY | PM8150 L5A 880 mV for PHY, L9A 1,200 mV for PLL. Both fixed limits match all six stock trees and the [stock readings](S20PLUS_G986N_WIFI_BCM4375_H0_2026-12-23.md) lines 675–686. L5A is shared with USB. |
| RC0, WLAN | PCIE_0_GDSC and logical WL_REG_ON, no voltage set. Host vdda and vddpe-3v3 lack physical supply phandles. No inferred 3.3 V rail. Stock CX/S3 level 256 is a performance vote. Effective mainline CX is unknown. |
| RC0 clocks | PCIE_0_{PIPE,AUX,CFG_AHB,MSTR_AXI,SLV_AXI,SLV_Q2A_AXI}_CLK, AGGRE_NOC_PCIE_TBU_CLK, DDRSS_PCIE_SF_TBU_CLK. All eight appear in IYC2. Stock AUX requests 19.2 MHz. Linux supports 9.6 or 19.2 and does not pin AUX here. |
| QMP clocks | Shares PIPE and CFG_AHB. PCIE_WIFI_CLKREF_EN is stock’s misleadingly named pcie_0_ldo. PCIE0_PHY_REFGEN_CLK requests the stock 100 MHz. PCIE_PHY_AUX_CLK shares the AUX source but is a separate gate absent from stock RC0. Stock explicitly lists RPMH_CXO_CLK instead. No one-to-one equivalence proved. |
| USB2 | L5A 880, L12A 1,800, L2A 3,072 mV. RPMH_CXO_CLK, CFG_NOC_USB3_PRIM_AXI_CLK, AGGRE_USB3_PRIM_AXI_CLK, USB30_PRIM_{MASTER,SLEEP,MOCK_UTMI}_CLK, USB3_SEC_CLKREF_EN and USB30_PRIM_GDSC. Stock matches the six GCC gates and rails. Master 200 MHz and mock UTMI 19.2 MHz are assigned. Stock also lists 66.67 MHz for HS. |
| SE0 | QUPV3_WRAP_0_{M,S}_AHB_CLK, QUPV3_WRAP0_S0_CLK, RPMh CX. Same three stock clocks. No new setpoint. |

The stock signal and clock names come from the IYC2 sources extracted in the earlier route work. IYC2 sources are kona-pcie.dtsi lines 46–100, kona-usb.dtsi 28–45, kona-qupv3.dtsi 20–23 and pci-msm.c 185, 961–974, 4124–4192. Stock has 11 DT clock names. Its 12 frequency words index the driver table after one PIPE entry. Linux sources are sm8250.dtsi 1359–1371, 2176–2248, 3883–3896, 4174–4220, gcc-sm8250.c 259–320, 1889–1919 and sm8250-samsung-common.dtsi 99–128, 166–185. See [USB stock cross-check](S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md) lines 519–521. Software votes cannot establish live rates, voltages or physical power loss.

## Measured offline

* One regular boot.img.lz4, valid MD5 trailer, AP 3,891,241 bytes, BOOT v2 67,108,864 bytes. Unchanged outer stock DT. Both initrds equal the new 300,637-byte archive. The static ARM64 ELF, getpid binding, nonce, anchor inputs and reader match. Seven crossed archive bindings failed.
* Image 4,872,200 bytes, runtime 5,308,416, handoff 7,452,680, output trees 116,132 each within 2 MiB. QEMU reached kernel FDT validation and returned from unflattening on **64 × 6** placements. Each output matched its board byte for byte. Ten additional positives and 23 rejection cases passed.
* 952 ARM64 mux tests included 154 short/error transfers. The real SID mapper with fake registers passed the two-entry map and both stuck-slot failures for all six trees.
* **39 full VM cases** used the packaged PID 1 with a separate model kernel, dummy USB host and gadget, modeled I²C and PON, and stubbed PCI/PHY operations. Each wrote the reason once and restarted within 5 ms of the expected guest slot under accelerated virtual time. QEMU exercised the shipping kernel directly only through early handoff.
* The run-4 status and route replay returned a frozen 388-byte success. Wrong ID, zero and all ones read once. Link failure, Gen2, wide link, drop, late link, late trigger, late USB, missing supplier, PHY failure, occupied SID and CFG0 failure read zero times. Five reset or release faults stayed negative.
* A permanently sleeping link worker froze at LTSSM and restarted at 276 s. Stuck I²C, absent UDC, no enumeration and wet connector restarted at 150, 156, 270 and 342 s. Wet made no switch write. The no-UDC fixture prevented virtual controller creation.
* All 28 ACM cases produced identical repeated records, at most 392 bytes per line. The actual observer function with simulated I/O accepted every first capture. Missing newline and wrong descriptor controls failed. One read coalesced two identical short refusals.
* Evidence beside packaged/ includes logs/check-vm.log, logs/matrix.log, logs/audit.log, logs/sid.log, logs/mux-test.log, VM logs, configs, maps, images and stage metadata. The full placement evidence is compressed in logs/placement-evidence.tar.zst. The private source snapshot and digest list are under source/. Initial host diagnostics needed a VM console descriptor and a checker that understood coalesced lines. Neither change touches the phone kernel.

**Untested.** Physical 7.2.11 boot, DWC3, clock and supply readiness, link, read survival, thermal protection and Download return. A sleeping link thread cannot finish cleanup. Linux waits for probes in drivers/base/core.c at device_shutdown. The independent timer cannot recover from an early hang, fatal bus fault or Linux shutdown waiting on a wedged supplier probe. THERMAL and WATCHDOG remain off. No station or server claim.

## Useful later

External comparisons checked 2026-12-23. For undated project pages this is the observation date. Except for the S20 series and PERST archive, comparisons use search-index excerpts. [Direct lore](https://lore.kernel.org/) was unavailable and the [postmarketOS wiki](https://wiki.postmarketos.org/) returned a bot check. No public y2q B1 erratum was verified.

* **Confirmed in source.** [S20 series, 2025-09-05](https://lists.openwall.net/linux-kernel/2025/09/05/1790) and [reserved pins, 2025-09-28](https://lists.openwall.net/linux-kernel/2025/09/28/95) agree with local x1q/r8q common inclusion and the fingerprint exclusion. Keep both reserved ranges.
* **Confirmed in source.** [Linux-next 4cb4c834](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/4cb4c8342b4e231c3b1f047b3b8ad0b5835959dd/drivers/pci/controller/dwc/pcie-qcom.c) and [discussion, 2026-09-08](https://lists.openwall.net/linux-kernel/2026/09/08/618) account for provider cell count. A uses four cells. B and this image handle five. Verify SID readback before any future DMA.
* **Confirmed in source.** [Apple/Asahi selection, 6bad3eea](https://git.zx2c4.com/linux-dev/commit/drivers/net/wireless/broadcom?id=6bad3eeab6d3d051465d776da35ae37e1f72af34) matches local brcmfmac/pcie.c 2267–2302. Reuse board selection with IYC2 assets. [Android DHD, android-16.0.0_r0.0](https://android.googlesource.com/kernel/google-modules/wlan/bcmdhd/bcm4383/%2B/refs/tags/android-16.0.0_r0.0/dhd_pcie.c) agrees with IYC2 dhd_pcie.c 738–762 on excluding 4375 from MSI. Plan INTx separately from GPIO150.
* **Comparisons only.** [OnePlus 8 Pro, 2024-11-22](https://gitlab.com/sm8250-mainline/linux/-/merge_requests/8) and [S20 FE](https://github.com/ben443/r8q-linux) report ath11k. [S22](https://githubhelp.com/cammo1997/SM-S901E-Linux-Part-Working) reports a five-cell SID issue with WCN6855. Compared with the local PCI ID and map. Their radio stack does not transfer.
* **External only.** [Tab S8+](https://github.com/aaronsb/sm-x800-linux) reports postmarketOS and WLAN SSH. [Docomo S20](https://zenn.dev/yokotoku/articles/38d70b71781037?locale=en) cites an x1q postmarketOS boot. [LineageOS Tab S7](https://lineageos.github.io/lineage_wiki/devices/gts7lwifi/) lists 4.19. The [Note20 Ultra](https://github.com/Glaysia/c2q-arch) text describes r8q. No y2q verification.

## Traps seen elsewhere

* **Confirmed locally.** [S22+ experiments](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md) lines 2390–2416, 2703–2710 and 3148–3179 found early GPIO drive, PHY power-count imbalance and zero IOCTL reply buffers despite interrupts. B had the first exposure. Its Qualcomm loop already unwinds only powered ports. Reserve reply IDs before station work.
* **Plausible later.** [S22+ completion tests](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md) separated early IRQs from stale markers. [Exynos BCM4375](https://github.com/Bentlybro/z3s-mainline-linux/blob/main/kernel/drivers/wifi-brcmfmac/README.md) reports scan without EAPOL M1 until host capabilities were advertised. Compare the [local ABI analysis](S20PLUS_G986N_WIFI_ROUTE_H0_2026-12-23.md). The cause is unproved on y2q.
* **Contradicted as blanket fixes.** The [PERST proposal, 2025-08-19](https://lkml.iu.edu/2508.2/03328.html) discusses an added delay. Local pci-host-common.h lines 65–69 wait after training only above Gen2. This Gen1 path keeps the pre-release hold. The [L1SS erratum, ced835ae](https://kernel.googlesource.com/pub/scm/linux/kernel/git/arighi/linux/%2B/ced835ae1f62c5a316a4229dde5762c63d0ac27b) concerns suspend resume, absent here.
* **Contradicted on BCM4364.** [7ed5dce5](https://git.ti.com/cgit/ti-linux-kernel/ti-linux-kernel/commit/drivers/net?id=7ed5dce55fa8393972b1bf2bf5af1c818c5e7dc2) corrected receive-only DMA mapping because firmware also read those buffers. Local msgbuf.c 296–330 leaves the direction zero. Keep translations on and check B1 separately.
