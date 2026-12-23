# Where receive progress stops on the Galaxy S22+

23 December 2026 · Host research only

**Confirm index mode, then test DMA ordering and completion doorbells.** Run 13’s host advanced RXPOST. Firmware consumption remains unproved. Exhausting receive buffers alone leaves control and TX silence unexplained.

## 1. BCM4389C1 on FYG8

Stock values use the operator’s 22:06 Android sample (DHD 101.24.18 r975668). `vendor-dhd` and `bcmdhd_101_24` both match (include/epivers.h:40–49). Only Makefile flag handling differs. Letters prefix line numbers. **D/B/P/L** denote dhd_msgbuf.c, include/bcmmsgbuf.h, dhd_pcie.c and dhd_pcie_linux.c. **M/H/C/E** denote msgbuf.c, msgbuf.h, commonring.c and pcie.c in the load job's `wul/build/brcmfmac`. **K/F** give hexadecimal .text offsets in stock dhd.ko (9e45a9c35ef8) and run 13 brcmfmac.ko (f64ebaf9a858).

**A** identifies each run’s private acm/printk log. **S** is FYG8 20260713T095754Z/baseline_last_kmsg.bin. S11815–50 and 142016Z/dumpstate.txt:315469–315497 show four DMA arrays, SEQNUM and 1920-byte RX buffers. S11850 and A7/18:164 identify 20.82.44 r1074310, FWID 01-bb38c163. **W** denotes the [port study](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md).

