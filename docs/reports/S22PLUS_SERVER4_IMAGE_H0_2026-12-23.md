# S22+ FYG8 · server4 · 23 December 2026

**HOLD for 30-minute service.** The P build passed loader, packaging and the five-minute VM. The single long VM returned armed 610.055 s after promotion. Keep this AP out of the live queue. Verification ended on 24 December KST.

SM-S906N / g0q / S906NKSS7FYG8. The private BOOT delivery is `workspace/private/outputs/server4/`. The return budget is 3,400 s. Minimum battery **40%**. No live import or device action.

## Wi-Fi receive fix

**Confirmed on the phone with the load images.** Run 19 completed 54 of 54 transfers and received 407,046 packets in 30 minutes. The first 64 MiB upload took 5.97 s. Run 20 kept the barriers and allowed receive ID zero. The first upload stalled after 0.3 s at 976 packets. The driver had issued zero for data once. Both results match runs 19–20 in the main checkout’s `S22PLUS_LEAN_RUNS_2026-12-23.md`.
**Decision.** Reserve zero on the shared RX data, event and IOCTL pool. Keep both DMA barriers. Run 20 rules out the barriers alone as a cure. Runs 19–20 leave open whether reserving zero also works without barriers.
The [backport](../../workspace/public/src/platform/base_v2/resident_ram/server4_wifi.patch) takes the P behavior from load commit `f2bda90ccd`. Its `pktid0.patch` assumes an earlier driver that already orders DMA indices. Server4 uses the original resident driver. Read the index once, then issue `dma_mb()`. Issue another before writing the index once.
There are still 1,024 usable IDs, numbered 1 through 1,024. Keep the 1,007 data limit, eight event buffers, eight IOCTL replies and one spare. TX numbering, ring sizes, credit bells, TCM access and power policy stay unchanged. No experimental controls or new diagnostic reads.

## What to measure

