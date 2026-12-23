# S22+ server throughput · SM-S906N g0q FYG8 · 23 December 2026

**Decision.** Measure plain TCP and interconnect requests on the unchanged kernel first. Then test two demand-driven bandwidth monitors alone. Keep CPU settings, L3, USB speed and Wi-Fi firmware fixed.
Try the separate NCM timer fix only if phone transmit stalls or loses flushes. Check the wired hop before tuning Wi-Fi. No handset action or delivery build here.

## Evidence and limits

| Operator measurements today, armed RAM Debian | Interpretation |
| --- | --- |
| Idle 36–39 °C. Loaded clusters 1.78 / 2.42 / 2.84 GHz | Consistent with [earlier scaling](S22PLUS_CPU_DVFS_2026-12-14.md). CPU frequency says little about DDR. |
| 512 MiB fill 0.45 s, verify 0.18 s, memset 3.0 GB/s | Fill and verify imply 1.19 and 2.98 decimal GB/s. They are different loops. First touch, core and cache traffic matter. |
| SSH over USB HS, 36.5 MB/s in and 4.4 out | 8.3× asymmetry. Direction is relative to the phone. |
| SSH over WLAN, 11.1 MB/s in and 11.3 out | 88.8 / 90.4 Mbit/s. No simultaneous PHY, IRQ, NTB or clock sample. |

The S20+ 0.3 GB/s low-vote result motivates a test. Neither it nor a projected single-core 10 GB/s establishes a g0q target.
**Checked locally.** Image, embedded config, DTB, init and Zstd archive match the [resident report](S22PLUS_RESIDENT_INTEGRATION_H0_2026-12-23.md). Its handset status predates today's operator readings.
[Build inputs](../../workspace/public/src/platform/base_v2/perf/check.sh) select the retained ACM source, resident ram30 config, ram30-armed DTB and saved FYG8 live FDT. No live logs were read.

## Memory · source-derived votes

The ACM `sm8450.dtsi`, CPUFreq, LLCC, BWMON, NCM, u_ether and DWC3 gadget files match the retained upstream 7.2.11 files byte for byte. The local SM8450 ICC and BCM voter files differ.
The compiled tree has 11 enabled interconnect providers. Storage drivers including UFS are off. The following are Linux requests in decimal kB/s, conditional on successful probe, active paths and synchronization.

| Path | Armed image |
| --- | --- |
| CPU → DDR, CPU → LLCC | No CPU bandwidth client. All eight CPUs lack `interconnects` and `operating-points-v2`. No CPU `opp-peak-kBps`. |
| CPU → L3 | CPU EPSS is present. No EPSS-L3 provider or CPU vote. `INTERCONNECT_QCOM_OSM_L3=m` is absent from the 13 shipped modules. Hardware policy remains unknown. |
| System cache | `QCOM_LLCC=y`, DT enabled. `llcc-qcom.c:sm8450_data` requests CPUSS slice 1 at init with a 3,072 KiB cap. Slice allocation does not set bandwidth. |
| USB | `dwc3-qcom.c` selects HS from DT. USB→DDR requests 240,000 average and 700,000 peak. Apps→USB config requests 0 / 40,000. |
| Wi-Fi RC0 | PCIe→DDR peak 984,500 before training, 500,000 at active Gen2 ×1 or 250,000 at Gen1. CPU→PCIe config peak 1. [Guest controls](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-wi-fi-host-stop-before-pcie-training) reproduced these transitions. |
| Other | GENI I²C memory average 100 at default 100 kHz while enabled. SCM requests peak UINT_MAX around selected calls and releases it. GPU and MDSS are disabled. |