| Setting | Stock | Port | Stall relevance and evidence |
|---|---|---|---|
| RXPOST / RXCPL, slots × bytes | 2048×32 / 1024×40 | 1024×32 / 1024×40 | Earlier RXPOST wrap plausible. Both use 32-byte RXCPL before v7. B59–69 D470–81,3228–58,3986–94,9339–42 H10–24 E1515–30 |
| Control submit / complete | 128×40 / 64×24 | 64×40 / 64×24 | Weak, separate wrap. B60–69 D3218–39 H10–19 |
| TX flow / TXCPL | 512×48 or 2048×48 / 2048×24 | 512×48 / 1024×24 | Weak. Both pre-v7 TXCPL 16. K24c594–24c5ec confirms 48. D470–78,3987–89,9205–14,10715–16 H13–24 M1019–20 |
| max_rxbufpost | Firmware 1535, zero fallback 256 | Same request, fallback 255, capped at 1007 | Defines first batch. S11828 D98,3875–84 W3130–58 E2121–24 M2461–63 |
| Burst / deficit threshold | 64/64, refill after processing batch. Expect 23×64=1472 initially, then eligible after one completion | Full deficit at 32, refill before releasing current ID | Strong timing difference. D5092–5108,6417–43,7820–36 M1498–1524,1691–1701 |
| Tail | Requests exact count except short tail, refreshes cached reader on failure | Leaves one slot empty, splits and rings each chunk | Plausible. With cached r=0 then sufficient credit, first 32 split 16+1+15, w=1023→0→15. D5213–15,8995–9037,9691–9716 C151–193 M1431–35,1490–1513 |
| Packet IDs | Separate RX/control/TX 4096/1024/36864, zero invalid | RX 1024 includes 8 events, 8 replies and one spare. Zero possible. TX 2048 uses ID+1 | Possible reuse issue. Control refill can use zero first. D2037,3383–93,3890–93 K22b7a4–22b7dc M57–66,409–34,1212,1343–47,1478,1595,2486–96 |
| RX data / metadata | Controls first, queries rxbufpost_sz, posts 1920, metadata initially zero. skb pool limit 1024 | Data first, 2048, zero metadata, separate payload offset | Layout plausible, no count rule. D3915,4077–78,4800–39,5246–59 dhd_linux_exportfs.c:1699–1708 M62,1440–85,1704–07,2486–96 |
| DMA addresses | Two LE32 halves, SMMU fastmap policy, 256 MiB aperture. Waipio excludes private 64-bit mask setup | Same wire width, translated domain required, default 32-bit PCI mask | Possible IOVA reuse. Live masks unknown. D5188–89,5247–49 Makefile:695–99 L310–16 W2010–14 M1478–85 E3082–98 Linux 7.2.11 drivers/pci/probe.c:2046,2736–38 |
| Index mode | dma_ring_indices=0 permits negotiation. Four-byte stride, 43 submit/4 complete, 40 flows | Host DMA stride 2/4 by flags, TCM fallback stride 4. Mode unconfirmed | DMA-specific risk. P901–02,11990–12058,12344–58 S11817–21 E1653–1713,2114–19 |
| Index layout | Separate arrays, LE16 values even at stride 4 | Native u16 on little-endian ARM64. H2D w/r then D2H w/r, offsets 0/172/344/360 at stock counts | Width matches on DMA. D3964–80,10153–59 P5320–25 E598–625,1679–1713 W2097 |
| Publication | Descriptor → barrier → DMA index → DB0 | Plain index store, barrier at MMIO bell | Plausible if firmware fetches early. D10125–59 K235c58–235c90 E619–25,1415–32 F24c90,25278 |
| Ordinary submit | Fast DB0 (0x140) sends 0xff000000 OR (ring<<16) OR w. Slow fallback 0x12345678 | Same non-DAR register, value 1 | Plausible hint loss. S11816 D104,9840 P10826,10888–99,10969–76 K235ddc–235df0,20ce28,20d07c E149,1421–34,2097–2104 |
| Completion credits | Ordinary DMA signals DB0 before refill with 0xdd000000 OR (ring<<16) OR r, again below threshold. TCM writes directly | Publishes r every 48 or remainder without bell | Chip may see full RXCPL. D102,6417–43,7830–36,9927–36 K23d188–23d218,244314 M81,1935–42 C226–35 E1385–1400 |
| IDMA (implicit DMA) | If enabled, channel 2 (0x160), 0x10 submit/0x11 credit on rev72. IFRM applies to flows | Neither negotiated | Stock activation unconfirmed. No unconditional second bell. P576–96,12013–29 dhd_pcie.h:87–92 D3587–3605,4042–70,9827–40,9915–26 include/pcie_core.h:1027–33 E1809–22 |
| Aggregation | TX enabled, immediate at ≤48 in flight, otherwise 1000 µs timer, ordinary value 0xfffffffa | TX flush after 32, every 96, then tail | Indirect timing only. RX posts direct. P4693–94 D105,3743–57,5291,9662–73 M76–77,1163,1237–43 |
| Interrupts | One MSI, NAPI weight 64 | MSI requested, threaded IRQ and serialized SEQNUM work | Weak alone. L1815 dhd_linux.c:576,6186 E1299–1302 M1975–88 |
| Host capabilities / EDL | Revision, HOSTREADY if offered, no OOB device wake, in-band wake, extended trap, UR suppression, EDL 0x10000000 (256×2048). Full mask unknown | Revision plus 0x1000, 0x800000, conditional 0x400. No EDL consumer | Weak. Avoid advertising missing handlers. D3540–3656 include/bcmpcie.h:440–66 S11829–39 E265–67,1811–22 |
| HOSTREADY | DB1 0x144, 0x12345678 after common setup and on resume | Same, once before posts | Startup already works. D4018 P7785–7813 E1195–1206,1898–1902,2727–32,3461 |
| Sleep | In-band deep-sleep ACK waits for inactivity. Idle D3 inform around 0.6 s, ACK then link suspend | Legacy DS request ACK, no in-band state machine. System D3 via word or ring | Possible timing, weak count fit. P11238–63 W296–304,491 E1082–89,3363–71,3525–30 M1836–41 |
| ASPM / L1SS / LTR | Both knobs 1. Host enables LTR with substates. DHD platform hook and LTR workaround functions are empty | L1 default, restores ASPM after reset | Timing possible, residency unknown. W1414–18,1576 A7:139 siutils.c:3559–66 K1795b4,86738,86744 stock pci-msm.c:7224–40 E901–45 |

## 2. Epoch and phase

**No epoch boundary at 1007.** RXPOST and CTRL independently seed 32-bit counters at 254. Byte 3 cycles 1…252,0,1 per populated slot. Item 1007 = 3×253+248 carries 248. Replacement one carries 249, replacement five 0. Items 1024/1025 carry 12/13. Byte 2 flips 0x80→0 when slot zero is reused (port replacement 18), without resetting epoch. Stock writes it with h2d_phase and force_trap_bad_h2d_phase off. TX has independent per-flow A0/50 or 80/00 phase without advancing epoch. D2H checks each ring’s final word separately. B35–39,381–83 D1194–1229,1564–78,1601–06,3541–45,5243–45,9025–36 M511–22,895–901,1197–1212,1902–25,2400–04,2444. W389–95,457–61 verified 1120 RX posts per corrected guest against DHD. Firmware enforcement remains unknown.