[Server3](S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md#server3--controlled-bandwidth-comparison) isolated the effect of requesting memory bandwidth. The operator reported these CPU 7 readings in one synchronized boot with a 64 MiB working set.

| Floor | LLCC / DDR peak kB/s | Read MiB/s | Chase ns |
|---|---:|---:|---:|
| Off | 700,000 / 700,000 | 2,855 | 613 |
| Medium | 9,600,000 / 6,220,000 | 16,338 | 204 |
| Max | 17,056,000 / 12,784,000 | 19,486 | 139 |
| Off again | withdrawn | 2,846 | 602 |

**Confirmed.** The reversible 6.8× increase implicates demand on the memory path. Server3 raised two votes together. Their individual contributions remain unknown. Server4 tests whether demand tracking reproduces the gain and releases it at idle.
**Unproved.** Physical IRQ delivery, low-vote recovery, effective CPU caps, sustained cooling, Wi-Fi stability, actual DDR rate and transfer speed all need handset evidence.

## PC commands

Only after the hold clears, import once from the main checkout. Use the remaining commands only in a separately authorized resident session. The [PC tool](../../workspace/public/src/platform/base_v2/resident_ram/server1_pc.py) retains the old names and defaults to server1.

```sh
h=../android-native-init-lab-honey
python3 -B workspace/private/tools/lean/import_delivery.py "$h/workspace/private/outputs/server4" server4 40
pc="$h/workspace/public/src/platform/base_v2/resident_ram/server1_pc.py"
python3 -B "$pc" server4 start

# Optional follow-up during the same run
python3 -B "$pc" server4 transfer
python3 -B "$pc" server4 votes
python3 -B "$pc" server4 export
```

Start pins both SSH links and sets UTC over USB. Its first bulk transfer is one 64 MiB Wi-Fi upload with compression off. The guest verifies the zeros, length and EOF. The 60 s timeout also covers slow emulation. A working transfer may take several seconds.
The client runs CPU 7 over USB in auto → medium → max → auto order, including after an upload error. It saves all 60 rows and vote snapshots. Success also checks both HoneyDispatch GETs and exports the UTC records. No automatic retry. Expect `wifi to-phone 64 MiB verified`, four `cpu=7 KiB=65536` lines ending in `verify=ok` and `JSONL records and journal verified`.
Use `compare` for another sweep and `compare-dram` only for opt-in period reads. Export again before minute 28.
Transfer checks 200 MiB of zeros each way on USB then Wi-Fi with SSH compression off. Each direction has 240 s. The elapsed time includes setup and encryption. Each completed direction is saved immediately. Results stay in private `workspace/private/scratch/server4/` here.
Lab can read `cat /sys/devices/server3/status` and select `echo medium > /sys/devices/server3/bandwidth`, `echo max > /sys/devices/server3/bandwidth` or `echo auto > /sys/devices/server3/bandwidth`. Run `memlat 7` between readings. The path preserves the existing ABI. The old off spelling also selects auto.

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
| AP.tar.md5, 45,148,201 bytes | `51fbea082ef9676fdaea0f2099c7bb8fda17da3141b99e86abda3d2921797928` |
| boot.img, 96 MiB | `729d45d9618dbcfba2fdaa6f365eee3168531e440692e8216121d7fc4a20386a` |
| delivery.json | `e00389e4a5ee47048e49e8f8d13716f37e72b8689b8fe38106fafde78c5c7f4b` |
| Image | `13268266c3ea8d1780d7a45256c9864ed83091a2108445cee89378144e3d9e62` |
| DTB | `5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb` |
| Board init | `60c7d99927d59e7fe0750220a7cdcdca7d8d6a6c4081b1dc0155e6271e243955` |
| brcmfmac.ko | `e9cd8e8400850046ae4caf4729a22cab69c3c68f592a4322c02e469bf1d3bd95` |
| Board Zstd | `a2811bad45e3b60b7467bbb130f0e6c729380c4217ad79461dea5aae98b049b5` |
| 300 s VM | `7daf652fda46c5f1c8f6e1d335363751d4b95601844f22806ebf62e319c374e8` |
| 1,800 s VM | `65ec5444833da298661e6d2d376e82950b82f18a98ebc9d11cb8c7331fac0460` |
| Short verified.json | `b3d2a2940cfd05f0df62623144f9df93f0e44991098c2881e244761f867d915a` |
| Long console.log | `106f871a5c7514f25a75d9b01d69ba5962dd9032e0d00321f4ed534e43a16b38` |
| Long host.tsv | `e97e3cedc3a035046f4b510e717cb531dbd14b295917b285912c196dd03e1abf` |

The [driver build](../../workspace/public/src/platform/base_v2/resident_ram/server4_wifi.sh) reproduced the resident module byte for byte before patching. Only header source paths needed normalization. Both DMA accessors match the P source. A host model compiled the patched allocator under ASan and UBSan. Each of 200 simulations ran 200,000 data completions with randomized control traffic. The reserved runs issued no zero IDs and had no duplicates or exhaustion. A zero-enabled control also ran 200 cases.
Both AP copies matched. One BOOT member. All 696 archive entries matched the prior server4 except the driver and five new station identity files. The Image, DTB and 65 °C init matched byte for byte. All 500 imports of the 13 ARM64 modules resolved.
Unicorn passed 20 cases and 1,051 copies. QEMU reached EL1 and EL2 and refused EL3. Fresh mutual TLS, station replay and a disposable importer test with a placeholder task passed. The live queue was untouched.
Forty host tests passed. Local pipes covered 200 MiB each way, a 64 MiB upload and a timeout followed by USB comparison. The previous heat fixture on the same init logic accepted 64,999 m°C, tripped at 65,000 and returned armed.
The [VM harness](../../workspace/public/src/platform/base_v2/resident_ram/server4_vm.py) checks the delivered Image and both archives with virtual devices. The ICC and cooling tests use simulated endpoints. Virt NICs cannot exercise Broadcom firmware, DMA or physical links.
The 300 s VM passed both pinned SSH links, first upload, 60 benchmark rows, both transfer directions and two UTC records. The medium floor had expired by 157 s. It finished armed with 11 samples and 62 feeds. Blocking restart then triggered the modeled watchdog on schedule.

## Timing and earlier failures

The pre-P long VM reached 866.5 s after promotion. Two returns followed the last health timestamp printed at a feed by 5.107 and 5.073 s. These were consistent with stale health. The shared return codes do not identify the exact gate.
The five-second health check is real. See [the generated guardian and coordinator checks](../../workspace/public/src/platform/base_v2/resident_ram/ram_build.py#L74-L103) and [probe](../../workspace/public/src/platform/base_v2/resident_ram/handoff.inc). Health is stamped at probe start and published after success. The loop sleeps 1.5 s between probes.
The [observer](../../workspace/public/src/platform/base_v2/resident_ram/exercise.py) also reports an exited guest as “VM stopped or expired”. Its 2,025 s limit and the 2,130 s outer timeout are separate. No phone deadline changed.
Private evidence is under `workspace/private/scratch/server4/`. See `sources.sha256`, `trial-p5/` and `trial-p30/`. Both VMs ran at nice 11 with host and QEMU scheduling counters sampled every two seconds.

**Long VM, one attempt.** The 64 MiB upload and four sweeps passed. Both links passed at 0 and 300 s with four UTC records exported. At 600 s the observer read sample 21 and both logins worked. The guest returned before export completed. There were 122 service feeds, zero watchdog stops and no signed finish.
**Confirmed.** The guest reported error 72 and requested restart at boot +673.262 s. The harness then saw QEMU exit. Only 94,939 of 524,288 console bytes had been used. Neither host deadline fired. The observer's five-second slot offset schedules work and does not terminate the guest.
**Plausible.** Slow health probes during concurrent SSH traffic could trip the shared limit. Maximum health age at a feed was 3.606 s. The last feed at 668.408 s used a probe started at 665.652 s. The log does not record subsequent health publications. Error 72 covers multiple conditions. The exact failing check remains unknown.
**Host load.** Mean idle was 94.0%. Across the last ten sampled seconds it fell to 67.0% with 0.07% I/O wait. QEMU threads accumulated 8.18 CPU seconds and 0.238 s runnable wait there. Sampling ended 1.68 s before exit. This shows higher concurrent load without proving scheduler starvation. A useful next check would record the failed predicate and probe start and end times in the VM.

Build order from 483df49e3e plus these changes, in fresh private scratch with retained inputs. Set `vendor` to the retained FYG8 `msm-kernel` directory. New station identities change package hashes.

```sh
b=workspace/public/src/platform/base_v2/resident_ram
"$b/server4_kernel.sh" base
python3 -B "$b/server4.py" overlay
python3 -B "$b/server4.py" build
"$b/server4_kernel.sh" final "$vendor"
python3 -B "$b/server4.py" image
"$b/server4_wifi.sh"
python3 -B "$b/server4_thermal.py"
timeout -k 10 780 python3 -B "$b/server4.py" loader
"$b/server4_vm.sh" loader
python3 -B "$b/server4.py" pack
```

Use the wrapper for `short trial-p5` then `long trial-p30` with fresh trace directories. The long case takes vm3.lock. The others take vm.lock.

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