`gem_noc` and `mc_virt` are enabled with SM8450 RPMh ICC built in. Normal AP traffic can traverse chm_apps → qns_llcc → llcc_mc → ebi. USB and PCIe reach the same memory sinks.
`icc-rpmh.c` sums averages and takes maximum peaks per bucket. USB and active Gen2 alone therefore give 700,000 peak at EBI. This is neither a measured clock nor a bandwidth ceiling.
`bcm-voter.c` divides peaks by bus width and averages by width × channels. SH0 and MC0 keep a minimum active/wake vote when empty. ACV is an enable mask.
`core.c:icc_sync_state` waits for the provider count before removing initial INT_MAX constraints. Earlier LPASS-delay tests kept them high. Check actual aggregates first. A pending sync can invert the low-vote diagnosis.
[ML034 → ML035](S22PLUS_MAINLINE_ML035_BCM_ALIAS_H0_2026-11-10.md) reproduced an unused display producer zeroing SH1. The retained tree removes six alias BCMs. [USB admission passed](S22PLUS_MAINLINE_ML035_RUN_2026-11-10.md) before a separate UFS stop. Preserve that correction.
`qcom_icc_set` ignores the BCM commit return. An accepted request or tracepoint alone cannot prove a hardware change.

### Why the gap exists

[Initial bring-up](S22PLUS_MAINLINE_RAM_CANARY_H0_2026-10-27.md) chose upstream's small r0q board plus the port config. The full port's extra votes never came across. Both monitor and L3 tristates are inherited. No deliberate DDR cap or failed g0q BWMON trial was found.
`QCOM_ICC_BWMON=m` is unpackaged. Upstream 7.2.11 SM8450 has neither monitor node nor EPSS-L3. Merely changing the config does nothing.
[QCE was already disabled](S22PLUS_MAINLINE_BOOT_OBSERVATION_DISCUSSION_H0_2026-10-28.md) after sister-port hang reports. Keep it disabled. [Unused clock/domain flags](S22PLUS_SERVICE_PERF_2026-12-14.md) protect bring-up dependencies and do not request DDR bandwidth.
`qcom-cpufreq-hw.c:220–238` uses the hardware LUT and allows fast switching. DT OPP mode disables rows until exact LUT matches and enables ICC scaling globally. Sparse memlat thresholds would drop CPU states.

### Stock comparison and smallest experiment

Checked `kernel_platform/qcom/proprietary/devicetree/qcom/waipio{,-v2}.dtsi` and `msm-kernel/drivers/soc/qcom/dcvs/` in the [retained vendor tree](S22PLUS_USB_SUPERSPEED_H0_2026-12-23.md). The [inventory](../module-map/s22plus-fyg8/inventory.tsv) contains DCVS, fast path, memlat and bwmon modules.
All 14 v2 memlat maps match the saved effective FDT. Base Waipio alone differs. For example gold DDR reaches the top row at 2,995.2 MHz in v2 versus 2,400 MHz in base. These are mapping breakpoints, not measured CPU frequencies.
Stock samples misses and bandwidth, supports fast and ICC paths for DDR/LLCC and writes a shared EPSS index for L3. No stock runtime vote is claimed.

| Stock target | Table in MHz | Proposed Linux peak range in kB/s |
| --- | --- | --- |
| DDR, width 4 | 547, 768, 1555, 1708, 2092, 2736, 3196 | 2,086,000–12,191,000 |
| LLCC, width 16 | 300, 466, 600, 806, 933, 1066 | 4,577,000–16,265,000 |
| L3, width 32 | v2 memlat targets 307.2–1651.2. Actual LUT unknown. | No change |