## 3. Same image, different results

[S22+ runs](S22PLUS_LEAN_RUNS_2026-12-23.md) (R100–118,289–323) record 64 MiB each way in run 7 (~45,000 packets estimated), then 954/974 net packets in 17/18. Run 13’s RXCPL index 970 counts ring entries modulo 1024.

A13:184–87,210–25 shows w=943, exactly (1007+30×32) mod 1024. This fits 960 replacements, leaving 37 initial buffers unexplained if no replacements completed. Cached r=1007 may date from first refill (C151–77 M2207–13). Control 58/57 reads the peer index, possibly a stale DMA mirror. Eight reply buffers remained. No marker timeout (M638–46,2207–13 E1344–82). R153–217,249–287 cover idle and paced stalls plus bulk failures at both memory settings. Run 7 contradicts a fixed limit. The cause remains open.

| Boot variable | Cheapest discriminator |
|---|---|
| KASLR, placement, IOVA | KASLR off in both (A7/18:3). Compare skb page offsets, IOVA alignment/high-word and reuse histograms, mapping failures and SMMU faults (M399–428). |
| AP, load, channel, country | Match direction, start delay and burst size. Compare AP retries, aggregation, channel/width and country readback. Both acknowledged CLM (A7/18:162–75 W3172–78). |
| Android residue, warm/cold chip, link | Compare preceding Wi-Fi state, time unpowered, reset status, shared flags and both ends’ L1/LTR state. Matching firmware and Gen2×1 (A7/18:120–39,164) leave prior power unknown (W1381,1414). |

[Pacing](S22PLUS_WIFI_UNDER_LOAD_H0_2026-12-23.md):34–36 failed in R209–17 despite earlier passes. [VM rechecks](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md):149–168 recovered delayed indices on TCM but missed a 1000 ms marker.

## 4. S20+ BCM4375B1

**Run 14 crossed the boundary.** Private raw-logs/s20-ssh-20261223-182503/wifi-log-off.txt:2–8,96–98 records 511 posts, **30,950 RX and 35,707 TX completion entries**, zero waits. Wi-Fi shutdown failed separately ([runs](S20PLUS_LEAN_RUNS_2026-12-23.md):252–70). Below, D/B/P refer only to IYC2 bcmdhd_101_16 (include/epivers.h:40, 101.16.90 built-in per y2q_kor_singlex_defconfig:2234–35). M/H/E refer only to station2 source/board brcmfmac.

| Setting | DHD prediction | Port and implication |
|---|---|---|
| Geometry | RXPOST/RXCPL 512/512, TX 512/1024, CTRL 64/64. Burst/threshold 32/32, expect 480 initially | RX 1024/1024, otherwise same v7 sizes/depths. 511 initially, refill at 32. Makefile:454,604,758–61 B42–103 D98–106,4619–30,9024–42 H10–24 M53–60,1050–73 |
| IDs / buffers | Separate pools as above, queries size | Shared reserve, 2048 bytes, 32-bit translated DMA. D3197–3206,4329–59 M997–1031,1735–44 E493 |
| Protocol | Common phase/epoch, tagged fast submit, TCM credits | Common headers match, TX phase omitted, DB0=1. INTx, XOR, stride-4 TCM, no IDMA, host 0x00801407, DB1=0x12345678. D1467–72,4759–60,6971,8417,9172,9252 P738–62,6905–29,9591 M438–47,796–804,1417–32,1463–70,1814–15 E983,1193,1415–22 [flags](S20PLUS_G986N_WIFI_STATION_BUILD_H0_2026-12-23.md):110–14 |
| Power / diagnostics | L0s excluded, L1 conditional, D3 supported | No EDL or in-band wake advertised. LTR/L1SS unmeasured. [Route](S20PLUS_G986N_WIFI_ROUTE_H0_2026-12-23.md):76–78 P9810–49 E1577–84 |

Repeated wraps worked. This leaves the DMA-index hypothesis open. References return to S22+.

## 5. Public record

Upstream, lore mirrors and vendor searches yielded no verified fixed-count match, bcmdhd release fix or erratum. Undated pages were observed 2026-12-23. GitHub/Gitiles evidence uses indexed excerpts.

