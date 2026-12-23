# S22+ FYG8 · server4 · 24 December 2026

**GO from H0 for one attended 30-minute trial, subject to the lean review and run binding.** Both kernels reproduced stale Debian health under host contention. Both passed under lighter load. The single diagnostic long VM finished armed. The earlier two returns remain unattributed at the individual check level.

SM-S906N / g0q / S906NKSS7FYG8. The private BOOT delivery is `workspace/private/outputs/server4/`. The return budget is 3,400 s. Minimum battery **40%**. No live import or device action.

## Wi-Fi receive fix

**Confirmed on the phone with the load images.** Run 19 completed 54 of 54 transfers and received 407,046 packets in 30 minutes. The first 64 MiB upload took 5.97 s. Run 20 kept the barriers and allowed receive ID zero. The first upload stalled after 0.3 s at 976 packets. The driver had issued zero for data once. Both results match runs 19–20 in the main checkout’s `S22PLUS_LEAN_RUNS_2026-12-23.md`.
**Decision.** Reserve zero on the shared RX data, event and IOCTL pool. Keep both DMA barriers. Run 20 rules out the barriers alone as a cure. Runs 19–20 leave open whether reserving zero also works without barriers.
The [backport](../../workspace/public/src/platform/base_v2/resident_ram/server4_wifi.patch) takes the P behavior from load commit `f2bda90ccd`. Its `pktid0.patch` assumes an earlier driver that already orders DMA indices. Server4 uses the original resident driver. Read the index once, then issue `dma_mb()`. Issue another before writing the index once.
There are still 1,024 usable IDs, numbered 1 through 1,024. Keep the 1,007 data limit, eight event buffers, eight IOCTL replies and one spare. TX numbering, ring sizes, credit bells, TCM access and power policy stay unchanged. No experimental controls or new diagnostic reads.