Build in `CONFIG_QCOM_ICC_BWMON=y` and use [the two-node overlay and config](../../workspace/public/src/platform/base_v2/perf/README.md). CPU BWMON4 drives APPSS→LLCC on GEM, SPI 581. LLCC BWMON5 drives LLCC→EBI on MC, SPI 81. Both use active/wake tag 3.
Stock confirms 19.2 MHz, 64 KiB counts and level-high IRQs. Use the unified v4 window and v5 explicit clear. The driver samples every 4 ms. A high sample can raise the OPP. Sixteen low samples allow a drop after about 64 ms.
Use the [r0q convention](https://github.com/cammo1997/SM-S901E-Linux-Part-Working/blob/9863baf29b5a9cb30c3df3e466c5de6b04948557/kernel/sm8450-samsung-r0q.dts) checked against FYG8. Each peak is 1000 × floor(stock Hz × width / 1048576). All 13 stay below the corresponding direct `dcvs_icc.c` kHz × width votes. No channel multiplier, fixed maximum or rail change.
This bounds new requests only. Firmware chooses physical rates. Stock L3 LUT and shared-vote offsets match generic `qcom,epss-l3`, unlike the SM8250 performance-state selector. Defer that path until the full CPU and L3 LUTs are known.
**Expected cost, inferred.** With sync complete, idle may rise once monitors vote their minimum. Expect more active fabric power, IRQs and heat during sustained traffic. Shorter jobs may save energy. No defensible watt estimate exists.

### Discriminating test

1. Compare equal builds with and without BWMON, same governor, charge state, screen off, ambient and cooled start. Reverse order and take three samples per core. Preserve independent service and thermal stops. [Eight workers hit 70 °C in 3.594 s](S22PLUS_CPU_DVFS_2026-12-14.md).
2. Sample sanitized `interconnect_summary` aggregates and requests at idle, during and after load. Check both probes, IRQ deltas and `icc_bwmon/qcom_bwmon_update` transitions where available. INT_MAX at rest warrants a supplier check first.
3. Use prefaulted fill, zero, copy and verified read on CPU 0, 4, 7 separately. Start at 64 MiB, then 512 with headroom. Log CPU rate, temperatures, external input power and joules per GiB. Compare median and spread.
4. Keep only a repeatable improvement beyond spread with normal idle return and healthy service. Flat results with climbing votes point next to placement, code generation or L3. No rise may mean the first threshold is unreachable. Do not force maximum clocks.

## USB · confirmed mechanisms and plausible causes

Both DT and PID 1 select high speed. [Stock SuperSpeed](S22PLUS_USB_SUPERSPEED_H0_2026-12-23.md) is a separate experiment. [Earlier handset export](S22PLUS_DEBIAN_FILE_BACKUP_2026-12-05.md) delivered 206,018,560 bytes in 14.323 s including setup, about 14.4 MB/s out. Its 24.47/25.51 MB/s calibration and failed export are separate observations. A fixed 4.4 MB/s USB ceiling is contradicted.
The leading USB hypotheses are small or delayed gadget aggregates and source-side pacing. First eliminate SSH, file I/O and the PC sink. A shared DDR limit alone poorly explains the direction split.
The [Linux host ABI](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/%2B/master/Documentation/ABI/testing/sysfs-class-net-cdc_ncm) dates the size and timer controls to May 2014. Checked against 7.2.11, actual host settings unknown.

| Source finding | Cheapest discriminator |
| --- | --- |
| Gadget IN is phone TX. `f_ncm.c` advertises 16 KiB each way. Host SET_NTB_INPUT_SIZE can cut IN to 2 KiB. Linux defaults to 16 KiB. | Read host `cdc_ncm/rx_max`, `tx_max`, advertised limits and deltas of `ethtool -S` rx_ntbs and RX packets. Host `tx_timer_usecs` affects the other direction. |
| About ten MTU frames fit before the 32-entry table matters. First frame arms a 300 µs soft timer. Overflow or timeout flushes. One 1,460-byte payload every 332 µs would fit 4.4 MB/s, but bulk streams can fill earlier. | Compare phone USB Δtx_bytes / Δtx_packets with host frames per NTB, errors and drops. `u_ether` counts completions, including failed ones. Large full NTBs weaken the timer theory. |
| HS default qmult 5 × 2 gives ten requests per direction if allocation succeeds. A timer flush can see an empty freelist, return BUSY before wrapping and strand the tail. | Count BUSY returns from timer-driven NULL transmits and correlate gaps with retransmissions. A waiting partial NTB is plausible. A steady eightfold penalty is unproved. |
| DWC3 has 255 usable TRBs per ring. A linear IN request normally uses one, with an extra for a needed ZLP. Exact max NTBs suppress ZLP. IOC normally ends the chain. | Compare completions, queue starvation and IRQ rate. Ring exhaustion looks unlikely at ten requests. Keep ACM and routing unchanged. |
| Gadget TX copies into an NTB and advertises no hardware TCP checksum offload. DWC3 uses a threaded IRQ. CPU placement is unmeasured. | Compare endpoint CPU, per-core IRQ and NET_RX/TX softirq deltas. Pin just the sender to CPU 4. Check host load, MSS, RTT, retransmits and checksum features. |

**Smallest fix depends on evidence.** Restore a reduced host RX limit to the advertised 16 KiB first if found. If only SSH is slow, compare its source/sink and CPU costs. If busy flushes occur, test [the rearm patch](../../workspace/public/src/platform/base_v2/perf/ncm-flush.patch) alone.
Keep the 300 µs window. Shortening it can increase partial sends. Raising qmult alone cannot make a sparse stream fill blocks.
The [17 August 2026 fix](https://lists.openwall.net/linux-kernel/2026/08/17/1825) addresses this branch. The [18 December linux-usb follow-up](https://lore-kernel.gnuweeb.org/linux-usb/?t=20261218084356) avoids forwarding an already queued timer. Both checked against local code. Neither was present. Disconnect and concurrency remain untested.
Use [the one-shot TCP pair](../../workspace/public/src/platform/base_v2/perf/README.md) both ways, then compare SSH over the same path. Start at 16 MiB. The armed firewall blocks a new test port. Allow only the chosen peer and interface in a future image. Only PC loopback was tested here.

## Wi-Fi · ranked hypotheses

[Earlier unencrypted HTTP](S22PLUS_V2_PILOT_01_RUN_2026-12-16.md) sustained 83.54 Mbit/s during the central 170 s. Similar performance weakens an SSH-only explanation. It was a different build and workload.
[Stock 5 GHz readings](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-do-the-390-and-780-mbps-station-readings-measure) of 390/780 Mbit/s do not identify current channel width or stream count. Firmware and station counters can disagree.

| Rank | Plausible cause | Cheapest test |
| --- | --- | --- |
| 1 | A 100 Mbit/s wired hop, AP limit or radio conditions | Check every wired negotiation and a wired control pair. Read AP-side band, width, MCS, NSS, retries, RSSI and power save during traffic. Try a known gigabit peer. |
| 2 | Single TCP flow, window, loss or per-flow CPU | Compare one and four plain flows each way at equal total bytes. A gain implicates flow limits. TCP streams and spatial streams differ. |
| 3 | IRQ or completion worker | Compare IRQ distribution, queue stops and TX outstanding against pauses. The shipped BCM4389C1 port uses threaded PCIe IRQ and one SEQNUM worker. |
| 4 | SSH crypto or copies | Compare plain versus SSH with the same endpoints and RAM data. Watch one saturated process and compare supported ciphers. |
| 5 | Strict SMMU mapping cost | Check Gen2 ×1 and DMA map/unmap CPU samples, fault and bounce counts. The port maps buffers per packet. Keep translation and errata workarounds intact. |

[The eighth LAN response stalled](S22PLUS_V2_LAN_01_RUN_2026-12-16.md) before CPU work. [Paced 64 KiB success](S22PLUS_SUSTAIN_2026-12-14.md) does not settle maximum rate.
The archive's brcmfmac matches the [original completion study](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md) by digest. Early IRQ or missing notification stranded 511 completions in a VM. Its recheck did not fix late markers. Investigate this separately if traffic stops.

## Offline result

[check.sh](../../workspace/public/src/platform/base_v2/perf/check.sh) passed at four jobs. One config delta, two patches applied, original DT properties and reserve map preserved, both over-limit controls rejected. Built ARM64 BWMON, f_ncm, u_ether and DWC3 gadget objects plus a static 597,920-byte tool.
Host callback cases, pinned memory, both loopback directions, mismatch rejection and ARM64 user-mode memory passed. Full schema validation, delivery and physical performance remain untested. First kernel/DT use remains attended.

## Useful later

Undated links here and below were checked on 23 December 2026. Leads have no g0q reproduction.
- [SM8450 stable 61b57d35](https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux-stable/%2B/61b57d35396a4b4bcca9944644b24fc6015976b5/arch/arm64/boot/dts/qcom/sm8450.dtsi), [SM8250 65890291](https://code.googlesource.com/linux/torvalds/linux/%2B/658902913c7044ac5d56b14cea54e735a071fe41/arch/arm64/boot/dts/qcom/sm8250.dtsi) and [SM8550 b4d85f86](https://git.zx2c4.com/linux-rng/diff/arch/arm64/boot?id=b4d85f863e5a6f1fa01b186001af0f68f4f5239e). Checked local DTS counterparts for OPP and provider differences.
- [linux-next binding 6cad6b4a](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/6cad6b4a3d7827900ef4a1a140ddf4c34df2fd91/Documentation/devicetree/bindings/interconnect/qcom%2Cmsm8998-bwmon.yaml) distinguishes the two monitor roles. Checked local schema and driver. No newer SM8450 backport assumed.
- [Public Waipio](https://android.googlesource.com/kernel/msm-extra/devicetree/%2B/refs/heads/android-msm-eos-android13-wear-kr3-pixel-watch/qcom/waipio.dtsi) and [LineageOS 23.2](https://github.com/LineageOS/android_kernel_xiaomi_sm8450/blob/lineage-23.2/modules.list.msm.waipio) show vendor monitors and module packaging. Checked FYG8 separately.
- [DWC3 de03b17e](https://code.googlesource.com/linux/torvalds/linux/%2B/de03b17ec046d81c4713bc54306579b9024fc513/drivers/usb/dwc3/gadget.c) documents TRB handling. Checked local IOC logic. [Asahi, January 2024](https://asahilinux.org/2024/01/fedora-asahi-new/) discusses brcmfmac firmware and throughput limitations. Lead only.
- [Tab S7 SM8250](https://github.com/Iamtianyuyang/steamos-tabs7) and [Tab S8+ SM8450](https://github.com/aaronsb/sm-x800-linux) are board integration leads. [Tab S8 postmarketOS](https://github.com/kubierend/sm-x700-linux) reports ath11k. Checked that our archive uses Broadcom instead.

## Traps seen elsewhere

- [S22 r0q attempts 31–32, 20 October 2026](https://github.com/cammo1997/SM-S901E-Linux-Part-Working/blob/9863baf29b5a9cb30c3df3e466c5de6b04948557/docs/boot-log.md) report a blocked sync masking missing votes. Both monitors later reached their top requests and EBI idled at the first step. Checked the pinned log and g0q DT. Their GPU votes and performance results do not transfer.
- [S20 FE](https://github.com/ben443/r8q-linux) warns about network management taking over USB. [Note20-labelled material](https://github.com/Glaysia/c2q-arch) describes r8q in its body. [S20 Exynos](https://www.bentlybro.com/posts/mainline-linux-on-the-galaxy-s20-nine-days-from-partition-dumps-to-a-daily-driver) uses a different PCIe protection scheme. Leads only.
- [MMU-500 prefetch errata, 14 November 2024](https://lists.openwall.net/linux-kernel/2024/11/14/1149) explain a protective default. Checked `ARM_SMMU_MMU_500_CPRE_ERRATA=y` and the local reset path. No evidence attributes this rate to an erratum.