- [Asahi series, 2022-01-04](https://lkml.iu.edu/2201.0/01459.html) addressed BCM4378 register moves and BCM4387 D11/TCM. [RX 512→1024, same series](https://lkml.iu.edu/hypermail/linux/kernel/2201.0/01470.html) handled demand above 512 (E117–19 H11–14). [linux-next bb260f08](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/bb260f089c76cb3046380faba0c82ce91cc064db/drivers/net/wireless/broadcom/brcm80211/brcmfmac/msgbuf.c) still shows 1024 RX IDs and threshold 32 (M58–64). Tip unverified.
- [Pixel 7, 2026-10-12](https://github.com/derekross/omamobile/blob/main/device/cheetah/WIFI-BATTERY-PLAN.md) reports startup ID exhaustion, wrong IRQ, non-DAR correction and polling (W3130–58 E2097–2104 M1976–88). [Pixel 6 Pro, 2026-10-14](https://github.com/derekross/omamobile/blob/main/device/raven/WIFI-PLAN.md) joined on 20.101.91 (compare S11850). [Google DHD Android 13 r0.74](https://android.googlesource.com/kernel/google-modules/wlan/bcmdhd/bcm4389/%2B/refs/tags/android-13.0.0_r0.74/dhd_msgbuf.c) also fills whole bursts (D5093).
- [Exynos BCM4375](https://github.com/Bentlybro/z3s-mainline-linux/blob/main/kernel/drivers/wifi-brcmfmac/README.md) reports host_cap restored WPA reception, already covered here (S20 E1583). [2026-07-31 TX proposal](https://lkml.iu.edu/hypermail/linux/kernel/2607.3/16277.html) schedules previously idle flows (M1261–70), unlikely to silence control.

## 6. Ranked comparisons

1. **Order DMA publication** (low risk). First record mode, fresh RX indices and completions by posting generation. One replacement completion refutes total loss. Test dma_wmb before WRITE_ONCE on DMA producer indices at unchanged depth. Require repeated wraps (D10130 E619–25 Linux Documentation/memory-barriers.txt:1914–52).
2. **Return credits before refill** (medium IRQ risk). Test ordinary DMA credit bells separately from tagged submissions. Check that firmware’s indices catch up. TX flow index 2 means DHD ring 5 (D274–86 E1759 bus.h:18).
3. **Change geometry independently** (medium memory/timing risk). Try RXPOST 2048 holding 1007, then vary IDs and 64/64 separately. Check whether failure tracks depth or supply. Reserve control IDs (W3130–69).
4. **Match 1920 bytes** (medium truncation risk). Validate offsets and lengths first. Look for alignment-dependent failures disappearing (D4800–39 M1693–1707).
5. **Defer in-band sleep** (high wake-loss risk) unless DS events precede failure (P11238–63). Require repeatable idle wake and traffic.

## Useful later

- [Doorbell](https://lkml.iu.edu/2612.2/16829.html) and [RXPOST](https://lkml.iu.edu/2612.2/16826.html) RFCs (2026-12-22) target PCIe-IPC hardware acceleration. Different descriptors (S22 B985–1002).
- [Qualcomm 2025-11-27](https://lists.openwall.net/linux-kernel/2025/11/27/931) concerns L0s (selected-stock.dts:32786). Compare actual L1SS. [postmarketOS](https://gitlab.com/postmarketOS/pmaports/-/tree/master/device/testing) and [LineageOS](https://github.com/LineageOS/android_kernel_samsung_sm8250) are unverified device leads.
- [BCM4387 resume report](https://github.com/omacom/omarchy-mac/issues/197) describes reload recovery. No matching resume established (A13:180–225).

## Traps seen elsewhere

- [7ed5dce55fa8](https://git.zx2c4.com/wireguard-linux/commit/drivers/net/wireless/broadcom?id=7ed5dce55fa8393972b1bf2bf5af1c818c5e7dc2) restored bidirectional RX after BCM4364 IOMMU faults. The port already maps RX bidirectionally. M372–99 never stores M2473’s requested direction (F21d50–21d54). See D5189, include/linux_osl.h:199 and Linux include/linux/dma-direction.h:6.
- [S20 FE](https://github.com/ben443/r8q-linux), [S22](https://github.com/cammo1997/SM-S901E-Linux-Part-Working) and [Tab S8](https://github.com/kubierend/sm-x700-linux) use ath11k. [Note20](https://github.com/Glaysia/c2q-arch) text describes r8q. [Tab S7](https://github.com/Iamtianyuyang/steamos-tabs7) reports vendor 4.19. External only.