[Server3](S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md#server3--controlled-bandwidth-comparison) isolated the effect of requesting memory bandwidth. The operator reported these CPU 7 readings in one synchronized boot with a 64 MiB working set.

| Floor | LLCC / DDR peak kB/s | Read MiB/s | Chase ns |
|---|---:|---:|---:|
| Off | 700,000 / 700,000 | 2,855 | 613 |
| Medium | 9,600,000 / 6,220,000 | 16,338 | 204 |
| Max | 17,056,000 / 12,784,000 | 19,486 | 139 |
| Off again | withdrawn | 2,846 | 602 |

**Unproved.** Physical IRQ delivery, low-vote recovery, effective CPU caps, sustained cooling, Wi-Fi stability, actual DDR rate and transfer speed all need handset evidence.

## PC commands

Import once from the main checkout only after qualification and review. Use the remaining commands only in a separately authorized resident session. The [PC tool](../../workspace/public/src/platform/base_v2/resident_ram/server1_pc.py) retains the old names and defaults to server1.

```sh
h=../android-native-init-lab-honey
python3 -B workspace/private/tools/lean/import_delivery.py "$h/workspace/private/outputs/server4" server4 40
pc="$h/workspace/public/src/platform/base_v2/resident_ram/server1_pc.py"
python3 -B "$pc" server4 start

# Optional follow-up during the same run
python3 -B "$pc" server4 transfer
python3 -B "$pc" server4 votes
python3 -B "$pc" server4 health
python3 -B "$pc" server4 export
```

Start pins both SSH links and sets UTC over USB. Its first bulk transfer is one 64 MiB Wi-Fi upload with compression off. The guest verifies the zeros, length and EOF. The 60 s timeout also covers slow emulation. A working transfer may take several seconds.
The client runs CPU 7 over USB in auto → medium → max → auto order, including after an upload error. It saves all 60 rows and vote snapshots. Success also checks both HoneyDispatch GETs and exports the UTC records. No automatic retry. Expect `wifi to-phone 64 MiB verified`, four `cpu=7 KiB=65536` lines ending in `verify=ok` and `JSONL records and journal verified`.
Use `compare` for another sweep and `compare-dram` only for opt-in period reads. Export again before minute 28.
Transfer checks 200 MiB of zeros each way on USB then Wi-Fi with SSH compression off. Each direction has 240 s. The elapsed time includes setup and encryption. Each completed direction is saved immediately. Results stay in private `workspace/private/scratch/server4/` here.
Lab can read `cat /sys/devices/server3/status` and select `echo medium > /sys/devices/server3/bandwidth`, `echo max > /sys/devices/server3/bandwidth` or `echo auto > /sys/devices/server3/bandwidth`. Run `memlat 7` between readings. The path preserves the existing ABI. The old off spelling also selects auto.

The [diagnostic](../../workspace/public/src/platform/base_v2/resident_ram/server4_diag.inc) latches the first terminal check in shared RAM. It publishes a fixed line to read-only `/server4-health` and writes it to the kernel log for ACM and journald. No wait for delivery or retry. SSH and volatile journal capture can lose the final milliseconds.
`start`, `health` and `status` show the probe timestamps. After return use `python3 -B "$pc" server4 reason < "$acm_log"` on one private capture. It prints only the terminal fields. Missing or conflicting records are inconclusive.

## Control and limits
- The [build](../../workspace/public/src/platform/base_v2/resident_ram/server4.py) applies the prepared main-checkout BWMON overlay to the 173 MiB release tree. Only the two monitors, their OPPs and symbols are added. The offline RDX preparer pins the exact merged tree. Only `CONFIG_QCOM_ICC_BWMON` changes from module to built-in.
- CPU → LLCC uses SPI 581, v4 and six peaks from 4,577,000 to 16,265,000 kB/s. LLCC → DDR uses SPI 81, v5 and seven peaks from 2,086,000 to 12,191,000. Saved FYG8 DT confirms interrupts, ranges, 64 KiB counts and stock rates. The upstream 4 ms windows raise after one high sample and permit a drop after 16 low samples.
- The [monitor hooks](../../workspace/public/src/platform/base_v2/resident_ram/server4_kernel.py) count handled zone interrupts and record successful OPP requests. Read `irq` deltas, `vote`, manual or fallback `req`, aggregate `peak` and `synced` together. The manual rates above are floors. Linux takes the largest peak. RPMh commit errors can be hidden. A vote does not measure hardware frequency.
- [Fallback](../../workspace/public/src/platform/base_v2/resident_ram/server4_policy.inc) starts at boot +70 s. Mask bits 0/1 mean missing probes, 2/3 no proved IRQ and vote, 4/5 an OPP error, LLCC then DDR in each pair. While unproved, a core over half busy in a 250 ms interval selects medium. Two quiet seconds or healthy monitors release that floor. A later silent failure after successful IRQs may escape detection.
- Manual requests expire after 150 s. The worker rechecks the deadline at most a second apart while requested. At idle expect no manual or rescue request. A healthy monitor can still hold its minimum. Check a settled sample after traffic stops.
- Cooling samples the hottest of the same 17 zones every 250 ms. At 58, 60, 62 and 63.5 °C, select the highest non-boost CPUFreq row at or below 70%, 45%, 20% and 0% of each policy's span above minimum. Drop one cooling step per two seconds below 54 °C. Missing readings request minimum. `cap_kHz` shows this client's ceilings on policies 0/4/7. Zero releases the cap. Check `qos_errors`. No direct voltage, clock or L3 writes.
- **Thermal correction.** The resident source used 70 °C. [The thermal build](../../workspace/public/src/platform/base_v2/resident_ram/server4_thermal.py) lowers the startup CPU check and both meter comparisons to **65 °C**. The independent guardian retains its 70 °C backstop. The battery trip stays 45 °C. All other init sources, watchdog handling, charging, panel and return code match. Active fabric power can rise. Cooling trades throughput for headroom. No watt estimate.
- [Early reads](../../workspace/public/src/platform/base_v2/resident_ram/server4_sample.inc) record up to four `S4_MEM` lines around ICC sync and just before the first two nonzero RC0 memory votes. The latter mark probe and link demand when both occur. The 16 MiB scalar scan records CPU and boot time. Allocation and reading can stimulate BWMON. Compare phases cautiously. The loop differs from memlat.

## L3 decision
**Defer writes.** The saved FYG8 DT and vendor `dcvs_epss.c` match generic `qcom,epss-l3` in `drivers/interconnect/qcom/osm-l3.c` on the shared vote selector, 32-byte width, 40 four-byte LUT rows, multiplier decoding and repeated-frequency terminator. SM8250 uses another selector. Vendor source-zero assumes 300 MHz. Linux uses half the alternate clock.
No existing SM8450 CPUFreq mapping covers the separate L3 table. No new mapping or dump was made. A later driver could use the live LUT after checking hardware enablement, the alternate rate, monotonic nonzero rows, valid termination, firmware ownership and shared-index readback. Stock policy thresholds alone do not identify safe indices.
**Plausible.** 19,486 MiB/s is 19.03 GiB/s or 20.43 GB/s, 65% of stock 31.3 GB/s. Latency is only 12 ns above stock's 127 ns. A dependent load and parallel stream traffic stress different limits. A slow L3 could constrain concurrent fills even after the two memory votes improve latency.
The operator saw stock DDR / LLCC / L3 move from 547 / 300 / 307 MHz to 2,092–3,196 / 806 / 1,651 MHz within 250 ms under a separate copy load. Check core frequency, thermal caps, actual DDR and cache-size transitions before attributing the remaining gap to L3.

## H0 evidence
| Object | SHA-256 |
|---|---|
| AP.tar.md5, 45,148,201 bytes | `0731c9b0aa14017e339827cbf6995fe70dd787da1d1841ba9fe8e9269d59e8ee` |
| boot.img, 96 MiB | `6590207f61f07771499dd6c0e59adaaad8929f4263b5a05a0502e4a717dc307c` |
| delivery.json | `28e4873964230ce98229c5fface8490e1d239df8d011e7e669c6adec9b0910e8` |
| Image | `13268266c3ea8d1780d7a45256c9864ed83091a2108445cee89378144e3d9e62` |
| DTB | `5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb` |
| Board init | `1bb148c0c828d3cb034b7d1e5a10ae7eef794018123da77485aa4151765305b3` |
| brcmfmac.ko | `e9cd8e8400850046ae4caf4729a22cab69c3c68f592a4322c02e469bf1d3bd95` |
| Board Zstd | `ab45e1e91f2f5898de152c24a0b366175fe0dad12f3c9cbe33fed09350e02118` |
| 300 s VM | `6e88a1ba6b586694888470fc327865073e7b1b32031c2440996b0c121c186ebe` |
| 1,800 s VM | `00d5c245fe0ec0ce86b0ce93b10f1aee125f642cfc32d63d58204c079a6135a2` |
| Short verified.json | `5f7556e7c5b02377eabfe612da03d2eaf8744fd37d65a89ee897c018f266dce1` |
| Long verified.json | `72e7d575fbe22502fcde4a423ea8d6a42376bf2076e1a4184a6ad7a1c52b1290` |
| Long health.tsv | `fc7ec2ec03a47af6842ec9b3fe474481fe1a32e9ed988855c3508f1537996dbc` |

Both AP copies matched. The 696 BOOT archive entries match server4 P except for the diagnostic init and five new identity files. The kernel, DTB, [P module](../../workspace/public/src/platform/base_v2/resident_ram/server4_wifi.sh) and Debian probe script are unchanged. All 500 imports across 13 ARM64 modules resolved.
Unicorn passed 20 cases and 1,051 copies. QEMU reached EL1 and EL2 and refused EL3. Mutual TLS, station replay, the isolated placeholder importer and 40 host tests passed.
Host comparison with the original coordinator passed deadline boundaries and 3,000 randomized inputs. The [injected tests](../../workspace/public/src/platform/base_v2/resident_ram/server4_hot.py) both ended with code 72, one service feed and no watchdog stop. One reported `guard_health_ms` at 5,199 against 5,000. The other accepted 64,999 m°C and reported `cpu_mc` at 65,000 against 65,000.

## What the two previous runs can establish
| Old VM | Service s | Last health age at feed | Last printed stamp to return | LAN / USB contact ages near exit |
|---|---:|---:|---:|---:|
| server4 before P | 866.511 | 3.997 s | 5.107 s | 22 / 262 s |
| server4 P | 610.055 | 2.756 s | 7.605 s | 5 / 5 s |
| server3 successful finish | 1,808.953 | 2.880 s | 6.240 s | finished |

**Confirmed.** Both server4 guests requested restart before the observer stopped. Neither the 2,025 s harness limit nor the 2,130 s wrapper timeout fired. The 90 s LAN and 330 s USB windows had time left. The last rows available to the PC at minute ten showed 38.016 °C CPU, 31 °C battery and valid leases. No probe exit error was printed.
**Unresolved.** Neither old log identifies which input expired first, or whether another condition triggered return. SSH accepted one and two new loopback logins respectively after those last feeds. Either could have refreshed health. Even server3 finished with a printed stamp older than five seconds. Error 72 alone cannot prove a stale input.
**Plausible.** The [shared five-second limit](../../workspace/public/src/platform/base_v2/resident_ram/ram_build.py#L74-L103) checks the last successful probe's start. A [probe](../../workspace/public/src/platform/base_v2/resident_ram/handoff.inc) takes time to complete, then sleeps 1.5 s. The previous probe duration plus that pause plus the next duration must fit inside 5 s. Each probe can pass individually while their combined age trips the guardian. The P run ended during SSH export. The earlier failure fell between PC checks. Host idle fell to 67% in the last sampled ten seconds of P.

## Matched VM comparison
The [harness](../../workspace/public/src/platform/base_v2/resident_ram/server4_vm.py) ran the original kernels sequentially with one identical 300 s RAM archive, eight virtual CPUs, nice 0 and host CPUs 0, 1, 3, 6, 8 and 10. Affinity confines the processes without excluding other jobs. Every completed probe has host and selected-core idle and steal percentages in `health.tsv`. Counters are read every 0.5 s. The first row includes startup. The retained `feed-health.tsv` joins each watchdog feed to its published probe.
Each health probe still checks systemd, starts a fresh loopback SSH login and tests HTTP. Server4 adds two RAM status updates and no per-probe journal write. BWMON handles interrupts. Separate 250 ms workers check fallback and cooling on hardware. The VM uses one boot self-test instead. The four memory scans run at boot. Vote logs accompany changes. Only VM builds print every completed probe.
Both successful comparison runs issue the 64 MiB upload, four sweeps and the same link tests. Server4 also reads the combined status. Original server3 had no bulk upload and used simpler vote reads. Recurring checks add a status read after export. Neither version runs memlat per health check. Virtual devices cannot establish radio or thermal response.
**Reproduced under load, before the ten-minute workload.** With both kernels the guardian reported `guard_health_ms`. The server4 failure preceded the first scheduled PC workload. No server4-only feature was required.

| Busy 300 s fixture | Prior work + pause + next work, ms | Failure age / limit, ms | Six cores idle | QEMU runnable wait |
|---|---|---|---:|---:|
| server3 | 1,409 + 1,503 + 2,286 = 5,198 | 5,060 / 5,000 | 17.6% | 9.32 s |
| server4 | 3,218 + 1,502 + 2,177 = 6,897 | 5,039 / 5,000 | 12.4% | 13.10 s |

The final columns cover about 60–73 s after monitor start and sum runnable wait across threads. Steal was zero. Both next probes completed after the modeled restart request because the short VM deliberately blocks restart. The health timestamp was already too old.
**Quieter controls.** Both completed with 62 service feeds. Median probe work was 535 ms on server3 and 566 ms on server4. The 95th percentiles were 851 and 820 ms. Median start intervals were 2,036 and 2,067 ms. Peak health age just before renewal was 3,754 and 3,309 ms.
Across 1,500 coordinator polls, mean active time was 1.178 versus 1.218 ms. Maximum gap was 241 ms for both. QEMU used 164.55 versus 164.56 CPU seconds. The small median difference and reversed tail do not explain a seconds-long delay.
**Inference.** Host contention reproduced the same failure on both kernels. We found no sustained server4 overhead that explains the failures, so the service and its probe cadence are unchanged. No health or watchdog deadline was relaxed.
**Single long run.** Both links passed all six checks. The final export contained 12 UTC records. There were 27 signed events, 61 samples, 362 feeds, no reset, no fallback and no watchdog stop. The client decoded `complete_ms` at 1,808,745 ms. Restart was requested armed.
All 880 probes have matching host counters. Median work was 540 ms and p95 was 607 ms. Maximum age was 3,239 ms at a feed and 3,522 ms immediately before renewal. Host idle averaged 94.46%, selected-core idle 84.15% and steal zero. This supports an attended comparison. A hardware stall or instant reset may still prevent the last line reaching the PC.

## Rebuild and evidence
The build uses fresh scratch with the retained FYG8 `msm-kernel` tree in `vendor`. Fresh identities change the AP hash.

```sh
b=workspace/public/src/platform/base_v2/resident_ram
"$b/server4_kernel.sh" base
for phase in overlay build; do python3 -B "$b/server4.py" "$phase" || exit; done
"$b/server4_kernel.sh" final "$vendor"
python3 -B "$b/server4.py" image
"$b/server4_wifi.sh"
python3 -B "$b/server4_thermal.py"
python3 -B "$b/server4_hot.py" build
timeout -k 10 780 python3 -B "$b/server4.py" loader
"$b/server4_vm.sh" loader
python3 -B "$b/server4.py" pack
```

In `workspace/private/scratch/server4/` see `sources.sha256`, `trial-stale`, `trial-hot`, `trial-control`, `trial-short`, `trial-control-busy`, `trial-short-quiet` and `trial-long`. The wrapper uses fresh trial names and modes `stale`, `hot`, `control`, `short` and `long`. Run at nice 0. Only long takes vm3.lock. The rest take vm.lock.

## Useful later

- **Confirmed in source.** [DHD b25668b0](https://android.googlesource.com/kernel/msm/%2B/b25668b0a8d7683319d5d8210b417dbb205d1c7f/drivers/net/wireless/bcmdhd/dhd_msgbuf.c) treats zero as invalid. The retained FYG8 101.24 driver agrees in `dhd_msgbuf.c` at lines 2037 and 2201–04. [Linux-next c5687dd5](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/c5687dd50d256c6b0e6e7db50df50513174c65ae/drivers/net/wireless/broadcom/brcm80211/brcmfmac/msgbuf.c) and our driver submit the RX ID directly.
- **Confirmed in source.** [DMA ordering, Linux 6.2, checked 2026-12-23](https://docs.kernel.org/6.2/core-api/wrappers/memory-barriers.html) distinguishes descriptor ownership from MMIO. Our 7.2.11 documentation agrees. Check negotiated DMA versus TCM indices before attributing a future change to barriers.
- **Confirmed in source.** [Linux-next 53582489](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/5358248961ae23f7253d010ddfde1cfd2556ce22/Documentation/devicetree/bindings/interconnect/qcom%2Cmsm8998-bwmon.yaml) and [SM8250 e1a93c19](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/%2B/e1a93c1918306748a44cba93fdb3acc0cbfc2c68/arch/arm64/boot/dts/qcom/sm8250.dtsi) support the fallback pairing. Our 7.2.11 driver matches. Local stock data selects the resources.
- **Plausible.** [S22 r0q attempts 30–32, 9863baf2](https://github.com/cammo1997/SM-S901E-Linux-Part-Working/blob/9863baf29b5a9cb30c3df3e466c5de6b04948557/docs/boot-log.md) also saw 700,000 after sync. Their GPU votes changed too. Compared with the operator's g0q result. [SM8350 OPPs](https://lists.openwall.net/linux-kernel/2026/10/16/550) and [monitors](https://lists.openwall.net/linux-kernel/2026/10/16/576), both 2026-10-16, are separate changes. No L3 result transferred.
- **Untried leads.** [Shorter down threshold, 2026-11-19](https://lists.openwall.net/linux-kernel/2026/11/19/1482) proposes three windows. Local code still uses 16. [Suspend vote release, 2026-10-18](https://lists.openwall.net/linux-kernel/2026/10/18/849) and [Asahi CPU idle, 2026-08](https://asahilinux.org/2026/08/progress-report-7-2/) reinforce testing idle and suspend separately. No g0q suspend trial.

## Traps seen elsewhere

- **Contradicted as a complete fix.** [Larger RX rings, f4847678](https://git.zx2c4.com/linux-dev/commit/drivers/net/wireless/broadcom?id=f48476780ce33ffbbe4fb1fd9e07881c8cf69294) address capacity. This driver already had 1,024 slots. Run 20 still stalled. [TX scheduling, 2026-07-31](https://lists.openwall.net/linux-kernel/2026/07/31/1790) concerns another direction. No such change was tested.
- **Confirmed locally.** [ML034](S22PLUS_MAINLINE_ML035_BCM_ALIAS_H0_2026-11-10.md) saw a display vote cancel a memory request. Keep the six alias removals. Run 13 lost Wi-Fi under load and run 14 stalled under light use. The first 65 °C stop was inferred from the last reading and code. Neither Wi-Fi failure establishes a bandwidth cause.
- **Contradicted as direct substitutes.** [SM8450 thermal patch, 2024-05-10](https://lists.openwall.net/linux-kernel/2024/05/10/721) throttles the GPU. Our CPU policies need their own limits. [MMU-500 errata, 2024-11-14](https://lists.openwall.net/linux-kernel/2024/11/14/1149) have a configured workaround and no demonstrated link to this gap.
- **Board-specific, checked 2026-12-23.** [Tab S8 postmarketOS](https://github.com/kubierend/sm-x700-linux) uses ath11k. The retained phone uses brcmfmac. [LineageOS Tab S7](https://lineageos.github.io/lineage_wiki/devices/gts7lwifi/) and [S20 and S20 FE references](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md#useful-later) concern SM8250 variants. The [Note20-labelled guide](https://github.com/Glaysia/c2q-arch) describes r8q in its body. No tablet or Note result was reproduced here.
